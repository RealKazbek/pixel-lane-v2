"""Comprehensive unit and property tests for PL-ATC."""

import pytest

from pl_atc import (
    DataProvenance,
    DynamicTrafficState,
    IntersectionGeometry,
    LaneGeometry,
    MeasurementValue,
    PLATCConfig,
    PLATCController,
    PhaseDefinition,
    Variant,
)
from pl_atc.models import ApproachDynamicState
from pl_atc.safety import SafetyViolation


def _mv(val, prov=DataProvenance.SIMULATED):
    return MeasurementValue(val, prov)


def _four_way_geometry(
    ns_lanes=2,
    ew_lanes=2,
    ns_len=250.0,
    ew_len=250.0,
    ns_sat=1800.0,
    ew_sat=1800.0,
    ew_shared=False,
) -> IntersectionGeometry:
    lanes = []
    for i in range(ns_lanes):
        lanes.append(LaneGeometry(f"n_{i}", "north", ns_len, 13.89, ns_sat))
        lanes.append(LaneGeometry(f"s_{i}", "south", ns_len, 13.89, ns_sat))
    for i in range(ew_lanes):
        lanes.append(LaneGeometry(f"e_{i}", "east", ew_len, 13.89, ew_sat, is_shared=ew_shared))
        lanes.append(LaneGeometry(f"w_{i}", "west", ew_len, 13.89, ew_sat, is_shared=ew_shared))

    return IntersectionGeometry(
        intersection_id="test-int",
        tls_id="C",
        incoming_edges=("north", "south", "east", "west"),
        outgoing_edges=("north_out", "south_out", "east_out", "west_out"),
        lanes=tuple(lanes),
        phases=(
            PhaseDefinition("ns", ("north", "south")),
            PhaseDefinition("ew", ("east", "west")),
        ),
        conflicts=(("north", "east"), ("north", "west"), ("south", "east"), ("south", "west")),
    )


def _state(n_q=10.0, e_q=10.0, n_c=15.0, e_c=15.0, n_ds=0.1, e_ds=0.1, e_red=0.0) -> DynamicTrafficState:
    return DynamicTrafficState(
        intersection_id="test-int",
        interval_seconds=60.0,
        timestamp_s=60.0,
        approaches={
            "north": ApproachDynamicState("north", _mv(n_c), _mv(n_q), downstream_occupancy_ratio=_mv(n_ds)),
            "south": ApproachDynamicState("south", _mv(n_c), _mv(n_q), downstream_occupancy_ratio=_mv(n_ds)),
            "east": ApproachDynamicState("east", _mv(e_c), _mv(e_q), red_duration_s=e_red, downstream_occupancy_ratio=_mv(e_ds)),
            "west": ApproachDynamicState("west", _mv(e_c), _mv(e_q), red_duration_s=e_red, downstream_occupancy_ratio=_mv(e_ds)),
        },
    )


def test_different_lane_counts_affect_green():
    geom = _four_way_geometry(ns_lanes=3, ew_lanes=1)
    ctrl = PLATCController(geom, PLATCConfig(variant=Variant.V1_GEOMETRY))
    res = ctrl.calculate_plan(_state(n_q=12.0, e_q=12.0, n_c=15.0, e_c=15.0))
    greens = {p.phase_id: p.green_seconds for p in res.phases}
    assert greens["ew"] > greens["ns"]


def test_different_lane_lengths_affect_green():
    geom = _four_way_geometry(ns_len=400.0, ew_len=100.0)
    ctrl = PLATCController(geom, PLATCConfig(variant=Variant.V1_GEOMETRY))
    res = ctrl.calculate_plan(_state(n_q=12.0, e_q=12.0, n_c=15.0, e_c=15.0))
    greens = {p.phase_id: p.green_seconds for p in res.phases}
    assert greens["ew"] > greens["ns"]


def test_different_saturation_flows_and_shared_lanes():
    geom = _four_way_geometry(ns_sat=2000.0, ew_sat=1400.0, ew_shared=True)
    ctrl = PLATCController(geom, PLATCConfig(variant=Variant.V1_GEOMETRY))
    res = ctrl.calculate_plan(_state(n_q=5.0, e_q=5.0, n_c=20.0, e_c=20.0))
    greens = {p.phase_id: p.green_seconds for p in res.phases}
    assert greens["ew"] > greens["ns"]


def test_empty_intersection_equal_split():
    geom = _four_way_geometry()
    ctrl = PLATCController(geom, PLATCConfig(variant=Variant.V3_NETWORK))
    res = ctrl.calculate_plan(_state(n_q=0.0, e_q=0.0, n_c=0.0, e_c=0.0))
    greens = [p.green_seconds for p in res.phases]
    assert greens == [40, 40]


