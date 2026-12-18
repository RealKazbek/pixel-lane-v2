"""Time-aware traffic demand profiles, Almaty virtual clock, and simulation congestion index."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo

ALMATY_TZ = ZoneInfo("Asia/Almaty")

# Hourly multipliers (0..23) for weekday vs weekend
WEEKDAY_HOURLY_PROFILE: List[float] = [
    0.15, 0.10, 0.08, 0.08, 0.12, 0.25,  # 00-05: night
    0.55, 0.95, 1.35, 1.20, 0.90, 0.85,  # 06-11: morning rush (08:00 peak)
    0.90, 0.95, 0.90, 0.95, 1.10, 1.35,  # 12-17: afternoon -> evening rush
    1.45, 1.25, 0.90, 0.65, 0.45, 0.25,  # 18-23: evening peak (18:00) -> night
]

WEEKEND_HOURLY_PROFILE: List[float] = [
    0.18, 0.12, 0.10, 0.08, 0.08, 0.12,
    0.22, 0.35, 0.55, 0.75, 0.90, 1.00,
    1.05, 1.10, 1.05, 1.00, 0.95, 0.90,
    0.85, 0.75, 0.60, 0.45, 0.35, 0.25,
]


@dataclass
class DemandSlot:
    timestamp_iso: str
    multiplier: float
    data_origin: str = "synthetic"  # synthetic | estimated | calibrated | observed


def parse_almaty_datetime(dt_str: Optional[str]) -> datetime:
    """Parse ISO datetime string or return current Asia/Almaty time."""
    if not dt_str:
        return datetime.now(ALMATY_TZ)
    dt = datetime.fromisoformat(dt_str)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ALMATY_TZ)
    return dt.astimezone(ALMATY_TZ)


def get_demand_multiplier(dt: datetime, profile_mode: str = "auto") -> float:
    """Return hourly/day-of-week demand multiplier for a given Almaty datetime."""
    if profile_mode == "morning_rush":
        return 1.35
    if profile_mode == "evening_rush":
        return 1.45
    if profile_mode == "night":
        return 0.15
    if profile_mode == "weekend":
        return WEEKEND_HOURLY_PROFILE[dt.hour]

    is_weekend = dt.weekday() >= 5
    profile = WEEKEND_HOURLY_PROFILE if is_weekend else WEEKDAY_HOURLY_PROFILE
    return profile[dt.hour]


def compute_simulation_congestion_index(
    avg_speed_mps: float,
    halting_vehicles: int,
    active_vehicles: int,
    free_flow_speed_mps: float = 13.89,  # 50 km/h
) -> float:
    """Compute documented Simulation Congestion Index (0.0 to 10.0).

    Note: This is an internal simulation metric, NOT an official 2GIS score.
    """
    if active_vehicles <= 0:
        return 0.0
    speed_ratio = min(max(avg_speed_mps / max(free_flow_speed_mps, 1.0), 0.0), 1.0)
    speed_penalty = (1.0 - speed_ratio) * 6.5
    halting_ratio = min(halting_vehicles / max(active_vehicles, 1), 1.0)
    queue_penalty = halting_ratio * 3.5
    return round(min(max(speed_penalty + queue_penalty, 0.0), 10.0), 1)


def parse_historical_demand_csv(raw_csv: str) -> List[DemandSlot]:
    """Import timestamped historical traffic demand from CSV (timestamp,multiplier,origin)."""
    reader = csv.DictReader(io.StringIO(raw_csv))
    slots: List[DemandSlot] = []
    for row in reader:
        ts = row.get("timestamp") or row.get("datetime")
        mult = row.get("multiplier") or row.get("demand")
        if ts and mult:
            slots.append(
                DemandSlot(
                    timestamp_iso=ts.strip(),
                    multiplier=float(mult),
                    data_origin=(row.get("origin") or "observed").strip(),
                )
            )
    return slots


def parse_historical_demand_json(raw_json: str) -> List[DemandSlot]:
    """Import timestamped historical traffic demand from JSON list."""
    data = json.loads(raw_json)
    slots: List[DemandSlot] = []
    for item in data:
        slots.append(
            DemandSlot(
                timestamp_iso=str(item["timestamp"]),
                multiplier=float(item["multiplier"]),
                data_origin=str(item.get("origin", "observed")),
            )
        )
    return slots


def build_virtual_clock(start_dt: datetime, elapsed_s: float) -> str:
    """Return formatted virtual Asia/Almaty date/time string."""
    current = start_dt + timedelta(seconds=elapsed_s)
    return current.strftime("%Y-%m-%d %H:%M:%S %Z")
