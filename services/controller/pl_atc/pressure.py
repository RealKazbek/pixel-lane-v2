"""Phase pressure calculation for PL-ATC V1, V2, and V3."""

from __future__ import annotations

from dataclasses import dataclass

from .capacity import estimate_edge_storage_capacity
from .config import PLATCConfig, Variant
from .geometry import edge_effective_saturation_flow, edge_speed_limit
from .models import ApproachDynamicState, DataProvenance, DynamicTrafficState, IntersectionGeometry, PhaseDefinition
from .normalization import clamp01, normalize_demand, normalize_queue, normalize_speed_deficit, normalize_wait
from .smoothing import EMASmoother


@dataclass(frozen=True)
class PhasePressureBreakdown:
    phase_id: str
    raw_pressure: float
    effective_pressure: float
    queue_term: float
    demand_term: float
    wait_term: float
    speed_term: float
    downstream_penalty: float
    blocked_downstream: bool
    starvation_override: bool


def _arrival_vph(state: ApproachDynamicState, interval_s: float) -> float:
    if state.arrival_rate_vph.provenance != DataProvenance.UNAVAILABLE and state.arrival_rate_vph.value is not None:
        return max(0.0, state.arrival_rate_vph.value)
    if state.vehicle_count.provenance != DataProvenance.UNAVAILABLE and state.vehicle_count.value is not None and interval_s > 0:
        return max(0.0, state.vehicle_count.value) * (3600.0 / interval_s)
    return 0.0


def compute_phase_pressure(
    phase: PhaseDefinition,
    geometry: IntersectionGeometry,
    traffic: DynamicTrafficState,
    config: PLATCConfig,
    smoother: EMASmoother | None = None,
) -> PhasePressureBreakdown:
    """Compute critical-approach pressure for a phase according to the active variant."""
    best_raw = -1.0
    best_terms = (0.0, 0.0, 0.0, 0.0)
    worst_downstream_occ = 0.0
    max_red_s = 0.0

    for edge_id in phase.approaches:
        app = traffic.approaches.get(edge_id)
        if app is None:
            continue

        cap = estimate_edge_storage_capacity(
            geometry, edge_id, config.effective_vehicle_length_m, config.min_storage_capacity_veh
        )
        sat_flow = edge_effective_saturation_flow(geometry, edge_id)
        v_limit = edge_speed_limit(geometry, edge_id)

        q_val = (
            max(0.0, app.queue_length_veh.value)
            if app.queue_length_veh.provenance != DataProvenance.UNAVAILABLE and app.queue_length_veh.value is not None
            else 0.0
        )
        arr_val = _arrival_vph(app, traffic.interval_seconds)

        if smoother is not None and config.variant in (Variant.V2_MULTIFACTOR, Variant.V3_NETWORK):
            q_val = smoother.update(f"{edge_id}:queue", q_val)
            arr_val = smoother.update(f"{edge_id}:arrival", arr_val)

        q_term = normalize_queue(q_val, cap)
        a_term = normalize_demand(arr_val, sat_flow)

        w_term = 0.0
        s_term = 0.0
        if config.variant in (Variant.V2_MULTIFACTOR, Variant.V3_NETWORK):
            if app.avg_wait_s.provenance != DataProvenance.UNAVAILABLE and app.avg_wait_s.value is not None:
                w_term = normalize_wait(app.avg_wait_s.value, config.wait_ref_seconds)
            if app.avg_speed_mps.provenance != DataProvenance.UNAVAILABLE and app.avg_speed_mps.value is not None:
                s_term = normalize_speed_deficit(app.avg_speed_mps.value, v_limit)

        if config.variant == Variant.V1_GEOMETRY:
            raw = config.alpha_queue * q_term + config.beta_demand * a_term
        else:
            raw = (
                config.alpha_queue * q_term
                + config.beta_demand * a_term
                + config.gamma_wait * w_term
                + config.delta_speed * s_term
            )

        if raw > best_raw:
            best_raw = raw
            best_terms = (q_term, a_term, w_term, s_term)

        max_red_s = max(max_red_s, app.red_duration_s)
        if (
            config.variant == Variant.V3_NETWORK
            and app.downstream_occupancy_ratio.provenance != DataProvenance.UNAVAILABLE
            and app.downstream_occupancy_ratio.value is not None
        ):
            worst_downstream_occ = max(worst_downstream_occ, clamp01(app.downstream_occupancy_ratio.value))

    if best_raw < 0.0:
        best_raw = 0.0

    blocked = config.variant == Variant.V3_NETWORK and worst_downstream_occ >= config.downstream_block_threshold
    if config.variant == Variant.V3_NETWORK:
        penalty = (1.0 - worst_downstream_occ) ** config.spillback_exponent_k
    else:
        penalty = 1.0

    starvation_override = max_red_s >= config.max_red_seconds
    if blocked:
        # Never release traffic into a fully blocked downstream movement merely for starvation.
        effective = 0.0
    else:
        effective = best_raw * penalty

    return PhasePressureBreakdown(
        phase_id=phase.phase_id,
        raw_pressure=best_raw,
        effective_pressure=effective,
        queue_term=best_terms[0],
        demand_term=best_terms[1],
        wait_term=best_terms[2],
        speed_term=best_terms[3],
        downstream_penalty=penalty,
        blocked_downstream=blocked,
        starvation_override=starvation_override,
    )
