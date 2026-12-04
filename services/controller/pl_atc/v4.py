"""PL-ATC V4: Predictive network coordination and adaptive green-wave controller."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

from .allocation import allocate_greens_from_pressures
from .config import PLATCConfig, Variant
from .models import DynamicTrafficState, IntersectionGeometry, PhaseExplanation, SignalPlanResult
from .pressure import compute_phase_pressure
from .safety import SafetyViolation, validate_geometry_and_config, verify_plan_safety
from .smoothing import EMASmoother


@dataclass(frozen=True)
class NeighborLink:
    upstream_tls_id: str
    downstream_tls_id: str
    connecting_edge_id: str
    road_length_m: float
    effective_speed_mps: float
    upstream_discharge_vph: float
    turning_ratio: float = 0.7


def estimate_travel_time_s(road_length_m: float, effective_speed_mps: float) -> float:
    """travel_time_ij = road_length_ij / max(1.0, effective_speed_ij), bounded in [5, 120]s."""
    if road_length_m <= 0:
        return 5.0
    speed = max(1.0, effective_speed_mps)
    return max(5.0, min(120.0, road_length_m / speed))


def predict_arrivals_veh(link: NeighborLink, horizon_s: float = 45.0) -> float:
    """Short-term arrival prediction from upstream discharge and turning ratio."""
    if horizon_s <= 0 or link.upstream_discharge_vph <= 0:
        return 0.0
    tt = estimate_travel_time_s(link.road_length_m, link.effective_speed_mps)
    if tt > horizon_s * 2.0:
        return 0.0
    return max(0.0, link.upstream_discharge_vph * link.turning_ratio * (horizon_s / 3600.0))


def predict_queue_veh(current_queue: float, predicted_arrivals: float, predicted_departures: float) -> float:
    """predicted_queue = max(0, current_queue + predicted_arrivals - predicted_departures)."""
    return max(0.0, current_queue + predicted_arrivals - predicted_departures)


class PLATCV4Controller:
    """PL-ATC V4 with neighbor arrival prediction, coordination bonus, and bounded step-change."""

    def __init__(
        self,
        geometry: IntersectionGeometry,
        config: Optional[PLATCConfig] = None,
        eta_arrival: float = 0.25,
        zeta_coord: float = 0.15,
        max_delta_green_s: int = 8,
    ) -> None:
        self.geometry = geometry
        self.config = config or PLATCConfig(variant=Variant.V3_NETWORK)
        validate_geometry_and_config(self.geometry, self.config)
        self.smoother = EMASmoother(alpha=self.config.ema_alpha)
        self.eta_arrival = eta_arrival
        self.zeta_coord = zeta_coord
        self.max_delta_green_s = max_delta_green_s
        self._prev_greens: Optional[Dict[str, int]] = None

    def calculate_plan(
        self,
        traffic: DynamicTrafficState,
        neighbor_links: Optional[Dict[str, NeighborLink]] = None,
    ) -> SignalPlanResult:
        phase_ids = [p.phase_id for p in self.geometry.phases]
        links = neighbor_links or {}

        breakdowns = []
        v4_pressures: Dict[str, float] = {}
        for p in self.geometry.phases:
            b = compute_phase_pressure(p, self.geometry, traffic, self.config, self.smoother)
            breakdowns.append(b)

            if b.blocked_downstream:
                v4_pressures[p.phase_id] = 0.0
            else:
                pred_arr = sum(
                    predict_arrivals_veh(links[e]) for e in p.approaches if e in links
                )
                norm_pred = min(1.0, pred_arr / 20.0)
                coord_score = 1.0 if pred_arr > 2.0 else 0.0
                v4_pressures[p.phase_id] = (
                    b.effective_pressure + self.eta_arrival * norm_pred + self.zeta_coord * coord_score
                )

        fallback_reason: Optional[str] = None
        mode = "pl_atc_v4"
        try:
            greens = allocate_greens_from_pressures(phase_ids, v4_pressures, self.config)
            if self._prev_greens is not None and len(phase_ids) == 2:
                # Stability: bound per-cycle green change to prevent oscillations
                p0, p1 = phase_ids[0], phase_ids[1]
                delta = greens[p0] - self._prev_greens[p0]
                if abs(delta) > self.max_delta_green_s:
                    step = self.max_delta_green_s if delta > 0 else -self.max_delta_green_s
                    g0 = max(self.config.min_green_seconds, min(self.config.max_green_seconds, self._prev_greens[p0] + step))
                    g1 = self.config.total_green_seconds(2) - g0
                    if self.config.min_green_seconds <= g1 <= self.config.max_green_seconds:
                        greens = {p0: g0, p1: g1}
            verify_plan_safety(greens, self.geometry, self.config)
            self._prev_greens = dict(greens)
        except (ValueError, SafetyViolation) as exc:
            mode = "fixed_fallback"
            fallback_reason = str(exc)
            greens = allocate_greens_from_pressures(phase_ids, {pid: 0.0 for pid in phase_ids}, self.config)

        explanations = tuple(
            PhaseExplanation(
                phase_id=b.phase_id,
                green_seconds=greens[b.phase_id],
                raw_pressure=round(b.raw_pressure, 4),
                effective_pressure=round(v4_pressures[b.phase_id], 4),
                queue_term=round(b.queue_term, 4),
                demand_term=round(b.demand_term, 4),
                wait_term=round(b.wait_term, 4),
                speed_term=round(b.speed_term, 4),
                downstream_penalty=round(b.downstream_penalty, 4),
                blocked_downstream=b.blocked_downstream,
                starvation_override=b.starvation_override,
                reason=f"PL-ATC V4 ({greens[b.phase_id]}s, P_v4={v4_pressures[b.phase_id]:.3f})",
            )
            for b in breakdowns
        )

        return SignalPlanResult(
            intersection_id=self.geometry.intersection_id,
            variant="v4",
            mode=mode,
            cycle_seconds=self.config.cycle_seconds,
            yellow_seconds=self.config.yellow_seconds,
            all_red_seconds=self.config.all_red_seconds,
            phases=explanations,
            fallback_reason=fallback_reason,
        )
