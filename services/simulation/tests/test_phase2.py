"""Automated tests for Phase 2 geometry adapter, networks, scenarios, and multi-TLS runner."""

from pathlib import Path

from adapters.geometry_adapter import extract_network_geometries
from run_experiment import NETWORK_FILES, run_single_experiment
from scenarios_v2 import SCENARIOS_V2


def test_extract_geometries_all_networks():
    single = extract_network_geometries(NETWORK_FILES["single"])
    assert len(single) == 1

    corridor = extract_network_geometries(NETWORK_FILES["corridor"])
    assert len(corridor) == 3

    grid = extract_network_geometries(NETWORK_FILES["grid3x3"])
    assert len(grid) == 9


def test_all_12_scenarios_defined():
    assert set(SCENARIOS_V2.keys()) == {f"S{i:02d}" for i in range(1, 13)}


def test_corridor_and_grid_smoke_runs(tmp_path: Path):
    res_corr = run_single_experiment("corridor", "S11", "pl_atc_v3", seed=1, duration=120, out_dir=tmp_path)
    assert res_corr["tls_count"] == 3
    assert res_corr["teleports"] == 0

    res_grid = run_single_experiment("grid3x3", "S12", "pl_atc_v3", seed=1, duration=120, out_dir=tmp_path)
    assert res_grid["tls_count"] == 9
    assert res_grid["teleports"] == 0