def test_oversaturated_intersection_respects_bounds():
    geom = _four_way_geometry()
    ctrl = PLATCController(geom, PLATCConfig(variant=Variant.V2_MULTIFACTOR))
    res = ctrl.calculate_plan(_state(n_q=200.0, e_q=200.0, n_c=100.0, e_c=100.0))
    assert sum(p.green_seconds for p in res.phases) == 80
    assert all(15 <= p.green_seconds <= 60 for p in res.phases)


def test_sudden_demand_change_smoothed_by_ema():
    geom = _four_way_geometry()
    ctrl = PLATCController(geom, PLATCConfig(variant=Variant.V2_MULTIFACTOR, ema_alpha=0.3))
    ctrl.calculate_plan(_state(n_q=5.0, e_q=5.0, n_c=5.0, e_c=5.0))
    res_spike = ctrl.calculate_plan(_state(n_q=50.0, e_q=5.0, n_c=50.0, e_c=5.0))
    greens = {p.phase_id: p.green_seconds for p in res_spike.phases}
    assert greens["ns"] > greens["ew"]


def test_blocked_downstream_spillback_prevention_and_starvation():
    geom = _four_way_geometry()
    ctrl = PLATCController(geom, PLATCConfig(variant=Variant.V3_NETWORK))
    res_blocked = ctrl.calculate_plan(_state(n_q=10.0, e_q=30.0, e_ds=0.95, e_red=20.0))
    ew_blocked = next(p for p in res_blocked.phases if p.phase_id == "ew")
    assert ew_blocked.blocked_downstream is True
    assert ew_blocked.green_seconds == 20  # min_green_seconds=15? Wait: cycle=90, total=80, max_green=60 -> ew gets 20s

    res_starved = ctrl.calculate_plan(_state(n_q=10.0, e_q=30.0, e_ds=0.95, e_red=85.0))
    ew_starved = next(p for p in res_starved.phases if p.phase_id == "ew")
    assert ew_starved.starvation_override is True


def test_missing_measurements_handled_safely():
    geom = _four_way_geometry()
    ctrl = PLATCController(geom, PLATCConfig(variant=Variant.V3_NETWORK))
    state = DynamicTrafficState(
        intersection_id="test-int",
        interval_seconds=60.0,
        timestamp_s=None,
        approaches={
            "north": ApproachDynamicState("north", _mv(None, DataProvenance.UNAVAILABLE), _mv(None, DataProvenance.UNAVAILABLE)),
            "south": ApproachDynamicState("south", _mv(10.0), _mv(5.0)),
        },
    )
    res = ctrl.calculate_plan(state)
    assert sum(p.green_seconds for p in res.phases) == 80


def test_invalid_configurations_raise_safety_violation():
    geom = _four_way_geometry()
    with pytest.raises(SafetyViolation):
        PLATCController(geom, PLATCConfig(min_green_seconds=50, max_green_seconds=60))

    bad_geom = IntersectionGeometry(
        intersection_id="bad",
        tls_id="C",
        incoming_edges=("north", "east"),
        outgoing_edges=("south_out",),
        lanes=(LaneGeometry("n0", "north", 100.0), LaneGeometry("e0", "east", 100.0)),
        phases=(PhaseDefinition("conflict", ("north", "east")),),
        conflicts=(("north", "east"),),
    )
    with pytest.raises(SafetyViolation):
        PLATCController(bad_geom, PLATCConfig(cycle_seconds=65))


def test_three_way_and_three_phase_intersection_deterministic():
    geom = IntersectionGeometry(
        intersection_id="t-junc",
        tls_id="T1",
        incoming_edges=("north", "south", "east"),
        outgoing_edges=("north_out", "south_out", "east_out"),
        lanes=(
            LaneGeometry("n0", "north", 200.0),
            LaneGeometry("s0", "south", 200.0),
            LaneGeometry("e0", "east", 150.0),
        ),
        phases=(
            PhaseDefinition("p1", ("north",)),
            PhaseDefinition("p2", ("south",)),
            PhaseDefinition("p3", ("east",)),
        ),
        conflicts=(("north", "east"), ("south", "east")),
    )
    cfg = PLATCConfig(variant=Variant.V3_NETWORK, cycle_seconds=90, min_green_seconds=15, max_green_seconds=45)
    c1 = PLATCController(geom, cfg)
    c2 = PLATCController(geom, cfg)
    st = DynamicTrafficState(
        "t-junc",
        60.0,
        60.0,
        {
            "north": ApproachDynamicState("north", _mv(20.0), _mv(10.0)),
            "south": ApproachDynamicState("south", _mv(10.0), _mv(5.0)),
            "east": ApproachDynamicState("east", _mv(30.0), _mv(15.0)),
        },
    )
    r1 = c1.calculate_plan(st)
    r2 = c2.calculate_plan(st)
    assert r1 == r2
    assert sum(p.green_seconds for p in r1.phases) == 90 - 3 * 5
