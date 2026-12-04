"""Unit tests for PL-ATC V4 predictive network coordination."""

from pl_atc.config import PLATCConfig, Variant
from pl_atc.models import (
    ApproachDynamicState,
    DataProvenance,
    DynamicTrafficState,
    IntersectionGeometry,
    LaneGeometry,
    MeasurementValue,
    PhaseDefinition,
)
from pl_atc.v4 import NeighborLink, PLATCV4Controller, estimate_travel_time_s, predict_arrivals_veh, predict_queue_veh


def _mv(v):
    return MeasurementValue(v, DataProvenance.SIMULATED)


def test_travel_time_and_queue_prediction():
    assert estimate_travel_time_s(200.0, 10.0) == 20.0
    assert estimate_travel_time_s(200.0, 0.0) == 120.0
    link = NeighborLink("J1", "J2", "north", 200.0, 10.0, 1200.0, 0.7)
    arr = predict_arrivals_veh(link, horizon_s=45.0)
    assert arr > 0.0
    assert predict_queue_veh(5.0, arr, 3.0) >= 0.0


def test_v4_coordination_bonus_and_blocked_safety():
    geom = IntersectionGeometry(
        "J2", "J2", ("north", "east"), ("south_out", "west_out"),
        (LaneGeometry("n0", "north", 200.0), LaneGeometry("e0", "east", 200.0)),
        (PhaseDefinition("ns", ("north",)), PhaseDefinition("ew", ("east",))),
        conflicts=(("north", "east"),),
    )
    ctrl = PLATCV4Controller(geom, PLATCConfig(variant=Variant.V3_NETWORK))
    st = DynamicTrafficState(
        "J2", 60.0, 60.0,
        {
            "north": ApproachDynamicState("north", _mv(10.0), _mv(5.0), downstream_occupancy_ratio=_mv(0.1)),
            "east": ApproachDynamicState("east", _mv(10.0), _mv(5.0), downstream_occupancy_ratio=_mv(0.1)),
        },
    )
    links = {"north": NeighborLink("J1", "J2", "north", 200.0, 10.0, 1500.0, 0.8)}
    res = ctrl.calculate_plan(st, neighbor_links=links)
    greens = {p.phase_id: p.green_seconds for p in res.phases}
    assert greens["ns"] > greens["ew"]
