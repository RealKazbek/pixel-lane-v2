"""A1. Детекция: алдын ала оқытылған YOLO арқылы көліктерді табу.

YOLO тек «осы кадрда машина бар» дейді. Бір машинаның көрші кадрларда
бір екенін әлі білмейді: ол үшін tracker.py (A2) керек.

Іске қосу:
    python services/vision/detector.py data/video.mp4 --output outputs/detections.mp4
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import cv2
import numpy as np

# COCO датасетіндегі көлік кластары: {class_id: атауы}.
# Ешқандай басқа класс (адам, велосипед, бағдаршам) есептелмейді.
VEHICLE_CLASSES: dict[int, str] = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}

DEFAULT_MODEL = "models/yolo11n.pt"  # жоқ болса, ultralytics өзі жүктейді
DEFAULT_CONFIDENCE = 0.35

CLASS_COLORS: dict[str, tuple[int, int, int]] = {  # BGR
    "car": (0, 200, 255),
    "motorcycle": (255, 0, 200),
    "bus": (0, 255, 0),
    "truck": (255, 128, 0),
}


@dataclass(frozen=True)
class Detection:
    """Бір кадрдағы бір көліктің рамкасы."""

    x1: float
    y1: float
    x2: float
    y2: float
    class_name: str
    confidence: float

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)


def filter_vehicles(
    boxes_xyxy: Iterable[Iterable[float]],
    class_ids: Iterable[int],
    confidences: Iterable[float],
    min_confidence: float = DEFAULT_CONFIDENCE,
    allowed: dict[int, str] = VEHICLE_CLASSES,
) -> list[Detection]:
    """YOLO шығысынан тек көлік кластарын және сенімді рамкаларды қалдырады.

    Модельге тәуелсіз таза функция, сондықтан тестпен оңай тексеріледі.
    """
    detections = []
    for box, cls_id, conf in zip(boxes_xyxy, class_ids, confidences):
        cls_id = int(cls_id)
        conf = float(conf)
        if cls_id not in allowed or conf < min_confidence:
            continue
        x1, y1, x2, y2 = (float(v) for v in box)
        detections.append(Detection(x1, y1, x2, y2, allowed[cls_id], round(conf, 3)))
    return detections


class VehicleDetector:
    """YOLO моделінің үстіндегі жұқа қабат."""

    def __init__(
        self,
        model_path: str = DEFAULT_MODEL,
        min_confidence: float = DEFAULT_CONFIDENCE,
        device: str | None = None,
    ) -> None:
        from ultralytics import YOLO  # ауыр импорт: тек қажет кезде

        self.model = YOLO(model_path)
        self.min_confidence = min_confidence
        self.device = device

    def detect(self, frame: np.ndarray) -> list[Detection]:
        result = self.model.predict(
            frame,
            conf=self.min_confidence,
            classes=list(VEHICLE_CLASSES),
            device=self.device,
            verbose=False,
        )[0]
        boxes = result.boxes
        return filter_vehicles(
            boxes.xyxy.cpu().numpy(),
            boxes.cls.cpu().numpy(),
            boxes.conf.cpu().numpy(),
            self.min_confidence,
        )


def draw_detections(frame: np.ndarray, detections: list[Detection]) -> np.ndarray:
    """Кадрға рамкалар мен белгілерді салады (кадрдың көшірмесін қайтарады)."""
    out = frame.copy()
    for d in detections:
        color = CLASS_COLORS.get(d.class_name, (255, 255, 255))
        p1, p2 = (int(d.x1), int(d.y1)), (int(d.x2), int(d.y2))
        cv2.rectangle(out, p1, p2, color, 2)
        label = f"{d.class_name} {d.confidence:.2f}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        cv2.rectangle(out, (p1[0], p1[1] - th - 8), (p1[0] + tw + 6, p1[1]), color, -1)
        cv2.putText(out, label, (p1[0] + 3, p1[1] - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
    return out


def process_video(
    video_path: str,
    output_path: str | None,
    detector: VehicleDetector,
    max_frames: int | None = None,
    show: bool = False,
    fps_override: float | None = None,
) -> dict:
    """Видеоны кадрма-кадр өңдейді, рамкалы видео мен қорытынды статистиканы береді."""
    if not Path(video_path).is_file():
        raise ValueError(f"Файл табылмады: {video_path}")
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Видеоны ашу мүмкін болмады: {video_path}")

    fps = fps_override or cap.get(cv2.CAP_PROP_FPS)
    if not 1 <= fps <= 240:  # WebM метадеректері жиі қате
        fps = 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    writer = None
    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*"mp4v"),
                                 fps, (width, height))

    frames = 0
    per_class: Counter[str] = Counter()
    max_in_frame = 0
    started = time.perf_counter()
    try:
        while max_frames is None or frames < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            detections = detector.detect(frame)
            frames += 1
            per_class.update(d.class_name for d in detections)
            max_in_frame = max(max_in_frame, len(detections))

            if writer or show:
                annotated = draw_detections(frame, detections)
                cv2.putText(annotated, f"frame {frames}  vehicles {len(detections)}",
                            (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
                if writer:
                    writer.write(annotated)
                if show:
                    cv2.imshow("Pixel Lane - detection", annotated)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
    finally:
        cap.release()
        if writer:
            writer.release()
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
        # Назар аударыңыз: бұл «рамка × кадр» қосындысы, өткен машиналар саны ЕМЕС.
        # Нақты санау tracker + counting line (A2/A3) арқылы жасалады.
        "detections_per_class": dict(per_class),
        "avg_vehicles_per_frame": round(sum(per_class.values()) / frames, 2),
        "max_vehicles_in_frame": max_in_frame,
        "output_video": output_path,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="YOLO арқылы көлік детекциясы (A1).")
    parser.add_argument("video", help="Кіріс видео жолы")
    parser.add_argument("--output", default="outputs/detections.mp4",
                        help="Рамкалы видео (бос жол = сақтамау)")
    parser.add_argument("--summary", default="outputs/detections_summary.json")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--conf", type=float, default=DEFAULT_CONFIDENCE)
    parser.add_argument("--device", default=None, help="cpu, mps немесе cuda:0")
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--fps", type=float, default=None,
                        help="Метадеректер қате болса, FPS-ті қолмен беру")
    parser.add_argument("--show", action="store_true", help="Демо терезесін көрсету")
    parser.add_argument("--config", default=None,
                        help="JSON конфигурация (config.example.json қараңыз)")
    args = parser.parse_args(argv)

    if args.config:
        try:
            config = json.loads(Path(args.config).read_text())
        except (OSError, json.JSONDecodeError) as err:
            print(f"Қате: конфигурацияны оқу мүмкін болмады ({args.config}): {err}")
            return 1
        args.model = config.get("model", args.model)
        args.conf = float(config.get("confidence", args.conf))

    try:
        detector = VehicleDetector(args.model, args.conf, args.device)
        summary = process_video(args.video, args.output or None, detector,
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
