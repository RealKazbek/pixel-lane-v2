"""A2. Трекинг: ByteTrack арқылы әр көлікке тұрақты track_id беру.

Детектор (A1) әр кадрды бөлек көреді. Трекер көрші кадрлардағы рамкаларды
байланыстырып, бір машинаға бір ID береді. A3-те санау сызығы осы ID мен
центр траекториясы арқылы жұмыс істейді.

Іске қосу (репозиторий түбірінен):
    python services/vision/tracker.py data/video.mp4 --device mps
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import cv2
import numpy as np

from detector import CLASS_COLORS, DEFAULT_MODEL, VEHICLE_CLASSES

DEFAULT_TRACKER = "bytetrack.yaml"  # ultralytics ішіндегі ByteTrack баптаулары
# ByteTrack әлсіз рамкаларды да (екінші кезеңде) пайдаланады, сондықтан
# детектордың шегін төмен қоямыз; жаңа трек ашу шегін трекер өзі тексереді.
DETECTION_CONFIDENCE = 0.1
DEFAULT_TRAIL = 30          # траекторияда сақталатын соңғы центрлер саны
DEFAULT_MAX_AGE = 30        # трек осынша кадр көрінбесе, тарихтан өшіріледі
SHORT_TRACK_FRAMES = 5      # бұдан қысқа трек «тұрақсыз» деп есептеледі


@dataclass(frozen=True)
class TrackedObject:
    """Бір кадрдағы бір трекке тиесілі көлік."""

    track_id: int
    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)


def parse_tracks(
    boxes_xyxy: Iterable[Iterable[float]],
    track_ids: Iterable[int | None] | None,
    class_ids: Iterable[int],
    confidences: Iterable[float],
    allowed: dict[int, str] = VEHICLE_CLASSES,
) -> list[TrackedObject]:
    """Трекер шығысынан ID-сі бар көліктерді ғана қалдырады.

    ID жоқ рамка (трекер әлі растамаған) өткізіліп жіберіледі.
    """
    if track_ids is None:
        return []
    objects = []
    for box, tid, cls_id, conf in zip(boxes_xyxy, track_ids, class_ids, confidences):
        if tid is None or int(cls_id) not in allowed:
            continue
        x1, y1, x2, y2 = (float(v) for v in box)
        objects.append(TrackedObject(int(tid), allowed[int(cls_id)],
                                     round(float(conf), 3), x1, y1, x2, y2))
    return objects


@dataclass
class TrackState:
    class_name: str
    first_frame: int
    last_frame: int
    frames_seen: int = 0
    trail: deque = field(default_factory=deque)


class TrackHistory:
    """Әр track_id үшін траектория мен статистиканы сақтайды.

    Машина бірнеше кадрға жоғалып (мысалы, автобус жапқанда) қайта шықса,
    ByteTrack сол ID-ді қайтарады және тарих жалғасады. max_age кадрдан
    ұзақ көрінбеген тректер белсенді тізімнен шығарылады, бірақ
    статистикада қалады.
    """

    def __init__(self, trail_length: int = DEFAULT_TRAIL, max_age: int = DEFAULT_MAX_AGE):
        self.trail_length = trail_length
        self.max_age = max_age
        self.active: dict[int, TrackState] = {}
        self.finished: dict[int, TrackState] = {}
        self.frame_index = -1

    def update(self, objects: list[TrackedObject]) -> None:
        self.frame_index += 1
        for obj in objects:
            state = self.active.get(obj.track_id) or self.finished.pop(obj.track_id, None)
            if state is None:
                state = TrackState(obj.class_name, self.frame_index, self.frame_index,
                                   trail=deque(maxlen=self.trail_length))
            state.last_frame = self.frame_index
            state.frames_seen += 1
            state.trail.append(obj.center)
            self.active[obj.track_id] = state

        for tid in [t for t, s in self.active.items()
                    if self.frame_index - s.last_frame > self.max_age]:
            self.finished[tid] = self.active.pop(tid)

    def trail(self, track_id: int) -> list[tuple[float, float]]:
        state = self.active.get(track_id)
        return list(state.trail) if state else []

    def summary(self) -> dict:
        tracks = {**self.finished, **self.active}
        lengths = [s.frames_seen for s in tracks.values()]
        if not lengths:
            return {"unique_tracks": 0, "avg_track_frames": 0.0,
                    "median_track_frames": 0, "short_tracks": 0,
                    "short_track_ratio": 0.0, "tracks_per_class": {}}
        per_class: dict[str, int] = {}
        for s in tracks.values():
            per_class[s.class_name] = per_class.get(s.class_name, 0) + 1
        short = sum(1 for n in lengths if n < SHORT_TRACK_FRAMES)
        return {
            "unique_tracks": len(lengths),
            "avg_track_frames": round(sum(lengths) / len(lengths), 1),
            "median_track_frames": int(np.median(lengths)),
            "short_tracks": short,
            "short_track_ratio": round(short / len(lengths), 3),
            "tracks_per_class": per_class,
        }


class VehicleTracker:
    """YOLO + ByteTrack. Кадрларды ретімен беру керек (persist=True)."""

    def __init__(self, model_path: str = DEFAULT_MODEL, tracker: str = DEFAULT_TRACKER,
                 device: str | None = None) -> None:
        from ultralytics import YOLO

        self.model = YOLO(model_path)
        self.tracker = tracker
        self.device = device

    def track(self, frame: np.ndarray) -> list[TrackedObject]:
        result = self.model.track(
            frame,
            persist=True,
            tracker=self.tracker,
            conf=DETECTION_CONFIDENCE,
            classes=list(VEHICLE_CLASSES),
            device=self.device,
            verbose=False,
        )[0]
        boxes = result.boxes
        ids = boxes.id.int().cpu().tolist() if boxes.id is not None else None
        return parse_tracks(boxes.xyxy.cpu().numpy(), ids,
                            boxes.cls.cpu().numpy(), boxes.conf.cpu().numpy())


def draw_tracks(frame: np.ndarray, objects: list[TrackedObject],
                history: TrackHistory) -> np.ndarray:
    """Рамка, «#ID класс» белгісі және траектория сызығы."""
    out = frame.copy()
    for obj in objects:
        color = CLASS_COLORS.get(obj.class_name, (255, 255, 255))
        trail = history.trail(obj.track_id)
        if len(trail) > 1:
            pts = np.array(trail, np.int32).reshape(-1, 1, 2)
            cv2.polylines(out, [pts], False, color, 2)
        p1, p2 = (int(obj.x1), int(obj.y1)), (int(obj.x2), int(obj.y2))
        cv2.rectangle(out, p1, p2, color, 2)
        label = f"#{obj.track_id} {obj.class_name}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
        cv2.rectangle(out, (p1[0], p1[1] - th - 10), (p1[0] + tw + 8, p1[1]), color, -1)
        cv2.putText(out, label, (p1[0] + 4, p1[1] - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    return out


def process_video(video_path: str, tracker: VehicleTracker, output_path: str | None,
                  csv_path: str | None, max_frames: int | None = None,
                  show: bool = False, fps_override: float | None = None) -> dict:
    """Видеоны трекингпен өңдейді. CSV-ге әр кадрдағы әр трек жазылады (A3 үшін)."""
    if not Path(video_path).is_file():
        raise ValueError(f"Файл табылмады: {video_path}")
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Видеоны ашу мүмкін болмады: {video_path}")

    fps = fps_override or cap.get(cv2.CAP_PROP_FPS)
    if not 1 <= fps <= 240:  # WebM метадеректері жиі қате
        fps = 30.0
    size = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))

    writer = csv_file = csv_writer = None
    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    if csv_path:
        Path(csv_path).parent.mkdir(parents=True, exist_ok=True)
        csv_file = open(csv_path, "w", newline="")
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(["frame", "time_s", "track_id", "class_name",
                             "confidence", "cx", "cy", "x1", "y1", "x2", "y2"])

    history = TrackHistory()
    frames = 0
    started = time.perf_counter()
    try:
        while max_frames is None or frames < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            objects = tracker.track(frame)
            history.update(objects)

            if csv_writer:
                t = round(frames / fps, 3)
                for o in objects:
                    cx, cy = o.center
                    csv_writer.writerow([frames, t, o.track_id, o.class_name, o.confidence,
                                         round(cx, 1), round(cy, 1), round(o.x1, 1),
                                         round(o.y1, 1), round(o.x2, 1), round(o.y2, 1)])
            frames += 1

            if writer or show:
                annotated = draw_tracks(frame, objects, history)
                cv2.putText(annotated, f"frame {frames}  tracks {len(objects)}",
                            (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
                if writer:
                    writer.write(annotated)
                if show:
                    cv2.imshow("Pixel Lane - tracking", annotated)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
    finally:
        cap.release()
        if writer:
            writer.release()
        if csv_file:
            csv_file.close()
        if show:
            cv2.destroyAllWindows()

    if frames == 0:
        raise ValueError(f"Видео бос немесе бүлінген: {video_path}")

    elapsed = time.perf_counter() - started
    return {
        "source": Path(video_path).name,
        "frames_processed": frames,
        "video_fps": round(fps, 2),
        "processing_fps": round(frames / elapsed, 1),
        "tracker": tracker.tracker,
        # Назар аударыңыз: unique_tracks — өткен машиналар саны ЕМЕС.
        # Тұрақ тұрған машиналар, ID ауысулары және камера қозғалысы оны бұрмалайды.
        # Нақты санау A3 (санау сызығы) арқылы жасалады.
        **history.summary(),
        "output_video": output_path,
        "tracks_csv": csv_path,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="YOLO + ByteTrack трекингі (A2).")
    parser.add_argument("video")
    parser.add_argument("--output", default="outputs/tracks.mp4",
                        help="ID бар видео (бос жол = сақтамау)")
    parser.add_argument("--csv", default="outputs/tracks.csv",
                        help="Әр кадрдағы тректер (бос жол = сақтамау)")
    parser.add_argument("--summary", default="outputs/tracks_summary.json")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--tracker", default=DEFAULT_TRACKER)
    parser.add_argument("--device", default=None, help="cpu, mps немесе cuda:0")
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--fps", type=float, default=None)
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--config", default=None, help="JSON конфигурация")
    args = parser.parse_args(argv)

    if args.config:
        try:
            config = json.loads(Path(args.config).read_text())
        except (OSError, json.JSONDecodeError) as err:
            print(f"Қате: конфигурацияны оқу мүмкін болмады ({args.config}): {err}")
            return 1
        args.model = config.get("model", args.model)
        args.tracker = config.get("tracker", args.tracker)

    try:
        tracker = VehicleTracker(args.model, args.tracker, args.device)
        summary = process_video(args.video, tracker, args.output or None, args.csv or None,
                                args.max_frames, args.show, args.fps)
    except ValueError as err:
        print(f"Қате: {err}")
        return 1

    Path(args.summary).parent.mkdir(parents=True, exist_ok=True)
    Path(args.summary).write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
