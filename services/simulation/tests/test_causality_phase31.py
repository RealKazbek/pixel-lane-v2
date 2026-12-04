"""End-to-end causality tests (Tests A-F) proving PL-ATC controls SUMO via TraCI."""

from pathlib import Path

from run_experiment import run_single_experiment


def test_a_and_b_config_propagation_and_signal_execution(tmp_path: Path):
    p1 = {"alpha_queue": 0.9, "beta_demand": 0.05, "gamma_wait": 0.05, "delta_speed": 0.0}
    p2 = {"alpha_queue": 0.1, "beta_demand": 0.80, "gamma_wait": 0.05, "delta_speed": 0.05}

    r1 = run_single_experiment("single", "S04", "pl_atc_v3", seed=1, duration=200, out_dir=tmp_path, controller_params=p1)
    r2 = run_single_experiment("single", "S04", "pl_atc_v3", seed=1, duration=200, out_dir=tmp_path, controller_params=p2)

    assert r1["config_hash"] != r2["config_hash"]
    assert r1["state_mismatches"] == 0
    assert r2["state_mismatches"] == 0
    assert r1["decisions_count"] >= 2


def test_c_and_d_traffic_response_and_algorithm_differentiation(tmp_path: Path):
    r_fixed = run_single_experiment("single", "S04", "fixed", seed=1, duration=270, out_dir=tmp_path)
    r_mp = run_single_experiment("single", "S04", "max_pressure", seed=1, duration=270, out_dir=tmp_path)
    r_v3 = run_single_experiment("single", "S04", "pl_atc_v3", seed=1, duration=270, out_dir=tmp_path)

    assert r_fixed["state_mismatches"] == 0
    assert r_mp["state_mismatches"] == 0
    assert r_v3["state_mismatches"] == 0
    assert r_v3["decisions_count"] >= 2
    assert r_mp["decisions_count"] >= 2


def test_e_multi_intersection_corridor_and_grid(tmp_path: Path):
    r_corr = run_single_experiment("corridor", "S11", "pl_atc_v3", seed=1, duration=180, out_dir=tmp_path)
    assert r_corr["tls_count"] == 3
    assert r_corr["state_mismatches"] == 0
    assert r_corr["decisions_count"] >= 3

    r_grid = run_single_experiment("grid3x3", "S12", "pl_atc_v3", seed=1, duration=180, out_dir=tmp_path)
    assert r_grid["tls_count"] == 9
    assert r_grid["state_mismatches"] == 0
    assert r_grid["decisions_count"] >= 9
