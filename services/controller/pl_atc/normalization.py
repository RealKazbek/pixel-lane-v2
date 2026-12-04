"""Safe normalization functions for PL-ATC traffic terms."""

from __future__ import annotations


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def normalize_queue(queue_veh: float, storage_capacity_veh: float) -> float:
    """q_i = min(Q_i / K_i, 1.0), safe against zero/negative denominator."""
    if storage_capacity_veh <= 0 or queue_veh <= 0:
        return 0.0
    return clamp01(queue_veh / storage_capacity_veh)


def normalize_demand(arrival_rate_vph: float, saturation_flow_vph: float) -> float:
    """a_i = min(arrival_rate_i / saturation_flow_i, 1.5) / 1.5 -> [0, 1]."""
    if saturation_flow_vph <= 0 or arrival_rate_vph <= 0:
        return 0.0
    ratio = arrival_rate_vph / saturation_flow_vph
    return clamp01(ratio / 1.5)


def normalize_wait(wait_s: float, wait_ref_s: float) -> float:
    """w_i = min(W_i / W_ref, 1.0)."""
    if wait_ref_s <= 0 or wait_s <= 0:
        return 0.0
    return clamp01(wait_s / wait_ref_s)


def normalize_speed_deficit(avg_speed_mps: float, speed_limit_mps: float) -> float:
    """s_i = 1 - min(V_i / V_limit_i, 1.0)."""
    if speed_limit_mps <= 0:
        return 0.0
    if avg_speed_mps <= 0:
        return 1.0
    return clamp01(1.0 - (avg_speed_mps / speed_limit_mps))
