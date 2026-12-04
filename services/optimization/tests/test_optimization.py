"""Unit tests for Phase 3 optimization framework."""

import optuna

from services.optimization.constraints import is_config_feasible
from services.optimization.objective import compute_network_objective
from services.optimization.search_space import normalize_weights, sample_pl_atc_params
from services.optimization.splits import DATASET_SPLITS, splits_hash


def test_weight_normalization_avoids_zero_degeneracy():
    norm = normalize_weights({"a": 0.0, "b": 0.0, "c": 0.0, "d": 0.0})
    assert abs(sum(norm.values()) - 1.0) < 1e-6
    assert all(v == 0.25 for v in norm.values())


def test_search_space_and_feasibility():
    study = optuna.create_study(sampler=optuna.samplers.RandomSampler(seed=1))
    trial = study.ask()
    params = sample_pl_atc_params(trial)
    assert is_config_feasible(params)


def test_objective_penalizes_unfinished_trips_and_zero_baseline():
    base = {"mean_waiting_time_s": 0.0, "avg_network_queue_veh": 0.0, "avg_travel_time_s": 0.0, "avg_depart_delay_s": 0.0, "completed_trips": 100}
    good = {"mean_waiting_time_s": 10.0, "avg_network_queue_veh": 2.0, "avg_travel_time_s": 30.0, "avg_depart_delay_s": 0.0, "completed_trips": 100, "unfinished_trips": 0, "teleports": 0}
    bad = {**good, "unfinished_trips": 50}
    assert compute_network_objective(bad, base) > compute_network_objective(good, base)


def test_dataset_splits_disjoint():
    cal = set(map(tuple, DATASET_SPLITS["calibration"]["scenarios"]))
    val = set(map(tuple, DATASET_SPLITS["validation"]["scenarios"]))
    ev = set(map(tuple, DATASET_SPLITS["final_evaluation"]["scenarios"]))
    assert cal.isdisjoint(val)
    assert cal.isdisjoint(ev)
    assert val.isdisjoint(ev)
    assert len(splits_hash()) == 64
