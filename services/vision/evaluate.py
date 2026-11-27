"""Санау дәлдігін қолмен санаумен салыстыру (ТЗ: ручная проверка точности).

Қолмен санау CSV: direction, time_s (сызықты кесіп өткен шамамен уақыт), vehicle.
Бағдарлама оқиғасы мен қолмен санау бір бағытта және ±tolerance секунд ішінде
болса, жұп болып саналады (әр машина тек бір жұпқа кіреді).

Іске қосу:
    python services/vision/evaluate.py \
        --truth services/vision/evaluation/manual_count_pie_ix_17_47.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

DEFAULT_TOLERANCE_S = 0.6


def _read(path: str) -> list[dict]:
    if not Path(path).is_file():
        raise ValueError(f"Файл табылмады: {path}")
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def match(truth: list[dict], events: list[dict], tolerance_s: float = DEFAULT_TOLERANCE_S) -> dict:
    """Әр бағыт бойынша TP / FP / FN, precision, recall есептейді."""
    # Барлық мүмкін жұптарды уақыт айырмасы бойынша сұрыптап, ең жақындарынан
    # бастап байланыстырамыз — бірінші келген машина көршісінің оқиғасын «ұрламайды».
    candidates = sorted(
        (abs(float(e["time_s"]) - float(t["time_s"])), ti, ei)
        for ti, t in enumerate(truth) for ei, e in enumerate(events)
        if e["direction"] == t["direction"]
        and abs(float(e["time_s"]) - float(t["time_s"])) <= tolerance_s)
    used_t: set[int] = set()
    used: set[int] = set()
    pairs = []
    for _, ti, ei in candidates:
        if ti not in used_t and ei not in used:
            used_t.add(ti)
            used.add(ei)
            pairs.append((truth[ti], events[ei]))
    missed = [t for i, t in enumerate(truth) if i not in used_t]
    false_pos = [e for i, e in enumerate(events) if i not in used]

    def stats(direction: str | None) -> dict:
        def keep(r):
            return direction is None or r["direction"] == direction

        tp = sum(1 for t, _ in pairs if keep(t))
        fp = sum(1 for e in false_pos if keep(e))
        fn = sum(1 for t in missed if keep(t))
        return {
            "manual": tp + fn, "program": tp + fp, "tp": tp, "fp": fp, "fn": fn,
            "precision": round(tp / (tp + fp), 3) if tp + fp else None,
            "recall": round(tp / (tp + fn), 3) if tp + fn else None,
        }

    directions = sorted({r["direction"] for r in truth} | {e["direction"] for e in events})
    return {
        "tolerance_s": tolerance_s,
        "by_direction": {d: stats(d) for d in directions},
        "total": stats(None),
        "false_positives": [{"direction": e["direction"], "track_id": e.get("track_id"),
                             "time_s": float(e["time_s"])} for e in false_pos],
        "missed": [{"direction": t["direction"], "time_s": float(t["time_s"]),
                    "vehicle": t.get("vehicle")} for t in missed],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Санауды қолмен санаумен салыстыру.")
    parser.add_argument("--truth", required=True, help="Қолмен санау CSV")
    parser.add_argument("--events", default="outputs/count_events.csv")
    parser.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE_S)
    parser.add_argument("--output", default="outputs/evaluation.json")
    args = parser.parse_args(argv)
    try:
        result = match(_read(args.truth), _read(args.events), args.tolerance)
    except ValueError as err:
        print(f"Қате: {err}")
        return 1
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
