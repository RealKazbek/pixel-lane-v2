"""Road storage capacity estimation supporting heterogeneous lane lengths."""

from __future__ import annotations

from .models import IntersectionGeometry


def estimate_edge_storage_capacity(
    geometry: IntersectionGeometry,
    edge_id: str,
    effective_vehicle_length_m: float = 6.5,
    min_capacity_veh: float = 1.0,
) -> float:
    """K_i = sum_j (L_ij / l_eff), bounded below by min_capacity_veh."""
    if effective_vehicle_length_m <= 0:
        raise ValueError("effective_vehicle_length_m must be positive")
    lanes = geometry.lanes_for_edge(edge_id)
    if not lanes:
        return min_capacity_veh
    cap = sum(max(0.0, lane.length_m) / effective_vehicle_length_m for lane in lanes)
    return max(min_capacity_veh, cap)
