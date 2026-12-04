"""Unified multi-intersection SUMO experiment CLI with real TraCI signal execution."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import sumolib
import traci

SIM_DIR = Path(__file__).resolve().parent
CONTROLLER_DIR = SIM_DIR.parent / "controller"
for p in (SIM_DIR, CONTROLLER_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from adapters.geometry_adapter import extract_network_geometries  # noqa: E402
from adapters.state_adapter import TraCIStateCollector  # noqa: E402
from metrics_v2 import parse_tripinfo_extended  # noqa: E402
from pl_atc.allocation import allocate_greens_from_pressures  # noqa: E402
from pl_atc.config import PLATCConfig, Variant  # noqa: E402
from pl_atc.controller import PLATCController  # noqa: E402
from pl_atc.models import IntersectionGeometry  # noqa: E402
from scenarios_v2 import SCENARIOS_V2, write_scenario_routes  # noqa: E402

NETWORK_FILES = {
    "single": SIM_DIR / "networks" / "intersection.net.xml",
    "corridor": SIM_DIR / "networks" / "corridor.net.xml",
    "grid3x3": SIM_DIR / "networks" / "grid3x3.net.xml",
}


def _build_phase_link_map(net_path: Path) -> Dict[str, Dict[str, str]]:
    """For each TLS and each green phase, build the exact SUMO signal state string."""
    net = sumolib.net.readNet(str(net_path), withPrograms=True)
    result: Dict[str, Dict[str, str]] = {}
    for tls in net.getTrafficLights():
        tls_id = tls.getID()
        connections = tls.getConnections()
        n_links = max((idx for _, _, idx in connections), default=-1) + 1
        programs = tls.getPrograms()
        phase_strings: Dict[str, str] = {}
        if programs:
            prog = next(iter(programs.values()))
            for idx, ph in enumerate(prog.getPhases()):
                if "G" in ph.state or "g" in ph.state:
                    phase_strings[f"{tls_id}_p{idx}"] = ph.state
        if not phase_strings:
            phase_strings[f"{tls_id}_p0"] = "G" * max(1, n_links)
        result[tls_id] = phase_strings
    return result


class TLSExecutor:
    """Independent per-TLS phase-timing executor applying green/yellow/all-red via TraCI."""

    def __init__(
        self,
        tls_id: str,
        geometry: IntersectionGeometry,
        phase_strings: Dict[str, str],
        yellow_s: int = 3,
        all_red_s: int = 2,
    ) -> None:
        self.tls_id = tls_id
        self.geometry = geometry
        self.phase_strings = phase_strings
        self.yellow_s = yellow_s
        self.all_red_s = all_red_s
        self.schedule: List[Tuple[str, Set[str], int]] = []
        self.step_idx = 0
        self._build_equal_schedule(90)

    def _build_equal_schedule(self, cycle_s: int) -> None:
        n = len(self.geometry.phases)
        g_total = cycle_s - n * (self.yellow_s + self.all_red_s)
        base = max(1, g_total // n)
        greens = {p.phase_id: base for p in self.geometry.phases}
        self.set_schedule(greens)

    def set_schedule(self, greens: Dict[str, int]) -> None:
        sched: List[Tuple[str, Set[str], int]] = []
        for p in self.geometry.phases:
            g_str = self.phase_strings.get(p.phase_id, "G")
            y_str = "".join("y" if c in ("G", "g") else "r" for c in g_str)
            r_str = "r" * len(g_str)
            g_dur = max(1, int(greens.get(p.phase_id, 15)))
            edges = set(p.approaches)
            for _ in range(g_dur):
                sched.append((g_str, edges, 1))
            for _ in range(self.yellow_s):
                sched.append((y_str, set(), 1))
            for _ in range(self.all_red_s):
                sched.append((r_str, set(), 1))
        self.schedule = sched
        self.step_idx = 0

    def step(self, conn) -> Tuple[str, str, Set[str]]:
        if not self.schedule:
            return ("", "", set())
        req_state, active_edges, _ = self.schedule[self.step_idx % len(self.schedule)]
        conn.trafficlight.setRedYellowGreenState(self.tls_id, req_state)
        obs_state = conn.trafficlight.getRedYellowGreenState(self.tls_id)
        self.step_idx += 1
        return (req_state, obs_state, active_edges)

    @property
    def cycle_length(self) -> int:
        return max(1, len(self.schedule))


def run_single_experiment(
    network: str,
    scenario_id: str,
    algorithm: str,
    seed: int = 1,
    duration: int | None = None,
    headless: bool = True,
    out_dir: Path | None = None,
    controller_params: Optional[Dict[str, float]] = None,
) -> Dict:
    t0 = time.perf_counter()
    net_path = NETWORK_FILES[network]
    spec = SCENARIOS_V2[scenario_id]
    sim_duration = duration or spec.duration_s

    geometries = extract_network_geometries(net_path)
    phase_link_map = _build_phase_link_map(net_path)

    variant_map = {
        "pl_atc_v1": Variant.V1_GEOMETRY,
        "pl_atc_v2": Variant.V2_MULTIFACTOR,
        "pl_atc_v3": Variant.V3_NETWORK,
    }

    params = controller_params or {}
    cfg_kwargs = {
        k: float(params[k])
        for k in (
            "alpha_queue",
            "beta_demand",
            "gamma_wait",
            "delta_speed",
            "spillback_exponent_k",
            "ema_alpha",
            "downstream_block_threshold",
        )
        if k in params
    }

    controllers: Dict[str, PLATCController] = {}
    collectors: Dict[str, TraCIStateCollector] = {}
    executors: Dict[str, TLSExecutor] = {}
    effective_cfg_dict: Dict = {}

    for tls_id, geom in geometries.items():
        collectors[tls_id] = TraCIStateCollector(geom)
        executors[tls_id] = TLSExecutor(tls_id, geom, phase_link_map[tls_id])
        if algorithm in variant_map:
            cfg = PLATCConfig(variant=variant_map[algorithm], cycle_seconds=90, **cfg_kwargs)
            controllers[tls_id] = PLATCController(geom, cfg)
            if not effective_cfg_dict:
                effective_cfg_dict = asdict(cfg)

    cfg_hash = hashlib.sha256(
        json.dumps({"algorithm": algorithm, **effective_cfg_dict}, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        rou_path = write_scenario_routes(spec, tmp_path / f"{scenario_id}.rou.xml")
        tripinfo_path = tmp_path / "tripinfo.xml"

        sumo_bin = sumolib.checkBinary("sumo" if headless else "sumo-gui")
        cmd = [
            sumo_bin,
            "-n", str(net_path),
            "-r", str(rou_path),
            "--seed", str(seed),
            "--end", str(sim_duration),
            "--tripinfo-output", str(tripinfo_path),
            "--tripinfo-output.write-unfinished", "true",
            "--no-step-log", "true",
            "--no-warnings", "true",
        ]

        traci.start(cmd)
        teleports = 0
        queue_samples: List[int] = []
        decisions: List[Dict] = []
        state_mismatches = 0

        try:
            for step in range(sim_duration):
                traci.simulationStep()
                teleports += traci.simulation.getStartingTeleportNumber()

                step_halting = 0
                for tls_id, geom in geometries.items():
                    req_s, obs_s, active_edges = executors[tls_id].step(traci)
                    if req_s != obs_s:
                        state_mismatches += 1
                    for e in geom.incoming_edges:
                        step_halting += traci.edge.getLastStepHaltingNumber(e)
                    collectors[tls_id].step(traci, active_edges, dt=1.0)

                    if executors[tls_id].step_idx % executors[tls_id].cycle_length == 0:
                        snap = collectors[tls_id].snapshot(traci, float(executors[tls_id].cycle_length), float(step))
                        collectors[tls_id].reset_interval()

                        if tls_id in controllers:
                            plan = controllers[tls_id].calculate_plan(snap)
                            greens = {p.phase_id: p.green_seconds for p in plan.phases}
                            executors[tls_id].set_schedule(greens)
                            decisions.append({
                                "time_s": step,
                                "tls_id": tls_id,
                                "algorithm": algorithm,
                                "config_hash": cfg_hash,
                                "greens": greens,
                                "reasons": {p.phase_id: p.reason for p in plan.phases},
                                "requested_state": req_s,
                                "observed_state": obs_s,
                            })
                        elif algorithm == "max_pressure":
                            pressures = {}
                            for p in geom.phases:
                                p_val = max(
                                    (snap.approaches[e].queue_length_veh.value or 0.0)
                                    for e in p.approaches
                                    if e in snap.approaches
                                )
                                pressures[p.phase_id] = p_val
                            greens = allocate_greens_from_pressures(
                                [p.phase_id for p in geom.phases], pressures, PLATCConfig(cycle_seconds=90)
                            )
                            executors[tls_id].set_schedule(greens)
                            decisions.append({
                                "time_s": step,
                                "tls_id": tls_id,
                                "algorithm": algorithm,
                                "config_hash": cfg_hash,
                                "greens": greens,
                                "requested_state": req_s,
                                "observed_state": obs_s,
                            })
                queue_samples.append(step_halting)
        finally:
            traci.close()

        metrics = parse_tripinfo_extended(tripinfo_path, float(sim_duration))

    elapsed = round(time.perf_counter() - t0, 3)
    result = {
        "network": network,
        "scenario": scenario_id,
        "algorithm": algorithm,
        "seed": seed,
        "duration_s": sim_duration,
        "tls_count": len(geometries),
        "config_hash": cfg_hash,
        "effective_params": effective_cfg_dict,
        "state_mismatches": state_mismatches,
        "decisions_count": len(decisions),
        "avg_network_queue_veh": round(sum(queue_samples) / len(queue_samples), 3) if queue_samples else 0.0,
        "max_network_queue_veh": max(queue_samples) if queue_samples else 0,
        "teleports": teleports,
        "execution_time_s": elapsed,
        **metrics,
    }

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{network}_{scenario_id}_{algorithm}_s{seed}.json").write_text(
            json.dumps({"result": result, "sample_decisions": decisions[:10]}, indent=2),
            encoding="utf-8",
        )

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Phase 3.1 SUMO experiment runner")
    parser.add_argument("--network", choices=list(NETWORK_FILES.keys()), required=True)
    parser.add_argument("--scenario", choices=list(SCENARIOS_V2.keys()), required=True)
    parser.add_argument("--algorithm", default="pl_atc_v3")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--duration", type=int, default=None)
    parser.add_argument("--headless", action="store_true", default=True)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    res = run_single_experiment(
        network=args.network,
        scenario_id=args.scenario,
        algorithm=args.algorithm,
        seed=args.seed,
        duration=args.duration,
        headless=args.headless,
        out_dir=args.out,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
