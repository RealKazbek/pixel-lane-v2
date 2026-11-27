"""Simulation тесттері. Көбі SUMO-сыз; `sumo` белгісі бар тест қысқа нақты прогон жасайды."""

import json
import xml.etree.ElementTree as ET

import pytest

from metrics import compare, parse_tripinfo, summarize_runs, trip_metrics
from runner import link_approaches, plan_steps, signal_state
from scenarios import EXITS, SCENARIOS, TURN_SHARES, write_routes

PLAN = {
    "mode": "fixed",
    "phases": [
        {"id": "north_south", "approaches": ["north", "south"],
         "green_seconds": 40, "yellow_seconds": 3, "all_red_seconds": 2},
        {"id": "east_west", "approaches": ["east", "west"],
         "green_seconds": 40, "yellow_seconds": 3, "all_red_seconds": 2},
    ],
}
# (кіреберіс, бағыт): north оңға, тура, солға; east тура
LINKS = [("north", "r"), ("north", "s"), ("north", "l"), ("east", "s")]


# --- сигнал күйлері

def test_signal_state_green_phase():
    assert signal_state(LINKS, {"north", "south"}, "green") == "GGgr"


def test_left_turn_is_permissive_green():
    assert signal_state(LINKS, {"north"}, "green")[2] == "g"


def test_yellow_and_all_red_states():
    assert signal_state(LINKS, {"north", "south"}, "yellow") == "yyyr"
    assert signal_state(LINKS, {"north", "south"}, "all_red") == "rrrr"


def test_conflicting_approaches_never_green_together():
    for _, approaches, color, _ in plan_steps(PLAN):
        state = signal_state(LINKS, approaches, color)
        north_green = any(c in "Gg" for c, (a, _) in zip(state, LINKS) if a == "north")
        east_green = any(c in "Gg" for c, (a, _) in zip(state, LINKS) if a == "east")
        assert not (north_green and east_green)


def test_plan_steps_cover_full_cycle_in_order():
    steps = plan_steps(PLAN)
    assert [(s[0], s[2]) for s in steps] == [
        ("north_south", "green"), ("north_south", "yellow"), ("north_south", "all_red"),
        ("east_west", "green"), ("east_west", "yellow"), ("east_west", "all_red")]
    assert sum(s[3] for s in steps) == 90


def test_link_approaches_from_lane_ids():
    controlled = [[("north_in_0", "west_out_0", "")], [("east_in_1", "south_out_1", "")]]
    assert link_approaches(controlled, ["r", "l"]) == [("north", "r"), ("east", "l")]


def test_unknown_lane_rejected():
    with pytest.raises(ValueError):
        link_approaches([[("ramp_in_0", "x", "")]], ["s"])


# --- сценарийлер

def test_turn_shares_sum_to_one():
    assert sum(TURN_SHARES.values()) == pytest.approx(1.0)


def test_every_turn_leaves_by_another_approach():
    for approach, exits in EXITS.items():
        assert all(not out.startswith(approach) for out in exits.values())
        assert len(set(exits.values())) == 3


def test_scenarios_increase_in_demand():
    totals = [sum(SCENARIOS[s]["flows"].values()) for s in ("S1_low", "S2_medium", "S3_high")]
    assert totals == sorted(totals) and len(set(totals)) == 3


def test_routes_file_matches_demand(tmp_path):
    path = write_routes("S2_medium", tmp_path / "r.rou.xml", 1800)
    flows = ET.parse(path).getroot().findall("flow")
    assert len(flows) == 12
    north = sum(float(f.get("probability")) for f in flows if f.get("id").startswith("north"))
    assert north * 3600 == pytest.approx(SCENARIOS["S2_medium"]["flows"]["north"], rel=1e-4)


def test_unknown_scenario_rejected(tmp_path):
    with pytest.raises(ValueError, match="Белгісіз сценарий"):
        write_routes("S9", tmp_path / "x.xml", 10)


# --- метрикалар

TRIPINFO = """<tripinfos>
  <tripinfo id="a" depart="0.00" arrival="50.00" duration="50.00" waitingTime="10.00" routeLength="500.00"/>
  <tripinfo id="b" depart="10.00" arrival="40.00" duration="30.00" waitingTime="0.00" routeLength="300.00"/>
  <tripinfo id="c" depart="90.00" arrival="200.00" duration="110.00" waitingTime="60.00" routeLength="550.00"/>
</tripinfos>"""


