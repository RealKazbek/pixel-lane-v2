"""Network-level normalized objective function with unfinished-trip & throughput guards."""

from __future__ import annotations

from typing import Dict


def compute_network_objective(
    metrics: Dict[str, float],
    baseline: Dict[str, float],
    unfinished_penalty_weight: float = 0.5,
    throughput_drop_limit: float = 0.05,
) -> float:
    """Compute normalized network objective J (lower is better)."""
    wait_base = max(1.0, float(baseline.get("mean_waiting_time_s", 1.0)))
    queue_base = max(1.0, float(baseline.get("avg_network_queue_veh", 1.0)))
    travel_base = max(1.0, float(baseline.get("avg_travel_time_s", 1.0)))
    delay_base = max(1.0, float(baseline.get("avg_depart_delay_s", 1.0)))

    norm_wait = float(metrics.get("mean_waiting_time_s", 0.0)) / wait_base
    norm_queue = float(metrics.get("avg_network_queue_veh", 0.0)) / queue_base
    norm_travel = float(metrics.get("avg_travel_time_s", 0.0)) / travel_base
    norm_delay = float(metrics.get("avg_depart_delay_s", 0.0)) / delay_base
    norm_spill = float(metrics.get("teleports", 0.0)) * 0.5

    j_base = (
        0.35 * norm_wait
        + 0.25 * norm_queue
        + 0.20 * norm_travel
        + 0.10 * norm_spill
        + 0.10 * norm_delay
    )

    # Penalize unfinished trips to prevent survivorship bias
    total_trips = max(1.0, float(metrics.get("completed_trips", 0)) + float(metrics.get("unfinished_trips", 0)))
    unfinished_ratio = float(metrics.get("unfinished_trips", 0)) / total_trips
    j_total = j_base + unfinished_penalty_weight * unfinished_ratio

    # Penalize throughput degradation > throughput_drop_limit
    base_comp = max(1.0, float(baseline.get("completed_trips", 1.0)))
    cur_comp = float(metrics.get("completed_trips", 0.0))
    if (base_comp - cur_comp) / base_comp > throughput_drop_limit:
        j_total += 2.0 * ((base_comp - cur_comp) / base_comp)

    return round(j_total, 6)
