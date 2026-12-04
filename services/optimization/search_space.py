"""Parameter search space and weight normalization for PL-ATC."""

from __future__ import annotations

from typing import Dict


def normalize_weights(raw: Dict[str, float]) -> Dict[str, float]:
    """Normalize non-negative priority weights to sum to 1.0, avoiding all-zero degeneracy."""
    clipped = {k: max(0.0, float(v)) for k, v in raw.items()}
    total = sum(clipped.values())
    if total <= 1e-9:
        n = len(clipped)
        return {k: 1.0 / n for k in clipped}
    return {k: v / total for k, v in clipped.items()}


def sample_pl_atc_params(trial) -> Dict[str, float]:
    """Sample calibratable PL-ATC V3 parameters from bounded, justified ranges."""
    raw_weights = {
        "alpha_queue": trial.suggest_float("raw_alpha_queue", 0.1, 1.0),
        "beta_demand": trial.suggest_float("raw_beta_demand", 0.05, 1.0),
        "gamma_wait": trial.suggest_float("raw_gamma_wait", 0.05, 1.0),
        "delta_speed": trial.suggest_float("raw_delta_speed", 0.0, 0.5),
    }
    norm = normalize_weights(raw_weights)
    return {
        **norm,
        "spillback_exponent_k": trial.suggest_float("spillback_exponent_k", 0.5, 4.0),
        "ema_alpha": trial.suggest_float("ema_alpha", 0.1, 0.8),
        "downstream_block_threshold": trial.suggest_float("downstream_block_threshold", 0.70, 0.95),
    }
