"""Main PL-ATC controller orchestrating pressure, allocation, safety, and explanations."""

from __future__ import annotations

from typing import List, Optional

from .allocation import allocate_greens_from_pressures
from .config import PLATCConfig
from .models import (
    DynamicTrafficState,
    IntersectionGeometry,
    PhaseExplanation,
    SignalPlanResult,
)
from .pressure import PhasePressureBreakdown, compute_phase_pressure
from .safety import SafetyViolation, validate_geometry_and_config, verify_plan_safety
from .smoothing import EMASmoother


class PLATCController:
    """Explainable, geometry-aware, multi-factor adaptive traffic signal controller."""

    def __init__(self, geometry: IntersectionGeometry, config: Optional[PLATCConfig] = None) -> None:
        self.geometry = geometry
        self.config = config or PLATCConfig()
        validate_geometry_and_config(self.geometry, self.config)
        self.smoother = EMASmoother(alpha=self.config.ema_alpha)

    def calculate_plan(self, traffic: DynamicTrafficState) -> SignalPlanResult:
        phase_ids = [p.phase_id for p in self.geometry.phases]
        breakdowns: List[PhasePressureBreakdown] = [
            compute_phase_pressure(p, self.geometry, traffic, self.config, self.smoother)
            for p in self.geometry.phases
        ]
        pressures = {b.phase_id: b.effective_pressure for b in breakdowns}

        fallback_reason: Optional[str] = None
        mode = f"pl_atc_{self.config.variant.value}"
        try:
            greens = allocate_greens_from_pressures(phase_ids, pressures, self.config)
            verify_plan_safety(greens, self.geometry, self.config)
        except (ValueError, SafetyViolation) as exc:
            mode = "fixed_fallback"
            fallback_reason = str(exc)
            greens = allocate_greens_from_pressures(phase_ids, {pid: 0.0 for pid in phase_ids}, self.config)

        explanations = tuple(
            PhaseExplanation(
                phase_id=b.phase_id,
                green_seconds=greens[b.phase_id],
                raw_pressure=round(b.raw_pressure, 4),
                effective_pressure=round(b.effective_pressure, 4),
                queue_term=round(b.queue_term, 4),
                demand_term=round(b.demand_term, 4),
                wait_term=round(b.wait_term, 4),
                speed_term=round(b.speed_term, 4),
                downstream_penalty=round(b.downstream_penalty, 4),
                blocked_downstream=b.blocked_downstream,
                starvation_override=b.starvation_override,
                reason=self._build_reason(b, greens[b.phase_id], fallback_reason),
            )
            for b in breakdowns
        )

        return SignalPlanResult(
            intersection_id=self.geometry.intersection_id,
            variant=self.config.variant.value,
            mode=mode,
            cycle_seconds=self.config.cycle_seconds,
            yellow_seconds=self.config.yellow_seconds,
            all_red_seconds=self.config.all_red_seconds,
            phases=explanations,
            fallback_reason=fallback_reason,
        )

    @staticmethod
    def _build_reason(b: PhasePressureBreakdown, green_s: int, fallback_reason: Optional[str]) -> str:
        if fallback_reason:
            return f"Fixed fallback ({green_s}s): {fallback_reason}"
        if b.blocked_downstream and b.starvation_override:
            return f"Downstream blocked but max-red starvation override active -> {green_s}s"
        if b.blocked_downstream:
            return f"Downstream blocked (spillback prevention) -> held at {green_s}s"
        return (
            f"Allocated {green_s}s from P_eff={b.effective_pressure:.3f} "
            f"(q={b.queue_term:.2f}, a={b.demand_term:.2f}, w={b.wait_term:.2f}, s={b.speed_term:.2f}, "
            f"d_pen={b.downstream_penalty:.2f})"
        )