def test_trip_metrics_only_count_arrived_in_period(tmp_path):
    path = tmp_path / "tripinfo.xml"
    path.write_text(TRIPINFO)
    m = trip_metrics(parse_tripinfo(path), simulation_seconds=100)
    assert m == {"average_waiting_time_s": 5.0, "average_travel_time_s": 40.0,
                 "average_speed_mps": 10.0, "throughput_vehicles": 2}


def test_trip_metrics_empty():
    assert trip_metrics([], 100)["throughput_vehicles"] == 0


def _run(scenario, mode, seed, wait, thr):
    return {"scenario_id": scenario, "mode": mode, "seed": seed,
            "metrics": {"average_waiting_time_s": wait, "average_travel_time_s": 60.0,
                        "average_queue_length_vehicles": 3.0, "throughput_vehicles": thr,
                        "average_speed_mps": 9.0, "vehicles_in_network_at_end": 5, "teleports": 0}}


def test_summary_mean_std_and_run_count():
    runs = [_run("S1", "fixed", 1, 10.0, 100), _run("S1", "fixed", 2, 20.0, 110)]
    s = summarize_runs(runs)[0]
    assert (s["runs"], s["seeds"]) == (2, [1, 2])
    assert s["average_waiting_time_s"] == 15.0
    assert s["average_waiting_time_s_std"] == pytest.approx(7.07, abs=0.01)


def test_compare_percent_change():
    runs = [_run("S1", "fixed", 1, 20.0, 100), _run("S1", "adaptive", 1, 15.0, 110)]
    c = compare(summarize_runs(runs))[0]
    assert c["average_waiting_time_s_change_pct"] == -25.0
    assert c["throughput_vehicles_change_pct"] == 10.0


# --- интеграция: нақты SUMO

@pytest.mark.sumo
@pytest.mark.parametrize("mode", ["fixed", "adaptive"])
def test_short_sumo_run(tmp_path, mode):
    pytest.importorskip("traci")
    pytest.importorskip("sumo")
    from runner import run_simulation

    result = run_simulation("S1_low", mode, seed=7, simulation_seconds=300, out_dir=tmp_path)
    assert result["status"] == "completed"
    m = result["metrics"]
    assert m["throughput_vehicles"] > 0
    assert m["teleports"] == 0
    assert result["cycles"] >= 3
    cycles = json.loads((tmp_path / "S1_low_{}_seed7".format(mode) / "cycles.json").read_text())
    if mode == "adaptive":
        assert any(c["mode"] == "adaptive" for c in cycles)
    else:
        assert all(c["greens"] == {"north_south": 40, "east_west": 40} for c in cycles)


@pytest.mark.sumo
def test_same_seed_is_reproducible(tmp_path):
    pytest.importorskip("traci")
    from runner import run_simulation

    a = run_simulation("S1_low", "fixed", seed=3, simulation_seconds=200, out_dir=tmp_path / "a")
    b = run_simulation("S1_low", "fixed", seed=3, simulation_seconds=200, out_dir=tmp_path / "b")
    assert a["metrics"] == b["metrics"]


# --- бапталған тұрақты baseline

def _controller_config():
    from runner import CONTROLLER_CONFIG
    return json.loads(CONTROLLER_CONFIG.read_text())


def test_tuned_fixed_follows_average_demand_and_is_safe():
    from fixed import fixed_signal_plan
    from phases import check_plan_safety, load_config
    from runner import tuned_fixed_config

    for scenario in SCENARIOS:
        tuned = tuned_fixed_config(_controller_config(), scenario)
        plan = fixed_signal_plan(tuned)
        greens = {p["id"]: p["green_seconds"] for p in plan["phases"]}
        assert greens["north_south"] > greens["east_west"]   # NS сұранысы жоғары
        assert check_plan_safety(plan, load_config(tuned)) == []


def test_tuned_fixed_does_not_change_original_config():
    from runner import tuned_fixed_config

    original = _controller_config()
    tuned_fixed_config(original, "S3_high")
    assert "fixed_green_seconds" not in original["timing"]


def test_compare_against_named_baseline():
    runs = [_run("S1", "fixed_tuned", 1, 20.0, 100), _run("S1", "adaptive", 1, 22.0, 100)]
    c = compare(summarize_runs(runs), "fixed_tuned")[0]
    assert (c["baseline"], c["candidate"]) == ("fixed_tuned", "adaptive")
    assert c["average_waiting_time_s_change_pct"] == 10.0
