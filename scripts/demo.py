"""Teacher Demonstration Entry Point for Pixel Lane V2 (SUMO GUI + PL-ATC)."""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import tempfile
from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
import sumolib
import traci

ROOT = Path(__file__).resolve().parent.parent
SIM_DIR = ROOT / "services" / "simulation"
CTRL_DIR = ROOT / "services" / "controller"
for p in (ROOT, SIM_DIR, CTRL_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from adapters.geometry_adapter import extract_network_geometries  # noqa: E402
from adapters.state_adapter import TraCIStateCollector  # noqa: E402
from continuous_executor import ContinuousTLSExecutor, extract_native_programs  # noqa: E402
from metrics_v2 import parse_tripinfo_extended  # noqa: E402
from pl_atc.config import PLATCConfig, Variant  # noqa: E402
from pl_atc.controller import PLATCController  # noqa: E402
from pl_atc.v4 import NeighborLink, PLATCV4Controller  # noqa: E402

NET_DIR = SIM_DIR / "networks"
DEMO_OUT = ROOT / "reports" / "demo"


def _make_cfg(geom, prog, sel_params: Dict[str, float]) -> PLATCConfig:
    n = max(1, len(geom.phases))
    cyc = prog.cycle_seconds
    y, r = 3, 2
    g_total = cyc - n * (y + r)
    g_min = max(1, g_total // n) if g_total < n * 10 else 10
    g_max = max(g_min, g_total - (n - 1) * g_min)
    return PLATCConfig(
        variant=Variant.V3_NETWORK,
        cycle_seconds=cyc,
        yellow_seconds=y,
        all_red_seconds=r,
        min_green_seconds=g_min,
        max_green_seconds=g_max,
        max_red_seconds=max(80, cyc - g_min),
        **sel_params,
    )


def _generate_demo_routes(
    net_path: Path,
    out_rou: Path,
    dur: int,
    seed: int = 42,
    scenario: str = "normal",
) -> None:
    net = sumolib.net.readNet(str(net_path))
    edges = [e for e in net.getEdges() if not e.isSpecial() and e.allows("passenger")]
    rng = random.Random(seed)
    od = []
    for _ in range(400):
        u, v = rng.choice(edges), rng.choice(edges)
        if u.getID() != v.getID():
            path, _ = net.getShortestPath(u, v)
            if path and len(path) >= 2:
                od.append((u.getID(), v.getID()))

    n_trips = {"normal": 120, "high": 240, "asymmetric": 180, "surge": 200, "time_varying": 180}.get(scenario, 120)
    od = od[:n_trips]
    lines = ["<routes>", '  <vType id="car" maxSpeed="13.89" color="1,0.8,0"/>']
    for i, (u, v) in enumerate(od):
        if scenario == "surge" and i > len(od) // 3 and i < 2 * len(od) // 3:
            dep = round(dur * 0.35 + (i - len(od) // 3) * 0.8, 1)
        elif scenario == "time_varying":
            dep = round((i / max(1, len(od))) ** 1.4 * dur, 1)
        else:
            dep = round(i * (dur / max(1, len(od))), 1)
        if dep < dur:
            lines.append(f'  <trip id="demo_{i}" type="car" depart="{dep}" from="{u}" to="{v}"/>')
    lines.append("</routes>\n")
    out_rou.write_text("\n".join(lines), encoding="utf-8")


def run_demo_sim(
    net_name: str,
    algo: str,
    gui: bool = True,
    dur: int = 240,
    seed: int = 42,
    delay_ms: int = 60,
    scenario: str = "normal",
) -> Dict:
    net_path = NET_DIR / f"{net_name}.net.xml"
    sel_path = ROOT / "services" / "optimization" / "configs" / "selected_pl_atc_config.json"
    sel_params = json.loads(sel_path.read_text(encoding="utf-8"))

    geoms = extract_network_geometries(net_path)
    progs = extract_native_programs(net_path)
    execs = {tid: ContinuousTLSExecutor(progs[tid]) for tid in geoms if tid in progs}
    cols = {tid: TraCIStateCollector(g) for tid, g in geoms.items()}
    ctrls = {}
    for tid, g in geoms.items():
        if tid not in progs:
            continue
        if algo == "pl_atc_v3":
            ctrls[tid] = PLATCController(g, _make_cfg(g, progs[tid], sel_params))
        elif algo == "pl_atc_v4":
            ctrls[tid] = PLATCV4Controller(g, _make_cfg(g, progs[tid], sel_params))

    with tempfile.TemporaryDirectory() as tmp:
        rou = Path(tmp) / "demo.rou.xml"
        _generate_demo_routes(net_path, rou, dur=dur, seed=seed, scenario=scenario)
        tripinfo = Path(tmp) / "tripinfo.xml"

        binary = sumolib.checkBinary("sumo-gui" if gui else "sumo")
        cmd = [
            binary, "-n", str(net_path), "-r", str(rou),
            "--seed", str(seed), "--end", str(dur),
            "--tripinfo-output", str(tripinfo), "--tripinfo-output.write-unfinished", "true",
            "--no-step-log", "true", "--no-warnings", "true",
        ]
        if gui:
            cmd += ["--start", "--quit-on-end", "--delay", str(delay_ms)]

        traci.start(cmd)
        try:
            for step in range(dur):
                if algo != "fixed":
                    for tid, ex in execs.items():
                        st, _ = ex.current_state(step)
                        traci.trafficlight.setRedYellowGreenState(tid, st)
                traci.simulationStep()
                if algo != "fixed":
                    for tid, ex in execs.items():
                        cols[tid].step(traci, set(), 1.0)
                        if (step - ex.program.offset_s) % ex.cycle_seconds == ex.cycle_seconds - 1:
                            snap = cols[tid].snapshot(traci, float(ex.cycle_seconds), float(step))
                            cols[tid].reset_interval()
                            if algo == "pl_atc_v3":
                                plan = ctrls[tid].calculate_plan(snap)
                            else:
                                links = {
                                    e: NeighborLink("up", tid, e, 200.0, snap.approaches[e].avg_speed_mps.value or 10.0, snap.approaches[e].arrival_rate_vph.value or 0.0, 0.7)
                                    for e in geoms[tid].incoming_edges
                                }
                                plan = ctrls[tid].calculate_plan(snap, neighbor_links=links)
                            ex.update_green_durations({
                                ex.green_indices[i]: p.green_seconds
                                for i, p in enumerate(plan.phases) if i < len(ex.green_indices)
                            })
                            if len(geoms) <= 4:
                                summary = " | ".join(f"{p.phase_id}:{p.green_seconds}s(P={p.effective_pressure:.2f})" for p in plan.phases)
                                print(f"[t={step:3d}s] TLS {tid}: {summary}")
        finally:
            traci.close()
        metrics = parse_tripinfo_extended(tripinfo, float(dur))
    return {"network": net_name, "algorithm": algo, "seed": seed, "duration_s": dur, **metrics}


def run_comparison(gui: bool = True, dur: int = 240, seed: int = 42) -> Dict:
    DEMO_OUT.mkdir(parents=True, exist_ok=True)
    print("\n--- Запуск 1/2: Fixed (Нативный фиксированный) ---")
    r_fix = run_demo_sim("almaty_single", "fixed", gui=gui, dur=dur, seed=seed)
    print("\n--- Запуск 2/2: PL-ATC V3 (Адаптивный) ---")
    r_v3 = run_demo_sim("almaty_single", "pl_atc_v3", gui=gui, dur=dur, seed=seed)

    w_fix = r_fix.get("mean_waiting_time_s", 0.0)
    w_v3 = r_v3.get("mean_waiting_time_s", 0.0)
    diff_pct = round(((w_v3 - w_fix) / max(0.01, w_fix)) * 100.0, 2)

    comp = {"fixed": r_fix, "pl_atc_v3": r_v3, "wait_diff_pct": diff_pct}
    (DEMO_OUT / "comparison_results.json").write_text(json.dumps(comp, indent=2), encoding="utf-8")

    fig, ax = plt.subplots(figsize=(5, 3.5))
    ax.bar(["Fixed", "PL-ATC V3"], [w_fix, w_v3], color=["#76b7b2", "#59a14f"])
    ax.set_ylabel("Mean Waiting Time (s)")
    ax.set_title(f"Almaty Single: Fixed vs PL-ATC V3 ({diff_pct:+.1f}%)")
    fig.tight_layout()
    fig.savefig(DEMO_OUT / "comparison_chart.png", dpi=150)

    print(f"\n=== ИТОГИ СРАВНЕНИЯ (almaty_single, {dur}s, seed={seed}) ===")
    print(f"Fixed     : wait={w_fix:.2f}s, completed={r_fix.get('completed_trips')}, unfinished={r_fix.get('unfinished_trips')}")
    print(f"PL-ATC V3 : wait={w_v3:.2f}s, completed={r_v3.get('completed_trips')}, unfinished={r_v3.get('unfinished_trips')} ({diff_pct:+.1f}%)")
    return comp


def main() -> None:
    os.environ.setdefault("SUMO_HOME", str(ROOT / ".venv" / "lib" / "python3.12" / "site-packages" / "sumo"))
    os.environ["PATH"] = f"{ROOT / '.venv' / 'bin'}:{os.environ.get('PATH', '')}"

    parser = argparse.ArgumentParser(description="Pixel Lane V2 Teacher Demo")
    parser.add_argument("--mode", choices=["fixed", "v3", "v4", "compare", "district"], default=None)
    parser.add_argument("--scenario", choices=["normal", "high", "asymmetric", "surge", "time_varying"], default="normal")
    parser.add_argument("--headless", action="store_true", help="Run without GUI")
    parser.add_argument("--duration", type=int, default=240)
    args = parser.parse_args()

    gui = not args.headless
    if args.mode:
        if args.mode == "fixed":
            print(json.dumps(run_demo_sim("almaty_single", "fixed", gui=gui, dur=args.duration), indent=2))
        elif args.mode == "v3":
            print(json.dumps(run_demo_sim("almaty_single", "pl_atc_v3", gui=gui, dur=args.duration), indent=2))
        elif args.mode == "v4":
            print(json.dumps(run_demo_sim("almaty_single", "pl_atc_v4", gui=gui, dur=args.duration), indent=2))
        elif args.mode == "compare":
            run_comparison(gui=gui, dur=args.duration)
        elif args.mode == "district":
            print(json.dumps(run_demo_sim("almaty_district", "pl_atc_v3", gui=gui, dur=args.duration), indent=2))
        return

    while True:
        print("\n=== PIXEL LANE V2 — Демонстрация для преподавателя ===")
        print("1. Fixed Traffic Lights (almaty_single)")
        print("2. PL-ATC V3 Adaptive Traffic Lights (almaty_single)")
        print("3. PL-ATC V4 Predictive Traffic Lights (almaty_single)")
        print("4. Fixed vs Adaptive Comparison (almaty_single)")
        print("5. Almaty District — 25 Traffic Lights (PL-ATC V3)")
        print("0. Exit")
        choice = input("Выберите режим [0-5]: ").strip()
        if choice == "0":
            break
        elif choice == "1":
            run_demo_sim("almaty_single", "fixed", gui=gui, dur=args.duration)
        elif choice == "2":
            run_demo_sim("almaty_single", "pl_atc_v3", gui=gui, dur=args.duration)
        elif choice == "3":
            run_demo_sim("almaty_single", "pl_atc_v4", gui=gui, dur=args.duration)
        elif choice == "4":
            run_comparison(gui=gui, dur=args.duration)
        elif choice == "5":
            run_demo_sim("almaty_district", "pl_atc_v3", gui=gui, dur=args.duration)


if __name__ == "__main__":
    main()
