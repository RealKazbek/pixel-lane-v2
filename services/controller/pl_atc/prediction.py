"""PL-ATC V4 predictive specification (travel time & upstream discharge)."""

from __future__ import annotations


def estimate_travel_time_s(link_length_m: float, free_flow_speed_mps: float) -> float:
    """Estimated platoon travel time between adjacent intersections."""
    if link_length_m <= 0 or free_flow_speed_mps <= 0:
        return 0.0
    return link_length_m / free_flow_speed_mps
