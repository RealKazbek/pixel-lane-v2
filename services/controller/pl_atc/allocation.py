"""Constrained green-time allocation with deterministic rounding."""

from __future__ import annotations

import math
from typing import Dict, List, Sequence

from .config import PLATCConfig


def allocate_greens_from_pressures(
    phase_ids: Sequence[str],
    pressures: Dict[str, float],
    config: PLATCConfig,
) -> Dict[str, int]:
    """Allocate integer green seconds per phase within [min_green, max_green] summing to G_total."""
    n = len(phase_ids)
    if n == 0:
        raise ValueError("At least one phase is required")

    g_total = config.total_green_seconds(n)
    g_min = config.min_green_seconds
    g_max = config.max_green_seconds

    if g_total < n * g_min or g_total > n * g_max:
        raise ValueError(
            f"Infeasible cycle: total_green={g_total} not in [{n * g_min}, {n * g_max}]"
        )

    pos = [pid for pid in phase_ids if pressures.get(pid, 0.0) > 0.0]
    zero = [pid for pid in phase_ids if pressures.get(pid, 0.0) <= 0.0]

    if not pos:
        base = g_total // n
        rem = g_total % n
        return {pid: base + (1 if i < rem else 0) for i, pid in enumerate(phase_ids)}

    def clamp(val: float) -> float:
        return min(float(g_max), max(float(g_min), val))

    if len(pos) * g_max + len(zero) * g_min <= g_total:
        raw: Dict[str, float] = {pid: float(g_max) for pid in pos}
        if zero:
            rem_each = clamp((g_total - len(pos) * g_max) / len(zero))
            for pid in zero:
                raw[pid] = rem_each
    else:
        low, high = 0.0, 1.0
        while sum(clamp(high * pressures[pid]) for pid in phase_ids) < g_total:
            high *= 2.0
            if high > 1e9:
                break
        for _ in range(200):
            mid = 0.5 * (low + high)
            if sum(clamp(mid * pressures[pid]) for pid in phase_ids) < g_total:
                low = mid
            else:
                high = mid
        lam = 0.5 * (low + high)
        raw = {pid: clamp(lam * pressures[pid]) for pid in phase_ids}

    # Largest Remainder Method for deterministic integer rounding
    floored = {pid: max(g_min, min(g_max, int(math.floor(raw[pid] + 1e-6)))) for pid in phase_ids}
    leftover = g_total - sum(floored.values())
    order: List[str] = list(phase_ids)
    if leftover > 0:
        by_rem = sorted(order, key=lambda p: (-(raw[p] - floored[p]), order.index(p)))
        while leftover > 0:
            progressed = False
            for pid in by_rem:
                if floored[pid] < g_max and leftover > 0:
                    floored[pid] += 1
                    leftover -= 1
                    progressed = True
            if not progressed:
                break
    elif leftover < 0:
        by_rem = sorted(order, key=lambda p: (raw[p] - floored[p], -order.index(p)))
        while leftover < 0:
            progressed = False
            for pid in by_rem:
                if floored[pid] > g_min and leftover < 0:
                    floored[pid] -= 1
                    leftover += 1
                    progressed = True
            if not progressed:
                break

    return floored
