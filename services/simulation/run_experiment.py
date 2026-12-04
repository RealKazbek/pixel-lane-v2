"""Unified multi-intersection SUMO experiment CLI for Phase 2."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List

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
from pl_atc.config import PLATCConfig, Variant  # noqa: E402
from pl_atc.controller import PLATCController  # noqa: E402
from scenarios_v2 import SCENARIOS_V2, write_scenario_routes  # noqa: E402

NETWORK_FILES = {
    "single": SIM_DIR / "networks" / "intersection.net.xml",
    "corridor": SIM_DIR / "networks" / "corridor.net.xml",
    "grid3x3": SIM_DIR / "networks" / "grid3x3.net.xml",
}


def run_single_experiment(
    network: str,
    scenario_id: str,
    algorithm: str,
    seed: int = 1,
    duration: int | None = None,
    headless: bool = True,
    out_dir: Path | None = None,
) -> Dict:
    t0 = time.perf_counter()
    net_path = NETWORK_FILES[network]
    spec = SCENARIOS_V2[scenario_id]
    sim_duration = duration or spec.duration_s

    geometries = extract_network_geometries(net_path)
    variant_map = {
        "pl_atc_v1": Variant.V1_GEOMETRY,
        "pl_atc_v2": Variant.V2_MULTIFACTOR,
        "pl_atc_v3": Variant.V3_NETWORK,
    }

    controllers: Dict[str, PLATCController] = {}
    collectors: Dict[str, TraCIStateCollector] = {}
    for tls_id, geom in geometries.items():
        collectors[tls_id] = TraCIStateCollector(geom)
        if algorithm in variant_map:
            cfg = PLATCConfig(variant=variant_map[algorithm], cycle_seconds=90)
            controllers[tls_id] = PLATCController(geom, cfg)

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
        cycle_len = 90

        try:
            for step in range(sim_duration):
                traci.simulationStep()
                teleports += traci.simulation.getStartingTeleportNumber()

                step_halting = 0
                for tls_id, geom in geometries.items():
                    active_edges = set()
                    for e in geom.incoming_edges:
                        step_halting += traci.edge.getLastStepHaltingNumber(e)
                    collectors[tls_id].step(traci, active_edges, dt=1.0)

                    if step > 0 and step % cycle_len == 0 and tls_id in controllers:
                        snap = collectors[tls_id].snapshot(traci, float(cycle_len), float(step))
                        plan = controllers[tls_id].calculate_plan(snap)
                        collectors[tls_id].reset_interval()
                        decisions.append({
                            "time_s": step,
                            "tls_id": tls_id,
                            "mode": plan.mode,
                            "greens": {p.phase_id: p.green_seconds for p in plan.phases},
                            "reasons": {p.phase_id: p.reason for p in plan.phases},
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
        "avg_network_queue_veh": round(sum(queue_samples) / len(queue_samples), 3) if queue_samples else 0.0,
        "max_network_queue_veh": max(queue_samples) if queue_samples else 0,
        "teleports": teleports,
        "execution_time_s": elapsed,
        **metrics,
    }

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{network}_{scenario_id}_{algorithm}_s{seed}.json").write_text(
            json.dumps({"result": result, "decisions_count": len(decisions), "sample_decisions": decisions[:5]}, indent=2),
            encoding="utf-8",
        )

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Phase 2 SUMO experiment runner")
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
