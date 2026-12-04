"""Configuration and hyperparameters for PL-ATC variants."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Variant(str, Enum):
    V1_GEOMETRY = "v1"
    V2_MULTIFACTOR = "v2"
    V3_NETWORK = "v3"


@dataclass(frozen=True)
class PLATCConfig:
    """Configurable timing, safety, and priority parameters."""

    variant: Variant = Variant.V3_NETWORK
    cycle_seconds: int = 90
    yellow_seconds: int = 3
    all_red_seconds: int = 2
    min_green_seconds: int = 15
    max_green_seconds: int = 60
    max_red_seconds: int = 80

    # Geometry & capacity
    effective_vehicle_length_m: float = 6.5
    min_storage_capacity_veh: float = 1.0

    # Priority weights (bounded, interpretable)
    alpha_queue: float = 0.45
    beta_demand: float = 0.25
    gamma_wait: float = 0.20
    delta_speed: float = 0.10

    # Normalization references
    wait_ref_seconds: float = 60.0

    # EMA smoothing (V2+)
    ema_alpha: float = 0.4

    # Downstream spillback prevention (V3)
    spillback_exponent_k: float = 2.0
    downstream_block_threshold: float = 0.85
    blocked_min_green_policy: str = "hold_if_possible"  # or "min_green_on_starvation"

    @property
    def clearance_seconds(self) -> int:
        return self.yellow_seconds + self.all_red_seconds

    def total_green_seconds(self, num_phases: int) -> int:
        return self.cycle_seconds - num_phases * self.clearance_seconds
