"""Realistic, demand-driven Origin-Destination (OD) traffic generation for SUMO."""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import sumolib


@dataclass(frozen=True)
class TimeProfile:
    """Time-of-day demand multipliers (synthetic profile)."""

    name: str
    # List of (fraction_start, fraction_end, multiplier)
    windows: Tuple[Tuple[float, float, float], ...]


TIME_PROFILES: Dict[str, TimeProfile] = {
    "morning_peak": TimeProfile("morning_peak", ((0.0, 0.25, 0.6), (0.25, 0.65, 1.6), (0.65, 1.0, 0.8))),
    "evening_peak": TimeProfile("evening_peak", ((0.0, 0.30, 0.8), (0.30, 0.75, 1.7), (0.75, 1.0, 0.5))),
    "daytime": TimeProfile("daytime", ((0.0, 1.0, 1.0),)),
    "nighttime": TimeProfile("nighttime", ((0.0, 1.0, 0.3),)),
}


def _entry_exit_edges(net) -> Tuple[List, List]:
    """Identify valid network entry and exit edges weighted by road hierarchy."""
    all_edges = [e for e in net.getEdges() if not e.isSpecial() and e.allows("passenger")]
    entries = [e for e in all_edges if len(e.getIncoming()) == 0]
    exits = [e for e in all_edges if len(e.getOutgoing()) == 0]
    if not entries:
        entries = sorted(all_edges, key=lambda e: e.getLaneNumber() * e.getSpeed(), reverse=True)[: max(4, len(all_edges) // 4)]
    if not exits:
        exits = sorted(all_edges, key=lambda e: e.getLaneNumber() * e.getSpeed(), reverse=True)[: max(4, len(all_edges) // 4)]
    return entries, exits


def from_cv_counts(cv_counts: Dict[str, float], base_target: int = 3000) -> int:
    """Future hook: convert Computer Vision approach counts into total scheduled demand."""
    total = sum(max(0.0, float(v)) for v in cv_counts.values())
    return max(100, int(round(total * 10.0))) if total > 0 else base_target


def generate_od_routes(
    net_path: Path,
    out_rou: Path,
    duration_s: int,
    target_vehicles: int,
    seed: int = 42,
    profile_name: str = "daytime",
    min_headway_s: float = 0.2,
) -> int:
    """Generate deterministic, hierarchy-weighted OD trips at valid network entry points."""
    net = sumolib.net.readNet(str(net_path))
    entries, exits = _entry_exit_edges(net)
    entry_weights = [max(1.0, e.getLaneNumber() * e.getSpeed()) for e in entries]
    exit_weights = [max(1.0, e.getLaneNumber() * e.getSpeed()) for e in exits]

    rng = random.Random(seed)
    od_pairs: List[Tuple[str, str]] = []
    attempts = 0
    while len(od_pairs) < target_vehicles and attempts < target_vehicles * 5:
        attempts += 1
        u = rng.choices(entries, weights=entry_weights, k=1)[0]
        v = rng.choices(exits, weights=exit_weights, k=1)[0]
        if u.getID() != v.getID():
            path, _ = net.getShortestPath(u, v)
            if path and len(path) >= 2:
                od_pairs.append((u.getID(), v.getID()))

    profile = TIME_PROFILES.get(profile_name, TIME_PROFILES["daytime"])
    lines = [
        "<routes>",
        '  <vType id="car" accel="2.6" decel="4.5" length="5.0" minGap="1.5" maxSpeed="13.89" departLane="best" departSpeed="max"/>',
    ]

    last_depart = -min_headway_s
    for i, (u, v) in enumerate(od_pairs):
        frac = i / max(1, len(od_pairs))
        mult = 1.0
        for s_f, e_f, m in profile.windows:
            if s_f <= frac <= e_f:
                mult = m
                break
        base_dep = frac * duration_s
        dep = max(last_depart + min_headway_s / max(0.5, mult), base_dep)
        if dep >= duration_s:
            break
        last_depart = dep
        lines.append(f'  <trip id="od_{i}" type="car" depart="{dep:.1f}" from="{u}" to="{v}" departLane="best" departSpeed="max"/>')

    lines.append("</routes>\n")
    out_rou.parent.mkdir(parents=True, exist_ok=True)
    out_rou.write_text("\n".join(lines), encoding="utf-8")
    return len(lines) - 3
