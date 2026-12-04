"""Geometry helpers for arbitrary intersection topologies."""

from __future__ import annotations

from typing import Dict, List

from .models import IntersectionGeometry, LaneGeometry


def edge_lane_count(geometry: IntersectionGeometry, edge_id: str) -> int:
    return len(geometry.lanes_for_edge(edge_id))


def edge_effective_saturation_flow(geometry: IntersectionGeometry, edge_id: str) -> float:
    """Sum of lane saturation flows for an edge, with shared-lane derating."""
    lanes: List[LaneGeometry] = geometry.lanes_for_edge(edge_id)
    if not lanes:
        return 1800.0
    total = 0.0
    for lane in lanes:
        factor = 0.85 if lane.is_shared else 1.0
        total += max(1.0, lane.saturation_flow_vph * factor)
    return total


def edge_speed_limit(geometry: IntersectionGeometry, edge_id: str) -> float:
    lanes = geometry.lanes_for_edge(edge_id)
    if not lanes:
        return 13.89
    return max(1.0, sum(l.speed_limit_mps for l in lanes) / len(lanes))


def conflict_pairs_map(geometry: IntersectionGeometry) -> Dict[str, set[str]]:
    conflicts: Dict[str, set[str]] = {}
    for a, b in geometry.conflicts:
        conflicts.setdefault(a, set()).add(b)
        conflicts.setdefault(b, set()).add(a)
    return conflicts
