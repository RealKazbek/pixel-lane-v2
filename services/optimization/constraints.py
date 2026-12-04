"""Hard safety and feasibility checks for candidate PL-ATC configurations."""

from __future__ import annotations

from typing import Dict


def is_config_feasible(params: Dict[str, float]) -> bool:
    """Verify that sampled parameters are mathematically valid and non-degenerate."""
    w_sum = (
        params.get("alpha_queue", 0.0)
        + params.get("beta_demand", 0.0)
        + params.get("gamma_wait", 0.0)
        + params.get("delta_speed", 0.0)
    )
    if abs(w_sum - 1.0) > 1e-4:
        return False
    if not (0.5 <= params.get("spillback_exponent_k", 0.0) <= 4.0):
        return False
    if not (0.1 <= params.get("ema_alpha", 0.0) <= 0.8):
        return False
    if not (0.70 <= params.get("downstream_block_threshold", 0.0) <= 0.95):
        return False
    return True
