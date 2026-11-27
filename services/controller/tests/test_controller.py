"""Controller тесттері: ТЗ-дағы минималды тесттер және қосымша қауіпсіздік жағдайлары."""

import copy
import json
import random
from pathlib import Path

import pytest

from adaptive import allocate_greens, calculate_signal_plan
from fixed import fixed_signal_plan
from phases import ConfigError, check_plan_safety, load_config

CONFIG = json.loads((Path(__file__).parent.parent / "config.example.json").read_text())


def traffic(north=0, south=0, east=0, west=0, interval=60, **extra):
    counts = {"north": north, "south": south, "east": east, "west": west}
    return {"intersection_id": "intersection_001", "interval_seconds": interval,
            "vehicle_counts": counts, "total_vehicles": sum(counts.values()), **extra}


def greens(plan):
    return {p["id"]: p["green_seconds"] for p in plan["phases"]}


def config(**timing):
    cfg = copy.deepcopy(CONFIG)
    cfg["timing"].update(timing)
    return cfg


# ===================== ТЗ: минимальные тесты Controller =====================

def test_green_always_within_min_and_max():
    """Ни одна фаза не получает зелёный меньше min_green или больше max_green."""
    rng = random.Random(42)
    cfg = load_config(CONFIG)
    for _ in range(500):
        data = traffic(*(rng.choice([0, 1, 5, 30, 200, 5000]) for _ in range(4)))
        for p in calculate_signal_plan(data, CONFIG)["phases"]:
            assert cfg.min_green_seconds <= p["green_seconds"] <= cfg.max_green_seconds


def test_no_simultaneous_green_for_conflicting_approaches():
    """Отсутствует одновременный зелёный для конфликтующих направлений."""
    cfg = load_config(CONFIG)
    plan = calculate_signal_plan(traffic(10, 10, 50, 50), CONFIG)
    for p in plan["phases"]:
        for a in p["approaches"]:
            for b in p["approaches"]:
                assert frozenset((a, b)) not in cfg.conflicts
    assert check_plan_safety(plan, cfg) == []


def test_config_with_conflicting_phase_is_rejected():
    bad = copy.deepcopy(CONFIG)
    bad["phases"][0]["approaches"] = ["north", "east"]  # қақтығысатын жұп
    with pytest.raises(ConfigError, match="қақтығысады"):
        load_config(bad)


def test_zero_flow_returns_safe_fixed_plan():
    """При нулевом потоке контроллер возвращает безопасный план."""
    plan = calculate_signal_plan(traffic(), CONFIG)
    assert plan["mode"] == "fixed_fallback"
    assert greens(plan) == greens(fixed_signal_plan(CONFIG))
    assert check_plan_safety(plan, load_config(CONFIG)) == []


def test_more_north_south_load_gives_north_south_more_green():
    """При увеличении нагрузки NS относительно EW приоритет NS растёт в рамках ограничений."""
    previous = None
    for ns in (5, 10, 20, 40, 80, 160):
        g = greens(calculate_signal_plan(traffic(ns, ns, 20, 20), CONFIG))
        if previous is not None:
            assert g["north_south"] >= previous["north_south"]
            assert g["east_west"] <= previous["east_west"]
        previous = g
    assert previous["north_south"] == load_config(CONFIG).max_green_seconds


def test_same_input_same_output():
    """Одинаковые входные данные дают одинаковый результат (детерминированность)."""
    data = traffic(24, 18, 35, 12)
    plans = [calculate_signal_plan(copy.deepcopy(data), CONFIG) for _ in range(5)]
    assert all(p == plans[0] for p in plans)


# ===================== Қосымша қауіпсіздік тесттері =====================

def test_yellow_and_all_red_are_never_changed():
    for data in (traffic(500, 0, 0, 0), traffic(0, 0, 0, 500), traffic(1, 1, 1, 1)):
        for p in calculate_signal_plan(data, CONFIG)["phases"]:
            assert (p["yellow_seconds"], p["all_red_seconds"]) == (3, 2)


def test_cycle_length_and_phase_order_are_kept():
    plan = calculate_signal_plan(traffic(3, 90, 7, 1), CONFIG)
    assert [p["id"] for p in plan["phases"]] == ["north_south", "east_west"]
    total = sum(p["green_seconds"] + p["yellow_seconds"] + p["all_red_seconds"]
                for p in plan["phases"])
    assert total == plan["cycle_seconds"] == 90


def test_empty_direction_still_gets_green_no_starvation():
    cfg = load_config(CONFIG)
    plan = calculate_signal_plan(traffic(0, 0, 100, 100), CONFIG)
    # EW max_green (60) алады, қалған 80 − 60 = 20 с бос NS-қа (min_green 15-тен кем емес)
    assert greens(plan) == {"north_south": 20, "east_west": 60}
    # Ең ұзақ күту шектен аспайды
    assert check_plan_safety(plan, cfg) == []


