"""Трекер тесттері. YOLO/ByteTrack қажет емес: ID өңдеу мен тарих логикасы тексеріледі."""

import numpy as np
import pytest

from tracker import TrackedObject, TrackHistory, draw_tracks, parse_tracks, process_video


def obj(tid, x, y=50, cls="car"):
    return TrackedObject(tid, cls, 0.9, x - 10, y - 10, x + 10, y + 10)


def test_parse_skips_unconfirmed_and_non_vehicles():
    boxes = [[0, 0, 10, 10]] * 4
    ids = [1, None, 3, 4]
    classes = [2, 2, 0, 5]  # car, car(ID жоқ), person, bus
    result = parse_tracks(boxes, ids, classes, [0.9] * 4)
    assert [(o.track_id, o.class_name) for o in result] == [(1, "car"), (4, "bus")]


def test_parse_without_any_ids_returns_empty():
    assert parse_tracks([[0, 0, 1, 1]], None, [2], [0.9]) == []


def test_same_id_builds_one_trail():
    h = TrackHistory()
    for x in (10, 20, 30):
        h.update([obj(7, x)])
    assert h.trail(7) == [(10, 50), (20, 50), (30, 50)]
    s = h.summary()
    assert s["unique_tracks"] == 1
    assert s["avg_track_frames"] == 3


def test_trail_length_is_limited():
    h = TrackHistory(trail_length=3)
    for x in range(10):
        h.update([obj(1, x)])
    assert len(h.trail(1)) == 3
    assert h.summary()["avg_track_frames"] == 10


def test_short_disappearance_keeps_track():
    """Машина бірнеше кадр жабылып, сол ID-мен қайта шықса, тарих жалғасады."""
    h = TrackHistory(max_age=5)
    h.update([obj(1, 10)])
    for _ in range(3):
        h.update([])  # жабылып қалды
    h.update([obj(1, 40)])
    assert h.trail(1) == [(10, 50), (40, 50)]
    assert h.summary()["unique_tracks"] == 1


def test_lost_track_expires_but_stays_in_stats():
    h = TrackHistory(max_age=2)
    h.update([obj(1, 10)])
    for _ in range(3):
        h.update([])
    assert h.trail(1) == []          # белсенді емес
    assert 1 in h.finished
    assert h.summary()["unique_tracks"] == 1


def test_expired_track_returning_is_not_duplicated():
    h = TrackHistory(max_age=1)
    h.update([obj(1, 10)])
    h.update([])
    h.update([])
    h.update([obj(1, 30)])
    s = h.summary()
    assert s["unique_tracks"] == 1
    assert s["avg_track_frames"] == 2


def test_summary_counts_short_tracks_and_classes():
    h = TrackHistory()
    for i in range(10):
        objs = [obj(1, i)]
        if i < 2:
            objs.append(obj(2, 100 + i, cls="bus"))  # тек 2 кадр — қысқа трек
        h.update(objs)
    s = h.summary()
    assert s["unique_tracks"] == 2
    assert s["short_tracks"] == 1
    assert s["short_track_ratio"] == 0.5
    assert s["tracks_per_class"] == {"car": 1, "bus": 1}


def test_empty_summary():
    assert TrackHistory().summary()["unique_tracks"] == 0


def test_draw_does_not_modify_input():
    h = TrackHistory()
    h.update([obj(1, 30)])
    h.update([obj(1, 60)])
    frame = np.zeros((100, 100, 3), np.uint8)
    out = draw_tracks(frame, [obj(1, 60)], h)
    assert frame.sum() == 0 and out.sum() > 0


def test_missing_video_gives_clear_error():
    with pytest.raises(ValueError, match="табылмады"):
        process_video("no_such_file.mp4", tracker=None, output_path=None, csv_path=None)
