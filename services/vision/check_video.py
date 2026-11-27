"""Бірінші тексеру: видео оқылатынын тексеріп, FPS, кадр өлшемі және кадр санын шығарады.

Іске қосу:
    python services/vision/check_video.py path/to/video.mp4
"""

import sys
from pathlib import Path

import cv2

MAX_PLAUSIBLE_FPS = 240


def video_info(path: str) -> dict:
    """Видео туралы негізгі ақпаратты қайтарады. Оқылмаса ValueError лақтырады."""
    if not Path(path).is_file():
        raise ValueError(f"Файл табылмады: {path}")

    cap = cv2.VideoCapture(path)
    try:
        if not cap.isOpened():
            raise ValueError(f"Видеоны ашу мүмкін болмады: {path}")

        ok, _ = cap.read()
        if not ok:
            raise ValueError(f"Видео бос немесе бүлінген: {path}")

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        source = "metadata"

        # WebM/OGV файлдарында метадеректер жиі қате (мысалы fps=30000).
        # Мұндай жағдайда кадрларды нақты санап, уақыт белгісінен FPS есептейміз.
        if not 1 <= fps <= MAX_PLAUSIBLE_FPS or frames <= 0:
            frames, last_ms = 1, 0.0  # бірінші кадр жоғарыда оқылды
            while cap.grab():
                frames += 1
                last_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
            fps = (frames - 1) / (last_ms / 1000) if last_ms > 0 else 0.0
            source = "counted"

        return {
            "fps": round(fps, 2),
            "width": width,
            "height": height,
            "frame_count": frames,
            "duration_seconds": round(frames / fps, 1) if fps else None,
            "source": source,
        }
    finally:
        cap.release()


def main() -> int:
    if len(sys.argv) != 2:
        print("Қолданылуы: python services/vision/check_video.py <video_path>")
        return 2
    try:
        info = video_info(sys.argv[1])
    except ValueError as err:
        print(f"Қате: {err}")
        return 1
    for key, value in info.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
