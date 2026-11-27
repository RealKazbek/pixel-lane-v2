"""Симуляция метрикалары. Әр метриканың есептеу әдісі мен кезеңі осында сипатталған.

Өлшеу кезеңі: симуляцияның басынан (0 с) соңына дейін (simulation_seconds).

| Метрика | Әдіс | Бірлік |
|---|---|---|
| average_waiting_time_s | Мақсатына жеткен әр көліктің күткен уақыты (жылдамдығы < 0.1 м/с болған секундтар, SUMO tripinfo `waitingTime`), орташасы | с |
| average_travel_time_s | Мақсатына жеткен әр көліктің жолда болған уақыты (tripinfo `duration`), орташасы | с |
| average_speed_mps | Әр көліктің маршрут ұзындығы / жол уақыты (`routeLength / duration`), орташасы | м/с |
| average_queue_length_vehicles | Әр симуляция қадамында (1 с) төрт кіреберістегі тұрған көліктер саны (жылдамдығы < 0.1 м/с), барлық қадамдар бойынша орташа | көлік |
| throughput_vehicles | Симуляция кезеңінде **маршрутын толық аяқтаған** (желіден шыққан) көліктер саны | көлік |

Кезеңнің соңында желіде қалған көліктер жол / күту уақытына кірмейді —
сондықтан vehicles_in_network_at_end бөлек көрсетіледі: ол үлкен болса, жол
уақыты орташасы шындықтан жақсырақ көрінуі мүмкін.
"""

from __future__ import annotations

import statistics
import xml.etree.ElementTree as ET
from pathlib import Path

METRIC_KEYS = (
    "average_waiting_time_s",
    "average_travel_time_s",
    "average_queue_length_vehicles",
    "throughput_vehicles",
    "average_speed_mps",
)


def parse_tripinfo(path: str | Path) -> list[dict]:
    """SUMO tripinfo-output XML → көліктер тізімі."""
    trips = []
    for _, el in ET.iterparse(str(path)):
        if el.tag == "tripinfo":
            trips.append({
                "id": el.get("id"),
                "depart": float(el.get("depart")),
                "arrival": float(el.get("arrival")),
                "duration": float(el.get("duration")),
                "waiting_time": float(el.get("waitingTime")),
                "route_length": float(el.get("routeLength")),
            })
            el.clear()
    return trips


def trip_metrics(trips: list[dict], simulation_seconds: float) -> dict:
    """Мақсатына жеткен көліктер бойынша метрикалар."""
    done = [t for t in trips if t["arrival"] <= simulation_seconds]
    if not done:
        return {"average_waiting_time_s": None, "average_travel_time_s": None,
                "average_speed_mps": None, "throughput_vehicles": 0}
    return {
        "average_waiting_time_s": round(statistics.fmean(t["waiting_time"] for t in done), 2),
        "average_travel_time_s": round(statistics.fmean(t["duration"] for t in done), 2),
        "average_speed_mps": round(statistics.fmean(
            t["route_length"] / t["duration"] for t in done if t["duration"] > 0), 2),
        "throughput_vehicles": len(done),
    }


def summarize_runs(runs: list[dict]) -> list[dict]:
    """Прогондарды (сценарий, режим) бойынша топтап, орташа, std және n береді."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in runs:
        groups.setdefault((r["scenario_id"], r["mode"]), []).append(r)
    summary = []
    for (scenario, mode), items in sorted(groups.items()):
        row = {"scenario_id": scenario, "mode": mode, "runs": len(items),
               "seeds": sorted(r["seed"] for r in items)}
        for key in METRIC_KEYS + ("vehicles_in_network_at_end", "teleports"):
            values = [r["metrics"][key] for r in items if r["metrics"].get(key) is not None]
            row[key] = round(statistics.fmean(values), 2) if values else None
            row[f"{key}_std"] = round(statistics.stdev(values), 2) if len(values) > 1 else 0.0
        summary.append(row)
    return summary


def compare(summary: list[dict], baseline: str = "fixed", candidate: str = "adaptive") -> list[dict]:
    """Әр сценарийде candidate режимінің baseline-ға қатысты өзгерісі (%)."""
    by = {(r["scenario_id"], r["mode"]): r for r in summary}
    out = []
    for scenario in sorted({r["scenario_id"] for r in summary}):
        f, a = by.get((scenario, baseline)), by.get((scenario, candidate))
        if not f or not a:
            continue
        row = {"scenario_id": scenario, "baseline": baseline, "candidate": candidate}
        for key in METRIC_KEYS:
            if f[key] in (None, 0) or a[key] is None:
                row[f"{key}_change_pct"] = None
            else:
                row[f"{key}_change_pct"] = round((a[key] - f[key]) / f[key] * 100, 1)
        out.append(row)
    return out
