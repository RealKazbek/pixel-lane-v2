"""Exponential moving average (EMA) smoothing for noisy cycle measurements."""

from __future__ import annotations

from typing import Dict


class EMASmoother:
    """Per-edge exponential moving average smoother: x_hat_t = alpha * x_t + (1 - alpha) * x_hat_{t-1}."""

    def __init__(self, alpha: float = 0.4) -> None:
        if not 0.0 < alpha <= 1.0:
            raise ValueError("alpha must be in (0, 1]")
        self.alpha = alpha
        self._state: Dict[str, float] = {}

    def update(self, key: str, value: float) -> float:
        if key not in self._state:
            self._state[key] = value
        else:
            self._state[key] = self.alpha * value + (1.0 - self.alpha) * self._state[key]
        return self._state[key]

    def reset(self) -> None:
        self._state.clear()
