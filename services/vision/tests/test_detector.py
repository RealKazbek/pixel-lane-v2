"""Детектор тесттері. YOLO моделі қажет емес: тек таза функциялар тексеріледі."""

import numpy as np
import pytest

from check_video import video_info
from detector import Detection, VEHICLE_CLASSES, draw_detections, filter_vehicles, process_video


def test_keeps_only_vehicle_classes():
    boxes = [[0, 0, 10, 10]] * 5
    class_ids = [0, 2, 3, 5, 7]  # person, car, motorcycle, bus, truck
    confs = [0.9] * 5
    result = filter_vehicles(boxes, class_ids, confs)
    assert [d.class_name for d in result] == ["car", "motorcycle", "bus", "truck"]


def test_drops_low_confidence():
    result = filter_vehicles([[0, 0, 10, 10], [5, 5, 20, 20]], [2, 2], [0.2, 0.8],
                             min_confidence=0.5)
    assert len(result) == 1
    assert result[0].confidence == 0.8


def test_ignores_traffic_light_and_bicycle():
    # COCO: 1 = bicycle, 9 = traffic light
    assert filter_vehicles([[0, 0, 1, 1]] * 2, [1, 9], [0.99, 0.99]) == []


def test_detection_center():
    assert Detection(0, 0, 10, 20, "car", 0.9).center == (5, 10)


def test_vehicle_classes_documented():
    assert set(VEHICLE_CLASSES.values()) == {"car", "motorcycle", "bus", "truck"}


def test_draw_does_not_modify_input():
    frame = np.zeros((100, 100, 3), np.uint8)
    out = draw_detections(frame, [Detection(10, 30, 60, 80, "car", 0.9)])
    assert frame.sum() == 0
    assert out.sum() > 0


def test_missing_video_gives_clear_error():
    with pytest.raises(ValueError, match="табылмады"):
        process_video("no_such_file.mp4", None, detector=None)
    with pytest.raises(ValueError, match="табылмады"):
        video_info("no_such_file.mp4")


def test_broken_video_gives_clear_error(tmp_path):
    broken = tmp_path / "broken.mp4"
    broken.write_bytes(b"not a video")
    with pytest.raises(ValueError):
        video_info(str(broken))
