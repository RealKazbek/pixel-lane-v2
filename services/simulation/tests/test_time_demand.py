"""Tests for time-aware traffic demand, Almaty virtual clock, and congestion index."""

from datetime import datetime
from services.simulation.time_demand import (
    ALMATY_TZ,
    build_virtual_clock,
    compute_simulation_congestion_index,
    get_demand_multiplier,
    parse_almaty_datetime,
    parse_historical_demand_csv,
    parse_historical_demand_json,
)


def test_almaty_virtual_clock_and_profiles():
    dt = parse_almaty_datetime("2026-12-18T08:30:00")
    assert dt.tzinfo == ALMATY_TZ
    assert get_demand_multiplier(dt, "auto") == 1.35  # Weekday 08:00 morning rush
    assert get_demand_multiplier(dt, "night") == 0.15
    clock_str = build_virtual_clock(dt, 125.0)
    assert "2026-12-18 08:32:05" in clock_str


def test_simulation_congestion_index():
    assert compute_simulation_congestion_index(13.89, 0, 0) == 0.0
    free_flow = compute_simulation_congestion_index(13.89, 0, 100)
    congested = compute_simulation_congestion_index(2.0, 60, 100)
    assert 0.0 <= free_flow < 1.0
    assert congested > 6.0 and congested <= 10.0


def test_historical_demand_import():
    csv_data = "timestamp,multiplier,origin\n2026-12-18T08:00:00+05:00,1.4,observed\n"
    slots_csv = parse_historical_demand_csv(csv_data)
    assert len(slots_csv) == 1
    assert slots_csv[0].data_origin == "observed"

    json_data = '[{"timestamp": "2026-12-18T18:00:00+05:00", "multiplier": 1.5, "origin": "calibrated"}]'
    slots_json = parse_historical_demand_json(json_data)
    assert len(slots_json) == 1
    assert slots_json[0].multiplier == 1.5
