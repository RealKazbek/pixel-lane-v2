"""A3. Санау: трек санау сызығын қажетті бағытта кесіп өткенде ғана есептеледі.

Кіріс — tracker.py шығарған tracks.csv (әр кадрдағы әр трек). Шығыс — ТЗ-дағы
Vision келісімшарты бойынша интервалдық JSON және әр санау оқиғасының CSV-і.

Үш көрсеткіш бір-бірінен бөлек есептеледі (ТЗ талабы):
    vehicle_counts   — интервалда сызықты кесіп өткен машиналар саны;
    visible_vehicles — кадрда көрініп тұрған машиналар (орташа / максимум);
    queue_length     — кезек аймағында тұрған машиналар; vehicle_counts-тан
                       шығарылмайды, жеке аймақ пен жылдамдық бойынша бағаланады.

Іске қосу (репозиторий түбірінен):
    python services/vision/counter.py --tracks outputs/tracks.csv \
        --config services/vision/config.example.json
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

ALLOWED_DIRECTIONS = ("north", "south", "east", "west")
DEFAULT_MIN_TRACK_FRAMES = 3
DEFAULT_QUEUE_MAX_SPEED = 15.0  # px/s — бұдан баяу машина «тұр» деп есептеледі
SPEED_WINDOW_FRAMES = 10        # санау кезіндегі жылдамдық осынша соңғы кадр бойынша

Point = tuple[float, float]


# ---------------------------------------------------------------- геометрия

def _cross(o: Point, a: Point, b: Point) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def segments_intersect(p1: Point, p2: Point, q1: Point, q2: Point) -> bool:
    """p1-p2 және q1-q2 кесінділері қиылыса ма (шетіне тию де есептеледі)."""
    d1, d2 = _cross(q1, q2, p1), _cross(q1, q2, p2)
    d3, d4 = _cross(p1, p2, q1), _cross(p1, p2, q2)
    if ((d1 > 0) != (d2 > 0)) and d1 != 0 and d2 != 0 and \
       ((d3 > 0) != (d4 > 0)) and d3 != 0 and d4 != 0:
        return True

    def on_segment(a: Point, b: Point, c: Point) -> bool:
        return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and \
               min(a[1], b[1]) <= c[1] <= max(a[1], b[1])

    return (d1 == 0 and on_segment(q1, q2, p1)) or (d2 == 0 and on_segment(q1, q2, p2)) or \
           (d3 == 0 and on_segment(p1, p2, q1)) or (d4 == 0 and on_segment(p1, p2, q2))


def point_in_polygon(pt: Point, polygon: list[Point]) -> bool:
    """Ray casting әдісі."""
    x, y = pt
    inside = False
    j = len(polygon) - 1
    for i, (xi, yi) in enumerate(polygon):
        xj, yj = polygon[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


# ---------------------------------------------------------------- конфигурация

@dataclass(frozen=True)
class CountingLine:
    """Бір кіреберістің санау сызығы.

    direction — машинаның қозғалыс бағыты (кадрдағы вектор), мысалы [1, 0] =
    оңға қарай. Сызықты осы бағытпен (скаляр көбейтінді > 0) кесіп өткен трек
    ғана саналады. None — кез келген бағыт.
    """

    name: str
    p1: Point
    p2: Point
    direction: Point | None = None

    def crossed(self, prev: Point, cur: Point) -> bool:
        if prev == cur or not segments_intersect(prev, cur, self.p1, self.p2):
            return False
        if self.direction is None:
            return True
        move = (cur[0] - prev[0], cur[1] - prev[1])
        return move[0] * self.direction[0] + move[1] * self.direction[1] > 0


@dataclass(frozen=True)
class QueueZone:
    """Кезек аймағы: ішінде баяу (≈ тұрған) машиналар кезек деп саналады."""

    name: str
    polygon: list[Point]
    max_speed_px_s: float = DEFAULT_QUEUE_MAX_SPEED


@dataclass(frozen=True)
class CountingConfig:
    intersection_id: str
    interval_seconds: float
    lines: list[CountingLine]
    queue_zones: list[QueueZone]
    window_start_s: float = 0.0
    window_end_s: float | None = None
    min_track_frames: int = DEFAULT_MIN_TRACK_FRAMES
    min_speed_px_s: float = 0.0  # 0 = сүзгі өшірулі
    recording_start: str | None = None  # видео басталған нақты уақыт (ISO), белгісіз болса None


def _point(value, what: str) -> Point:
    if not (isinstance(value, (list, tuple)) and len(value) == 2
            and all(isinstance(v, (int, float)) for v in value)):
        raise ValueError(f"{what}: [x, y] түріндегі екі сан болуы керек, берілгені {value!r}")
    return (float(value[0]), float(value[1]))


def load_config(data: dict) -> CountingConfig:
    """JSON-нан конфигурацияны оқып, тексереді. Қате болса түсінікті ValueError."""
    counting = data.get("counting")
    if not isinstance(counting, dict):
        raise ValueError("Конфигурацияда 'counting' бөлімі жоқ")

    interval = counting.get("interval_seconds", data.get("interval_seconds", 60))
    if not isinstance(interval, (int, float)) or interval <= 0:
        raise ValueError(f"interval_seconds оң сан болуы керек, берілгені {interval!r}")

    lines = []
    for name, spec in (counting.get("lines") or {}).items():
        if name not in ALLOWED_DIRECTIONS:
            raise ValueError(f"Белгісіз бағыт '{name}'. Рұқсат етілгені: {ALLOWED_DIRECTIONS}")
        direction = spec.get("direction")
        lines.append(CountingLine(
            name,
            _point(spec.get("p1"), f"lines.{name}.p1"),
            _point(spec.get("p2"), f"lines.{name}.p2"),
            _point(direction, f"lines.{name}.direction") if direction is not None else None,
        ))
    if not lines:
        raise ValueError("Кемінде бір санау сызығы (counting.lines) керек")

    zones = []
    for name, spec in (counting.get("queue_zones") or {}).items():
        if name not in ALLOWED_DIRECTIONS:
            raise ValueError(f"Белгісіз бағыт '{name}' (queue_zones)")
        polygon = [_point(p, f"queue_zones.{name}.polygon") for p in spec.get("polygon", [])]
        if len(polygon) < 3:
            raise ValueError(f"queue_zones.{name}.polygon кемінде 3 нүкте болуы керек")
        zones.append(QueueZone(name, polygon,
                               float(spec.get("max_speed_px_s", DEFAULT_QUEUE_MAX_SPEED))))

    window = counting.get("time_window_s") or {}
    start = float(window.get("start", 0.0))
    end = window.get("end")
    if end is not None and float(end) <= start:
        raise ValueError("time_window_s.end start-тан үлкен болуы керек")

    return CountingConfig(
        intersection_id=str(data.get("intersection_id", "intersection_001")),
        interval_seconds=float(interval),
        lines=lines,
        queue_zones=zones,
        window_start_s=start,
        window_end_s=float(end) if end is not None else None,
        min_track_frames=int(counting.get("min_track_frames", DEFAULT_MIN_TRACK_FRAMES)),
        min_speed_px_s=float(counting.get("min_speed_px_s", 0.0)),
        recording_start=data.get("recording_start"),
    )


# ---------------------------------------------------------------- санау

@dataclass(frozen=True)
class TrackPoint:
    """Бір кадрдағы бір трек (tracks.csv жолы)."""

    frame: int
    time_s: float
    track_id: int
    class_name: str
    cx: float
    cy: float


@dataclass(frozen=True)
class CountEvent:
    direction: str
    track_id: int
    class_name: str
    frame: int
    time_s: float


class LineCounter:
    """Сызық кесілуін анықтайды. Бір track_id бір сызықта тек бір рет саналады.

    Расталған кесу = (1) трек кемінде min_track_frames кадр көрінген,
    (2) алдыңғы және қазіргі центрлер арасындағы кесінді санау сызығын
    қияды, (3) қозғалыс бағыты сызықтың direction-ына сәйкес,
    (4) соңғы кадрлардағы жылдамдық min_speed_px_s-тан кем емес.
    ByteTrack ID-ді қайта пайдаланбайды, сондықтан «саналған» жиын бүкіл
    өңдеу бойы сақталады — интервал шекарасында да қайта саналмайды.
    """

    def __init__(self, lines: list[CountingLine], min_track_frames: int = DEFAULT_MIN_TRACK_FRAMES,
                 min_speed_px_s: float = 0.0):
        self.lines = lines
        self.min_track_frames = min_track_frames
        self.min_speed_px_s = min_speed_px_s
        self.history: dict[int, deque] = defaultdict(lambda: deque(maxlen=SPEED_WINDOW_FRAMES))
        self.frames_seen: dict[int, int] = defaultdict(int)
        self.counted: dict[str, set[int]] = {line.name: set() for line in lines}

    def speed(self, track_id: int) -> float:
        """Соңғы бірнеше кадрдағы орташа жылдамдық, px/s."""
        h = self.history[track_id]
        if len(h) < 2 or h[-1][0] <= h[0][0]:
            return 0.0
        return math.dist(h[0][1], h[-1][1]) / (h[-1][0] - h[0][0])

    def update(self, points: Iterable[TrackPoint]) -> list[CountEvent]:
        events = []
        for p in points:
            cur = (p.cx, p.cy)
            history = self.history[p.track_id]
            prev = history[-1][1] if history else None
            history.append((p.time_s, cur))
            self.frames_seen[p.track_id] += 1
            if prev is None or self.frames_seen[p.track_id] < self.min_track_frames:
                continue
            # Камера сәл бұрылғанда тұрған машина да кадрда «жылжиды»; мұндай
            # баяу ығысу санау сызығын кессе де, машина өтті деп есептелмейді.
            if self.min_speed_px_s and self.speed(p.track_id) < self.min_speed_px_s:
                continue
            for line in self.lines:
                if p.track_id in self.counted[line.name]:
                    continue
                if line.crossed(prev, cur):
                    self.counted[line.name].add(p.track_id)
                    events.append(CountEvent(line.name, p.track_id, p.class_name,
                                             p.frame, p.time_s))
        return events


class QueueEstimator:
    """Әр кадрда әр кезек аймағындағы тұрған машиналар санын береді."""

    def __init__(self, zones: list[QueueZone]):
        self.zones = zones
        self.last: dict[int, tuple[float, Point]] = {}

    def update(self, points: Iterable[TrackPoint]) -> dict[str, int]:
        counts = {z.name: 0 for z in self.zones}
        for p in points:
            cur = (p.cx, p.cy)
            prev = self.last.get(p.track_id)
            self.last[p.track_id] = (p.time_s, cur)
            if prev is None or p.time_s <= prev[0]:
                continue  # жылдамдықты бағалау үшін алдыңғы нүкте керек
            speed = math.dist(prev[1], cur) / (p.time_s - prev[0])
            for z in self.zones:
                if speed <= z.max_speed_px_s and point_in_polygon(cur, z.polygon):
                    counts[z.name] += 1
        return counts


# ---------------------------------------------------------------- интервалдар

def _timestamp(recording_start: str | None, offset_s: float) -> str | None:
    if not recording_start:
        return None
    from datetime import datetime, timedelta

    start = datetime.fromisoformat(recording_start.replace("Z", "+00:00"))
    return (start + timedelta(seconds=offset_s)).isoformat().replace("+00:00", "Z")


def count_tracks(points: Iterable[TrackPoint], config: CountingConfig,
                 source: str | None = None) -> tuple[list[dict], list[CountEvent]]:
    """Тректерді интервалдарға бөліп санайды.

    points кадр реті бойынша болуы керек. Тек time_window ішіндегі кадрлар
    қаралады; соңғы толық емес интервал да шығарылады (interval_seconds
    өрісінде нақты ұзақтығы көрсетіледі).
    """
    counter = LineCounter(config.lines, config.min_track_frames, config.min_speed_px_s)
    queues = QueueEstimator(config.queue_zones)
    start, end, step = config.window_start_s, config.window_end_s, config.interval_seconds

    by_frame: dict[int, list[TrackPoint]] = defaultdict(list)
    frame_time: dict[int, float] = {}
    for p in points:
        if p.time_s < start or (end is not None and p.time_s > end):
            continue
        by_frame[p.frame].append(p)
        frame_time[p.frame] = p.time_s

    last_time = max(frame_time.values(), default=start)
    window_end = end if end is not None else last_time
    n_intervals = max(1, math.ceil((window_end - start) / step - 1e-9))

    def interval_index(t: float) -> int:
        # Терезенің дәл соңындағы кадр соңғы интервалға жатады.
        return min(int((t - start) // step), n_intervals - 1)

    events: list[CountEvent] = []
    buckets: dict[int, dict] = defaultdict(lambda: {
        "visible": [], "queue": defaultdict(list)})
    for frame in sorted(by_frame):
        pts = by_frame[frame]
        b = buckets[interval_index(frame_time[frame])]
        b["visible"].append(len(pts))
        for name, n in queues.update(pts).items():
            b["queue"][name].append(n)
        events.extend(counter.update(pts))

    directions = [line.name for line in config.lines]
    observed = set(directions)
    intervals = []
    for idx in range(n_intervals):
        t0 = start + idx * step
        t1 = min(t0 + step, window_end)
        counts = {d: 0 for d in directions}
        for e in events:
            if interval_index(e.time_s) == idx:
                counts[e.direction] += 1
        b = buckets.get(idx, {"visible": [], "queue": {}})
        visible = b["visible"]
        queue = {name: round(sum(v) / len(v), 2) if v else 0.0
                 for name, v in b["queue"].items()} if config.queue_zones else None
        intervals.append({
            "intersection_id": config.intersection_id,
            "timestamp": _timestamp(config.recording_start, t0),
            "video_offset_s": round(t0, 2),
            "interval_seconds": round(t1 - t0, 2),
            "vehicle_counts": counts,
            "total_vehicles": sum(counts.values()),
            "unobserved_directions": [d for d in ALLOWED_DIRECTIONS if d not in observed],
            "visible_vehicles": {
                "avg": round(sum(visible) / len(visible), 2) if visible else 0.0,
                "max": max(visible, default=0),
            },
            "queue_length": queue,
            "source": source,
        })
    return intervals, events


# ---------------------------------------------------------------- I/O

def read_tracks_csv(path: str) -> list[TrackPoint]:
    if not Path(path).is_file():
        raise ValueError(f"Тректер файлы табылмады: {path}. Алдымен tracker.py іске қосыңыз.")
    required = {"frame", "time_s", "track_id", "class_name", "cx", "cy"}
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path}: бағандар жетіспейді: {sorted(missing)}")
        try:
            return [TrackPoint(int(r["frame"]), float(r["time_s"]), int(r["track_id"]),
                               r["class_name"], float(r["cx"]), float(r["cy"])) for r in reader]
        except ValueError as err:
            raise ValueError(f"{path}: қате жол: {err}") from err


def write_events_csv(path: str, events: list[CountEvent]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["direction", "track_id", "class_name", "frame", "time_s"])
        for e in events:
            w.writerow([e.direction, e.track_id, e.class_name, e.frame, e.time_s])


def write_intervals_csv(path: str, intervals: list[dict]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    directions = list(intervals[0]["vehicle_counts"]) if intervals else []
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["intersection_id", "timestamp", "video_offset_s", "interval_seconds",
                    *directions, "total_vehicles", "visible_avg", "visible_max"])
        for it in intervals:
            w.writerow([it["intersection_id"], it["timestamp"], it["video_offset_s"],
                        it["interval_seconds"], *it["vehicle_counts"].values(),
                        it["total_vehicles"], it["visible_vehicles"]["avg"],
                        it["visible_vehicles"]["max"]])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Санау сызығы бойынша көлік санау (A3).")
    parser.add_argument("--tracks", default="outputs/tracks.csv")
    parser.add_argument("--config", default="services/vision/config.example.json")
    parser.add_argument("--interval", type=float, default=None,
                        help="Интервал ұзақтығы, с (30 немесе 60); конфигурациядан басым")
    parser.add_argument("--output", default="outputs/counts.json")
    parser.add_argument("--csv", default="outputs/counts.csv")
    parser.add_argument("--events", default="outputs/count_events.csv")
    parser.add_argument("--source", default=None, help="Видео атауы (JSON-дағы source)")
    args = parser.parse_args(argv)

    try:
        raw = json.loads(Path(args.config).read_text())
        if args.interval is not None:
            raw.setdefault("counting", {})["interval_seconds"] = args.interval
        config = load_config(raw)
        points = read_tracks_csv(args.tracks)
    except (OSError, json.JSONDecodeError, ValueError) as err:
        print(f"Қате: {err}")
        return 1

    intervals, events = count_tracks(points, config, args.source or raw.get("source"))

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(intervals, indent=2, ensure_ascii=False))
    write_intervals_csv(args.csv, intervals)
    write_events_csv(args.events, events)
    print(json.dumps(intervals, indent=2, ensure_ascii=False))
    print(f"\nСанау оқиғалары: {len(events)} → {args.events}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
