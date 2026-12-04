"""Scenario definitions S01-S12 and deterministic SUMO route generation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class ScenarioSpec:
    scenario_id: str
    network: str  # "single", "corridor", "grid3x3"
    duration_s: int
    description: str
    # List of (begin_s, end_s, flow_id_prefix, from_edge, to_edge, veh_per_hour)
    flows: Tuple[Tuple[int, int, str, str, str, float], ...]


SCENARIOS_V2: Dict[str, ScenarioSpec] = {
    "S01": ScenarioSpec(
        "S01", "single", 900, "Low steady demand",
        (
            (0, 900, "n_s", "north_in", "south_out", 220.0),
            (0, 900, "s_n", "south_in", "north_out", 200.0),
            (0, 900, "e_w", "east_in", "west_out", 120.0),
            (0, 900, "w_e", "west_in", "east_out", 100.0),
        ),
    ),
    "S02": ScenarioSpec(
        "S02", "single", 900, "Medium steady demand",
        (
            (0, 900, "n_s", "north_in", "south_out", 480.0),
            (0, 900, "s_n", "south_in", "north_out", 420.0),
            (0, 900, "e_w", "east_in", "west_out", 260.0),
            (0, 900, "w_e", "west_in", "east_out", 220.0),
        ),
    ),
    "S03": ScenarioSpec(
        "S03", "single", 900, "High steady demand",
        (
            (0, 900, "n_s", "north_in", "south_out", 780.0),
            (0, 900, "s_n", "south_in", "north_out", 700.0),
            (0, 900, "e_w", "east_in", "west_out", 380.0),
            (0, 900, "w_e", "west_in", "east_out", 340.0),
        ),
    ),
    "S04": ScenarioSpec(
        "S04", "single", 900, "Morning rush hour (N->S peak)",
        (
            (0, 300, "n_s_1", "north_in", "south_out", 300.0),
            (300, 600, "n_s_2", "north_in", "south_out", 950.0),
            (600, 900, "n_s_3", "north_in", "south_out", 400.0),
            (0, 900, "e_w", "east_in", "west_out", 250.0),
        ),
    ),
    "S05": ScenarioSpec(
        "S05", "single", 900, "Evening rush hour (E->W peak)",
        (
            (0, 300, "e_w_1", "east_in", "west_out", 250.0),
            (300, 600, "e_w_2", "east_in", "west_out", 900.0),
            (600, 900, "e_w_3", "east_in", "west_out", 300.0),
            (0, 900, "n_s", "north_in", "south_out", 350.0),
        ),
    ),
    "S06": ScenarioSpec(
        "S06", "single", 900, "Asymmetric lane counts",
        (
            (0, 900, "n_s", "north_in", "south_out", 600.0),
            (0, 900, "e_w", "east_in", "west_out", 600.0),
        ),
    ),
    "S07": ScenarioSpec(
        "S07", "single", 900, "Asymmetric road lengths",
        (
            (0, 900, "n_s", "north_in", "south_out", 550.0),
            (0, 900, "e_w", "east_in", "west_out", 450.0),
        ),
    ),
    "S08": ScenarioSpec(
        "S08", "single", 900, "Temporary lane closure",
        (
            (0, 900, "n_s", "north_in", "south_out", 650.0),
            (0, 900, "e_w", "east_in", "west_out", 400.0),
        ),
    ),
    "S09": ScenarioSpec(
        "S09", "single", 900, "Downstream congestion and spillback",
        (
            (0, 900, "n_s", "north_in", "south_out", 750.0),
            (0, 900, "e_w", "east_in", "west_out", 450.0),
        ),
    ),
    "S10": ScenarioSpec(
        "S10", "single", 900, "Sudden demand surge",
        (
            (0, 300, "n_s_1", "north_in", "south_out", 200.0),
            (300, 500, "n_s_2", "north_in", "south_out", 1000.0),
            (500, 900, "n_s_3", "north_in", "south_out", 250.0),
            (0, 900, "e_w", "east_in", "west_out", 300.0),
        ),
    ),
    "S11": ScenarioSpec(
        "S11", "corridor", 900, "Three-intersection corridor",
        (
            (0, 900, "wb_eb", "W_ext_to_J1", "J3_to_E_ext", 600.0),
            (0, 900, "eb_wb", "E_ext_to_J3", "J1_to_W_ext", 450.0),
            (0, 900, "j1_ns", "J1_N_to_J1", "J1_to_J1_S", 250.0),
            (0, 900, "j2_ns", "J2_N_to_J2", "J2_to_J2_S", 200.0),
            (0, 900, "j3_ns", "J3_N_to_J3", "J3_to_J3_S", 250.0),
        ),
    ),
    "S12": ScenarioSpec(
        "S12", "grid3x3", 900, "Nine-intersection 3x3 urban grid",
        (
            (0, 900, "r0", "W0_to_J00", "J02_to_E0", 400.0),
            (0, 900, "r1", "W1_to_J10", "J12_to_E1", 500.0),
            (0, 900, "r2", "W2_to_J20", "J22_to_E2", 350.0),
            (0, 900, "c0", "S0_to_J00", "J20_to_N0", 350.0),
            (0, 900, "c1", "S1_to_J01", "J21_to_N1", 450.0),
            (0, 900, "c2", "S2_to_J02", "J22_to_N2", 300.0),
        ),
    ),
}


def write_scenario_routes(spec: ScenarioSpec, out_path: Path) -> Path:
    lines: List[str] = [
        "<routes>",
        '  <vType id="car" accel="2.6" decel="4.5" length="5.0" minGap="1.5" maxSpeed="13.89"/>',
    ]
    for idx, (begin, end, fid, frm, to, vph) in enumerate(spec.flows):
        prob = max(0.0, min(1.0, vph / 3600.0))
        lines.append(
            f'  <flow id="{fid}_{idx}" type="car" begin="{begin}" end="{end}" '
            f'probability="{prob:.5f}" from="{frm}" to="{to}" departLane="best" departSpeed="max"/>'
        )
    lines.append("</routes>\n")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