def test_tz_example_plan():
    plan = calculate_signal_plan(traffic(24, 18, 35, 12), CONFIG)
    assert plan["mode"] == "adaptive"
    # NS критикалық ағын 24/60 мин, EW 35/60 мин → EW көбірек жасыл алады
    assert greens(plan) == {"north_south": 33, "east_west": 47}


def test_critical_approach_defines_phase_load():
    # EW: east 30, west 0 → жүктеме 30 (қосынды емес, максимум)
    a = greens(calculate_signal_plan(traffic(30, 0, 30, 0), CONFIG))
    assert a["north_south"] == a["east_west"]


def test_queue_length_increases_demand():
    base = greens(calculate_signal_plan(traffic(20, 20, 20, 20), CONFIG))
    with_queue = greens(calculate_signal_plan(
        traffic(20, 20, 20, 20, queue_length={"east": 15}), CONFIG))
    assert with_queue["east_west"] > base["east_west"]


@pytest.mark.parametrize("data, reason", [
    (None, "JSON объект"),
    ({}, "vehicle_counts"),
    ({"vehicle_counts": {"north": 1}, "interval_seconds": 0}, "interval_seconds"),
    (traffic(-5, 1, 1, 1), "теріс емес"),
    ({**traffic(1, 1, 1, 1), "total_vehicles": 99}, "total_vehicles"),
    ({"interval_seconds": 60, "vehicle_counts": {"north": "many", "south": 1, "east": 1, "west": 1}},
     "теріс емес"),
    ({"interval_seconds": 60, "vehicle_counts": {"east": 7, "west": 8}}, "дерек жоқ"),
])
def test_bad_or_missing_data_falls_back_to_fixed(data, reason):
    plan = calculate_signal_plan(data, CONFIG)
    assert plan["mode"] == "fixed_fallback"
    assert reason in plan["fallback_reason"]
    assert check_plan_safety(plan, load_config(CONFIG)) == []


def test_three_phase_intersection():
    cfg = config(cycle_seconds=105, max_red_seconds=95)
    cfg["phases"] = [{"id": "north", "approaches": ["north"]},
                     {"id": "south", "approaches": ["south"]},
                     {"id": "east_west", "approaches": ["east", "west"]}]
    cfg["conflicts"] += [["north", "south"]]
    plan = calculate_signal_plan(traffic(50, 10, 20, 20), cfg)
    assert plan["mode"] == "adaptive"
    assert check_plan_safety(plan, load_config(cfg)) == []
    g = greens(plan)
    assert g["north"] > g["east_west"] > g["south"]


def test_allocation_sum_is_exact_for_many_loads():
    cfg = load_config(CONFIG)
    rng = random.Random(7)
    for _ in range(300):
        loads = {"north_south": rng.uniform(0.1, 3000), "east_west": rng.uniform(0.1, 3000)}
        g = allocate_greens(loads, cfg)
        assert sum(g.values()) == cfg.total_green_seconds


# ===================== Конфигурацияны тексеру =====================

@pytest.mark.parametrize("timing, message", [
    ({"cycle_seconds": 30}, "тым қысқа"),
    ({"cycle_seconds": 200, "max_red_seconds": 300}, "тым ұзақ"),
    ({"min_green_seconds": 70}, "min_green_seconds"),
    ({"max_red_seconds": 60}, "Ең ұзақ күту"),
    ({"yellow_seconds": 0}, "yellow_seconds"),
    ({"fixed_green_seconds": {"north_south": 50, "east_west": 20}}, "қосындысы"),
])
def test_unsafe_config_is_rejected(timing, message):
    with pytest.raises(ConfigError, match=message):
        load_config(config(**timing))


def test_safety_checker_catches_broken_plans():
    cfg = load_config(CONFIG)
    plan = fixed_signal_plan(CONFIG)
    broken = copy.deepcopy(plan)
    broken["phases"][0]["green_seconds"] = 5
    broken["phases"][1]["yellow_seconds"] = 1
    broken["phases"][1]["approaches"] = ["east", "north"]
    errors = " ".join(check_plan_safety(broken, cfg))
    assert "шектен тыс" in errors
    assert "сары" in errors
    assert "қақтығысатын" in errors
    assert "Цикл ұзақтығы" in errors


def test_fixed_plan_matches_contract():
    plan = fixed_signal_plan(CONFIG)
    assert plan["mode"] == "fixed"
    assert greens(plan) == {"north_south": 40, "east_west": 40}
    for p in plan["phases"]:
        assert set(p) >= {"id", "green_seconds", "yellow_seconds", "all_red_seconds"}
    json.dumps(plan)
