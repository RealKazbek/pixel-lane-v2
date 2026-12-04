"""Unit tests for the OD demand-driven vehicle generation model."""

from pathlib import Path

from demand_model import from_cv_counts, generate_od_routes

NET_DIR = Path(__file__).resolve().parents[1] / "networks"


def test_od_routes_deterministic_and_profiles(tmp_path: Path):
    net = NET_DIR / "almaty_single.net.xml"
    r1 = tmp_path / "r1.rou.xml"
    r2 = tmp_path / "r2.rou.xml"
    n1 = generate_od_routes(net, r1, duration_s=300, target_vehicles=80, seed=42, profile_name="morning_peak")
    n2 = generate_od_routes(net, r2, duration_s=300, target_vehicles=80, seed=42, profile_name="morning_peak")
    assert n1 == n2 == 80
    assert r1.read_text(encoding="utf-8") == r2.read_text(encoding="utf-8")


def test_cv_counts_hook():
    assert from_cv_counts({"north": 12, "south": 8}) == 200
    assert from_cv_counts({}) == 3000
