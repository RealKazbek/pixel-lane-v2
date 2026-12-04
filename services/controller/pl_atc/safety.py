"""Hard safety validation for PL-ATC configurations and signal plans."""

from __future__ import annotations

from typing import Dict

from .config import PLATCConfig
from .geometry import conflict_pairs_map
from .models import IntersectionGeometry


class SafetyViolation(ValueError):
    """Raised when a configuration or signal plan violates hard safety invariants."""


def validate_geometry_and_config(geometry: IntersectionGeometry, config: PLATCConfig) -> None:
    if not geometry.phases:
        raise SafetyViolation("Intersection must define at least one phase")
    if config.min_green_seconds <= 0:
        raise SafetyViolation("min_green_seconds must be positive")
    if config.min_green_seconds > config.max_green_seconds:
        raise SafetyViolation("min_green_seconds cannot exceed max_green_seconds")

    n = len(geometry.phases)
    g_total = config.total_green_seconds(n)
    if g_total < n * config.min_green_seconds or g_total > n * config.max_green_seconds:
        raise SafetyViolation(
            f"Infeasible cycle: total_green={g_total} not in [{n * config.min_green_seconds}, {n * config.max_green_seconds}]"
        )
    if config.cycle_seconds - config.min_green_seconds > config.max_red_seconds:
        raise SafetyViolation("Anti-starvation violated: cycle_seconds - min_green_seconds > max_red_seconds")

    conflicts = conflict_pairs_map(geometry)
    served = set()
    for phase in geometry.phases:
        apps = list(phase.approaches)
        for i, a in enumerate(apps):
            served.add(a)
            for b in apps[i + 1 :]:
                if b in conflicts.get(a, set()):
                    raise SafetyViolation(f"Conflicting approaches {a} and {b} in phase {phase.phase_id}")

    missing = set(geometry.incoming_edges) - served
    if missing:
        raise SafetyViolation(f"Incoming edges not served by any phase: {sorted(missing)}")


def verify_plan_safety(
    greens: Dict[str, int],
    geometry: IntersectionGeometry,
    config: PLATCConfig,
) -> None:
    n = len(geometry.phases)
    if set(greens.keys()) != {p.phase_id for p in geometry.phases}:
        raise SafetyViolation("Plan phase IDs do not match geometry")
    for pid, g in greens.items():
        if not (config.min_green_seconds <= g <= config.max_green_seconds):
            raise SafetyViolation(f"Phase {pid} green {g}s outside [{config.min_green_seconds}, {config.max_green_seconds}]")
    total = sum(greens.values()) + n * config.clearance_seconds
    if total != config.cycle_seconds:
        raise SafetyViolation(f"Total cycle {total}s != {config.cycle_seconds}s")
