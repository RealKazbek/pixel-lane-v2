"""Extended experiment metrics including unfinished trips and p95 waiting time."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List


def _percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = int(round((p / 100.0) * (len(sorted_vals) - 1)))
    return sorted_vals[max(0, min(len(sorted_vals) - 1, idx))]


def parse_tripinfo_extended(tripinfo_path: Path, sim_end_s: float) -> Dict[str, float]:
    """Parse completed and unfinished trips from SUMO tripinfo.xml."""
    if not tripinfo_path.exists():
        return {}
    root = ET.parse(tripinfo_path).getroot()

    waits: List[float] = []
    travels: List[float] = []
    losses: List[float] = []
    dep_delays: List[float] = []
    speeds: List[float] = []
    completed = 0
    unfinished = 0

    for elem in root.findall("tripinfo"):
        arrival = float(elem.attrib.get("arrival", "-1"))
        wait = float(elem.attrib.get("waitingTime", "0"))
        dep_delay = float(elem.attrib.get("departDelay", "0"))
        waits.append(wait)
        dep_delays.append(dep_delay)

        if arrival >= 0:
            completed += 1
            dur = float(elem.attrib.get("duration", "0"))
            loss = float(elem.attrib.get("timeLoss", "0"))
            rlen = float(elem.attrib.get("routeLength", "0"))
            travels.append(dur)
            losses.append(loss)
            if dur > 0:
                speeds.append(rlen / dur)
        else:
            unfinished += 1

    waits_sorted = sorted(waits)
    return {
        "completed_trips": completed,
        "unfinished_trips": unfinished,
        "mean_waiting_time_s": round(sum(waits) / len(waits), 3) if waits else 0.0,
        "median_waiting_time_s": round(_percentile(waits_sorted, 50), 3),
        "p95_waiting_time_s": round(_percentile(waits_sorted, 95), 3),
        "max_waiting_time_s": round(max(waits), 3) if waits else 0.0,
        "avg_travel_time_s": round(sum(travels) / len(travels), 3) if travels else 0.0,
        "avg_time_loss_s": round(sum(losses) / len(losses), 3) if losses else 0.0,
        "avg_depart_delay_s": round(sum(dep_delays) / len(dep_delays), 3) if dep_delays else 0.0,
        "avg_speed_mps": round(sum(speeds) / len(speeds), 3) if speeds else 0.0,
        "sim_end_s": sim_end_s,
    }
