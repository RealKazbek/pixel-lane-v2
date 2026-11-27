"""Санау нәтижесін көзбен тексеру құралдары (ТЗ: ручная проверка точности).

1. Демо видео: санау сызықтары, кезек аймақтары, тректер және санағыштар.
2. Тексеру парағы: әр санау оқиғасының кадрдан кесіндісі (track_id, уақыт,
   бағыт). Адам видеоны қарап өзі санайды да, осы парақпен салыстырады:
   жалған санау (FP) мен өткізіп алған машиналарды (FN) белгілейді.

Іске қосу (репозиторий түбірінен, counter.py-дан кейін):
    python services/vision/review.py data/intersection_pie_ix_sherbrooke.webm
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

from counter import load_config
from detector import CLASS_COLORS

LINE_COLORS = {"north": (255, 255, 0), "south": (255, 0, 255),
               "east": (0, 0, 255), "west": (0, 255, 0)}
THUMB = (240, 160)


def _read_csv(path: str) -> list[dict]:
    if not Path(path).is_file():
        raise ValueError(f"Файл табылмады: {path}")
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def draw_config(frame: np.ndarray, config) -> None:
    for line in config.lines:
        color = LINE_COLORS.get(line.name, (255, 255, 255))
        p1 = tuple(int(v) for v in line.p1)
        p2 = tuple(int(v) for v in line.p2)
        cv2.line(frame, p1, p2, color, 4)
        if line.direction:
            mid = ((p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2)
            tip = (int(mid[0] + line.direction[0] * 60), int(mid[1] + line.direction[1] * 60))
            cv2.arrowedLine(frame, mid, tip, color, 4, tipLength=0.4)
        cv2.putText(frame, line.name, (p1[0] + 8, p1[1] + 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, color, 3)
    for zone in config.queue_zones:
        pts = np.array(zone.polygon, np.int32).reshape(-1, 1, 2)
        cv2.polylines(frame, [pts], True, (0, 165, 255), 2)
        cv2.putText(frame, f"queue {zone.name}", (int(zone.polygon[0][0]), int(zone.polygon[0][1]) - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 165, 255), 2)


def render(video: str, config_path: str, tracks_csv: str, events_csv: str,
           out_video: str, out_sheet: str) -> dict:
    config = load_config(json.loads(Path(config_path).read_text()))
    tracks = defaultdict(list)
    for r in _read_csv(tracks_csv):
        tracks[int(r["frame"])].append(r)
    events = _read_csv(events_csv)
    event_frames = defaultdict(list)
    for e in events:
        event_frames[int(e["frame"])].append(e)
    counted_at: dict[int, int] = {int(e["track_id"]): int(e["frame"]) for e in events}

    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        raise ValueError(f"Видеоны ашу мүмкін болмады: {video}")
    size = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    Path(out_video).parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(out_video, cv2.VideoWriter_fourcc(*"mp4v"), 30.0, size)

    totals = {line.name: 0 for line in config.lines}
    thumbs = []
    frame_idx = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            rows = tracks.get(frame_idx, [])
            t = float(rows[0]["time_s"]) if rows else frame_idx / 30.0
            in_window = t >= config.window_start_s and (
                config.window_end_s is None or t <= config.window_end_s)
            if in_window:
                for e in event_frames.get(frame_idx, []):
                    totals[e["direction"]] += 1
                    row = next((r for r in rows if r["track_id"] == e["track_id"]), None)
                    if row:
                        x1, y1, x2, y2 = (int(float(row[k])) for k in ("x1", "y1", "x2", "y2"))
                        pad = 40
                        crop = frame[max(0, y1 - pad):y2 + pad, max(0, x1 - pad):x2 + pad]
                        thumb = cv2.resize(crop, THUMB)
                        cv2.rectangle(thumb, (0, 0), (THUMB[0], 26), (0, 0, 0), -1)
                        cv2.putText(thumb, f"{e['direction']} #{e['track_id']} {float(e['time_s']):.1f}s",
                                    (4, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
                        thumbs.append(thumb)

                out = frame.copy()
                draw_config(out, config)
                for r in rows:
                    tid = int(r["track_id"])
                    x1, y1, x2, y2 = (int(float(r[k])) for k in ("x1", "y1", "x2", "y2"))
                    just_counted = 0 <= frame_idx - counted_at.get(tid, -999) < 15
                    color = (0, 0, 255) if just_counted else CLASS_COLORS.get(r["class_name"], (255, 255, 255))
                    cv2.rectangle(out, (x1, y1), (x2, y2), color, 6 if just_counted else 2)
                    cv2.putText(out, f"#{tid}", (x1, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                panel = "  ".join(f"{k}: {v}" for k, v in totals.items())
                cv2.rectangle(out, (0, 0), (size[0], 60), (0, 0, 0), -1)
                cv2.putText(out, f"t={t:5.1f}s  {panel}  total: {sum(totals.values())}",
                            (20, 42), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)
                writer.write(out)
            frame_idx += 1
    finally:
        cap.release()
        writer.release()

    if thumbs:
        cols = 5
        while len(thumbs) % cols:
            thumbs.append(np.zeros_like(thumbs[0]))
        grid = np.vstack([np.hstack(thumbs[i:i + cols]) for i in range(0, len(thumbs), cols)])
        Path(out_sheet).parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(out_sheet, grid)
    return {"counts": totals, "review_video": out_video,
            "review_sheet": out_sheet if thumbs else None}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Санауды көзбен тексеру (A3).")
    parser.add_argument("video")
    parser.add_argument("--config", default="services/vision/config.example.json")
    parser.add_argument("--tracks", default="outputs/tracks.csv")
    parser.add_argument("--events", default="outputs/count_events.csv")
    parser.add_argument("--output", default="outputs/counts_review.mp4")
    parser.add_argument("--sheet", default="outputs/count_review_sheet.jpg")
    args = parser.parse_args(argv)
    try:
        result = render(args.video, args.config, args.tracks, args.events,
                        args.output, args.sheet)
    except (OSError, json.JSONDecodeError, ValueError) as err:
        print(f"Қате: {err}")
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
