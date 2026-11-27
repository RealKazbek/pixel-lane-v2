"""Санау тесттері: модель де, видео де қажет емес — синтетикалық траекториялар."""

import json

import pytest

from counter import (CountingLine, LineCounter, QueueEstimator, QueueZone, TrackPoint,
                     count_tracks, load_config, point_in_polygon, read_tracks_csv,
                     segments_intersect)

FPS = 10.0
# Тік сызық x=100, y 0..200; оңға қарай қозғалыс саналады.
EAST_LINE = CountingLine("west", (100, 0), (100, 200), direction=(1, 0))


def track(tid, xs, y=100, start_frame=0, cls="car"):
    """xs бойынша бір кадрға бір нүкте."""
    return [TrackPoint(start_frame + i, (start_frame + i) / FPS, tid, cls, float(x), float(y))
            for i, x in enumerate(xs)]


def run(points, lines=(EAST_LINE,), min_frames=1):
    counter = LineCounter(list(lines), min_track_frames=min_frames)
    events = []
    for frame in sorted({p.frame for p in points}):
        events += counter.update([p for p in points if p.frame == frame])
    return events


def config_dict(**counting):
    base = {
        "interval_seconds": 30,
        "lines": {"west": {"p1": [100, 0], "p2": [100, 200], "direction": [1, 0]}},
    }
    base.update(counting)
    return {"intersection_id": "test_001", "counting": base}


# --- геометрия

def test_segments_intersect_basic():
    assert segments_intersect((0, 0), (10, 10), (0, 10), (10, 0))
    assert not segments_intersect((0, 0), (1, 1), (5, 5), (6, 0))


def test_point_in_polygon():
    square = [(0, 0), (10, 0), (10, 10), (0, 10)]
    assert point_in_polygon((5, 5), square)
    assert not point_in_polygon((15, 5), square)


# --- ТЗ талап еткен тест

def test_same_track_crossing_twice_on_adjacent_frames_counted_once():
    """Бір track_id сызықты көрші кадрларда екі рет кесті — бір рет саналады."""
    # 99 → 101 (кесті) → 99 (кері) → 101 (қайта кесті): шекарадағы «дірілдеу»
    events = run(track(1, [95, 99, 101, 99, 101, 110]))
    assert len(events) == 1
    assert events[0].track_id == 1


# --- санау логикасы

def test_crossing_in_right_direction_is_counted():
    events = run(track(1, [80, 90, 110, 120]))
    assert [(e.direction, e.track_id) for e in events] == [("west", 1)]


def test_wrong_direction_is_not_counted():
    assert run(track(1, [120, 110, 90, 80])) == []


def test_any_direction_when_not_set():
    line = CountingLine("east", (100, 0), (100, 200), direction=None)
    assert len(run(track(1, [120, 90]), lines=[line])) == 1


def test_crossing_outside_line_segment_is_ignored():
    # y=500 — сызық тек 0..200 аралығында
    assert run(track(1, [80, 120], y=500)) == []


def test_parked_vehicle_near_line_is_not_counted():
    assert run(track(1, [98, 99, 98, 99, 98])) == []


def test_different_tracks_are_counted_separately():
    points = track(1, [80, 120]) + track(2, [80, 120], start_frame=5)
    assert len(run(points)) == 2


def test_new_track_must_be_seen_enough_frames():
    # Трек алғаш рет кесу кадрында пайда болды → расталмаған, саналмайды
    assert run(track(1, [90, 110]), min_frames=3) == []
    assert len(run(track(1, [70, 80, 90, 110]), min_frames=3)) == 1


def test_one_track_can_cross_two_different_lines():
    line_a = CountingLine("west", (100, 0), (100, 200), (1, 0))
    line_b = CountingLine("east", (200, 0), (200, 200), (1, 0))
    events = run(track(1, [90, 150, 250]), lines=[line_a, line_b])
    assert sorted(e.direction for e in events) == ["east", "west"]


# --- кезек

def test_queue_counts_only_slow_vehicles_inside_zone():
    zone = QueueZone("west", [(0, 0), (50, 0), (50, 200), (0, 200)], max_speed_px_s=5)
    q = QueueEstimator([zone])
    stopped = [TrackPoint(f, f / FPS, 1, "car", 20.0, 100.0) for f in range(3)]
    moving = [TrackPoint(f, f / FPS, 2, "car", 10.0 + f * 10, 100.0) for f in range(3)]
    outside = [TrackPoint(f, f / FPS, 3, "car", 300.0, 100.0) for f in range(3)]
    last = None
    for f in range(3):
        last = q.update([stopped[f], moving[f], outside[f]])
    assert last == {"west": 1}


# --- интервалдар және JSON келісімшарты

def test_intervals_split_and_total_equals_sum():
    cfg = load_config(config_dict(interval_seconds=1, time_window_s={"start": 0, "end": 2}))
    # 1-трек 0-интервалда, 2-трек 1-интервалда кеседі
    points = track(1, [80, 90, 110]) + track(2, [80, 90, 110], start_frame=12)
    intervals, events = count_tracks(sorted(points, key=lambda p: p.frame), cfg, "demo.mp4")
    assert [it["vehicle_counts"]["west"] for it in intervals] == [1, 1]
    for it in intervals:
        assert it["total_vehicles"] == sum(it["vehicle_counts"].values())
        assert it["intersection_id"] == "test_001"
        assert it["source"] == "demo.mp4"
    assert len(events) == 2


def test_empty_interval_is_still_reported():
    cfg = load_config(config_dict(interval_seconds=1, time_window_s={"start": 0, "end": 3}))
    intervals, _ = count_tracks(track(1, [80, 90, 110]), cfg)
    assert len(intervals) == 3
    assert [it["total_vehicles"] for it in intervals] == [1, 0, 0]


def test_event_at_window_end_belongs_to_last_interval():
    cfg = load_config(config_dict(interval_seconds=1, time_window_s={"start": 0, "end": 1}))
    # 10-кадр = 1.0 с, терезенің дәл соңы
    intervals, _ = count_tracks(track(1, [60, 70, 80, 85, 88, 90, 92, 94, 96, 98, 110]), cfg)
    assert len(intervals) == 1
    assert intervals[0]["total_vehicles"] == 1


def test_points_outside_time_window_are_ignored():
    cfg = load_config(config_dict(time_window_s={"start": 5, "end": 10}))
    intervals, events = count_tracks(track(1, [80, 90, 110]), cfg)  # 0–0.2 с
    assert events == []
    assert intervals[0]["total_vehicles"] == 0


def test_visible_vehicles_separate_from_counts():
    cfg = load_config(config_dict())
    parked = [TrackPoint(f, f / FPS, 9, "car", 10.0, 100.0) for f in range(3)]
    intervals, _ = count_tracks(parked, cfg)
    it = intervals[0]
    assert it["total_vehicles"] == 0          # ешкім сызықты кеспеді
    assert it["visible_vehicles"] == {"avg": 1.0, "max": 1}
    assert it["queue_length"] is None         # кезек аймағы берілмеген


def test_timestamp_from_recording_start():
    raw = config_dict(interval_seconds=30)
    raw["recording_start"] = "2026-11-23T08:00:00Z"
    intervals, _ = count_tracks(track(1, [80, 90, 110]), load_config(raw))
    assert intervals[0]["timestamp"] == "2026-11-23T08:00:00Z"


def test_unknown_recording_start_gives_null_timestamp():
    intervals, _ = count_tracks(track(1, [80, 90, 110]), load_config(config_dict()))
    assert intervals[0]["timestamp"] is None
    assert intervals[0]["unobserved_directions"] == ["north", "south", "east"]


def test_result_is_valid_json():
    intervals, _ = count_tracks(track(1, [80, 90, 110]), load_config(config_dict()))
    assert json.loads(json.dumps(intervals)) == intervals


# --- қате кірістер

@pytest.mark.parametrize("bad, message", [
    ({}, "counting"),
    ({"counting": {"lines": {}}}, "санау сызығы"),
    ({"counting": {"interval_seconds": 0, "lines": {}}}, "interval_seconds"),
    ({"counting": {"lines": {"up": {"p1": [0, 0], "p2": [1, 1]}}}}, "Белгісіз бағыт"),
    ({"counting": {"lines": {"west": {"p1": [0], "p2": [1, 1]}}}}, "p1"),
])
def test_invalid_config_gives_clear_error(bad, message):
    with pytest.raises(ValueError, match=message):
        load_config(bad)


def test_missing_tracks_csv_gives_clear_error():
    with pytest.raises(ValueError, match="tracker.py"):
        read_tracks_csv("no_such_tracks.csv")


def test_tracks_csv_with_missing_columns(tmp_path):
    bad = tmp_path / "tracks.csv"
    bad.write_text("frame,track_id\n1,2\n")
    with pytest.raises(ValueError, match="бағандар жетіспейді"):
        read_tracks_csv(str(bad))


def test_review_overlay_draws_lines_and_zones():
    import numpy as np
    from review import draw_config

    raw = config_dict(queue_zones={"west": {"polygon": [[0, 0], [50, 0], [50, 50]]}})
    frame = np.zeros((300, 300, 3), np.uint8)
    draw_config(frame, load_config(raw))
    assert frame.sum() > 0


def test_slow_drift_from_camera_pan_is_not_counted():
    """Тұрған машина камера бұрылғанда сызықты баяу «кесіп өтеді» — саналмауы керек."""
    line = CountingLine("east", (100, 0), (100, 200), direction=(-1, 0))
    drifting = track(1, [110, 107, 104, 101, 98, 95])   # 30 px/s (FPS=10)
    driving = track(2, [160, 130, 100, 70], start_frame=10)  # 300 px/s
    counter = LineCounter([line], min_track_frames=1, min_speed_px_s=120)
    events = []
    for frame in sorted({p.frame for p in drifting + driving}):
        events += counter.update([p for p in drifting + driving if p.frame == frame])
    assert [e.track_id for e in events] == [2]


def test_speed_filter_disabled_by_default():
    assert len(run(track(1, [99, 101]))) == 1


def test_evaluate_counts_tp_fp_fn():
    from evaluate import match

    truth = [{"direction": "west", "time_s": "10.0"}, {"direction": "west", "time_s": "20.0"}]
    events = [{"direction": "west", "time_s": "10.3", "track_id": "1"},   # TP
              {"direction": "east", "time_s": "20.0", "track_id": "2"},   # басқа бағыт → FP
              {"direction": "west", "time_s": "30.0", "track_id": "3"}]   # FP
    r = match(truth, events, tolerance_s=0.5)
    assert r["total"] == {"manual": 2, "program": 3, "tp": 1, "fp": 2, "fn": 1,
                          "precision": 0.333, "recall": 0.5}
