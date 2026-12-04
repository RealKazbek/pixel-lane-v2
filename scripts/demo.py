"""PIXEL LANE V2 — Teacher Demonstration & Almaty City HARD MODE."""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict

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
GUI_SETTINGS = SIM_DIR / "gui_settings.xml"

DIFFICULTY_TRIPS = {
    "easy": 1000,
    "normal": 3000,
    "hard": 6000,
    "extreme": 8000,
}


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
    difficulty: str = "normal",
) -> int:
    net = sumolib.net.readNet(str(net_path))
    edges = [e for e in net.getEdges() if not e.isSpecial() and e.allows("passenger")]
    target = DIFFICULTY_TRIPS.get(difficulty, 3000)
    # Scale for single intersection so it doesn't deadlock
    if "single" in net_path.stem:
        target = max(60, target // 15)
    elif "corridor" in net_path.stem:
        target = max(150, target // 5)
    elif "district" in net_path.stem:
        target = max(300, target // 2)

    rng = random.Random(seed)
    od = []
    attempts = 0
    while len(od) < target and attempts < target * 4:
        attempts += 1
        u, v = rng.choice(edges), rng.choice(edges)
        if u.getID() != v.getID():
            path, _ = net.getShortestPath(u, v)
            if path and len(path) >= 2:
                od.append((u.getID(), v.getID()))

    lines = ["<routes>", '  <vType id="car" maxSpeed="13.89"/>']
    for i, (u, v) in enumerate(od):
        if difficulty == "extreme" and (len(od) // 3 <= i <= 2 * len(od) // 3):
            dep = round(dur * 0.3 + (i - len(od) // 3) * (dur * 0.25 / max(1, len(od) // 3)), 1)
        else:
            dep = round(i * (dur / max(1, len(od))), 1)
        if dep < dur:
            lines.append(f'  <trip id="v_{i}" type="car" depart="{dep}" from="{u}" to="{v}"/>')
    lines.append("</routes>\n")
    out_rou.write_text("\n".join(lines), encoding="utf-8")
    return len(od)


def run_demo_sim(
    net_name: str,
    algo: str,
    gui: bool = True,
    dur: int = 300,
    seed: int = 42,
    difficulty: str = "normal",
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
        n_gen = _generate_demo_routes(net_path, rou, dur=dur, seed=seed, difficulty=difficulty)
        tripinfo = Path(tmp) / "tripinfo.xml"

        binary = sumolib.checkBinary("sumo-gui" if gui else "sumo")
        cmd = [
            binary, "-n", str(net_path), "-r", str(rou),
            "--seed", str(seed), "--end", str(dur),
            "--tripinfo-output", str(tripinfo), "--tripinfo-output.write-unfinished", "true",
            "--no-step-log", "true", "--no-warnings", "true",
        ]
        if gui and GUI_SETTINGS.exists():
            cmd += ["--gui-settings-file", str(GUI_SETTINGS), "--start", "--quit-on-end"]

        traci.start(cmd)
        closed = False
        t0 = time.perf_counter()
        try:
            for step in range(dur):
                if algo != "fixed":
                    for tid, ex in execs.items():
                        st, _ = ex.current_state(step)
                        traci.trafficlight.setRedYellowGreenState(tid, st)
                traci.simulationStep()

                if step % 30 == 0:
                    active = traci.vehicle.getIDCount()
                    arrived = traci.simulation.getArrivedNumber()
                    print(f"[t={step:4d}s | {net_name} | {algo} | {difficulty.upper()}] TLS={len(execs)} active={active} arrived_step={arrived}")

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
        except (traci.exceptions.FatalTraCIError, KeyboardInterrupt):
            print("\n[INFO] Симуляция остановлена пользователем или SUMO GUI закрыт.")
            closed = True
        finally:
            if not closed:
                try:
                    traci.close()
                except traci.exceptions.TraCIException:
                    pass
        metrics = parse_tripinfo_extended(tripinfo, float(dur))
    return {
        "network": net_name,
        "algorithm": algo,
        "difficulty": difficulty,
        "generated_vehicles": n_gen,
        "tls_count": len(execs),
        "elapsed_s": round(time.perf_counter() - t0, 2),
        **metrics,
    }


def run_side_by_side_comparison(
    net_name: str = "almaty_city",
    difficulty: str = "hard",
    gui: bool = True,
    dur: int = 3600,
    seed: int = 42,
) -> Dict:
    """Run Fixed (left) and PL-ATC V3 (right) in parallel TraCI connections."""
    DEMO_OUT.mkdir(parents=True, exist_ok=True)
    net_path = NET_DIR / f"{net_name}.net.xml"
    sel_path = ROOT / "services" / "optimization" / "configs" / "selected_pl_atc_config.json"
    sel_params = json.loads(sel_path.read_text(encoding="utf-8"))

    geoms = extract_network_geometries(net_path)
    progs = extract_native_programs(net_path)
    execs = {tid: ContinuousTLSExecutor(progs[tid]) for tid in geoms if tid in progs}
    cols = {tid: TraCIStateCollector(g) for tid, g in geoms.items()}
    ctrls = {tid: PLATCController(g, _make_cfg(g, progs[tid], sel_params)) for tid, g in geoms.items() if tid in progs}

    with tempfile.TemporaryDirectory() as tmp:
        rou = Path(tmp) / "demo.rou.xml"
        n_gen = _generate_demo_routes(net_path, rou, dur=dur, seed=seed, difficulty=difficulty)
        trip_fix = Path(tmp) / "trip_fix.xml"
        trip_v3 = Path(tmp) / "trip_v3.xml"

        binary = sumolib.checkBinary("sumo-gui" if gui else "sumo")
        base_cmd = [
            binary, "-n", str(net_path), "-r", str(rou),
            "--seed", str(seed), "--end", str(dur),
            "--tripinfo-output.write-unfinished", "true",
            "--no-step-log", "true", "--no-warnings", "true",
        ]
        if gui and GUI_SETTINGS.exists():
            base_cmd += ["--gui-settings-file", str(GUI_SETTINGS), "--start", "--quit-on-end"]

        traci.start(base_cmd + ["--tripinfo-output", str(trip_fix)], label="fixed")
        traci.start(base_cmd + ["--tripinfo-output", str(trip_v3)], label="adaptive")
        c_fix = traci.getConnection("fixed")
        c_v3 = traci.getConnection("adaptive")

        try:
            for step in range(dur):
                for tid, ex in execs.items():
                    st, _ = ex.current_state(step)
                    c_v3.trafficlight.setRedYellowGreenState(tid, st)
                c_fix.simulationStep()
                c_v3.simulationStep()

                if step % 300 == 0:
                    print(
                        f"[t={step:4d}s] Fixed active={c_fix.vehicle.getIDCount()} | "
                        f"PL-ATC V3 active={c_v3.vehicle.getIDCount()}"
                    )

                for tid, ex in execs.items():
                    cols[tid].step(c_v3, set(), 1.0)
                    if (step - ex.program.offset_s) % ex.cycle_seconds == ex.cycle_seconds - 1:
                        snap = cols[tid].snapshot(c_v3, float(ex.cycle_seconds), float(step))
                        cols[tid].reset_interval()
                        plan = ctrls[tid].calculate_plan(snap)
                        ex.update_green_durations({
                            ex.green_indices[i]: p.green_seconds
                            for i, p in enumerate(plan.phases) if i < len(ex.green_indices)
                        })
        except (traci.exceptions.FatalTraCIError, KeyboardInterrupt):
            print("\n[INFO] Сравнение остановлено пользователем.")
        finally:
            for conn in (c_fix, c_v3):
                try:
                    conn.close()
                except traci.exceptions.TraCIException:
                    pass

        m_fix = parse_tripinfo_extended(trip_fix, float(dur))
        m_v3 = parse_tripinfo_extended(trip_v3, float(dur))

    w_fix = m_fix.get("mean_waiting_time_s", 0.0)
    w_v3 = m_v3.get("mean_waiting_time_s", 0.0)
    diff = round(((w_v3 - w_fix) / max(0.01, w_fix)) * 100.0, 1)
    comp = {"network": net_name, "difficulty": difficulty, "duration_s": dur, "generated_vehicles": n_gen, "fixed": m_fix, "pl_atc_v3": m_v3, "wait_diff_pct": diff}
    (DEMO_OUT / "city_3600s_comparison.json").write_text(json.dumps(comp, indent=2), encoding="utf-8")
    return comp


def run_comparison(net_name: str = "almaty_city", difficulty: str = "hard", gui: bool = True, dur: int = 3600, seed: int = 42) -> Dict:
    return run_side_by_side_comparison(net_name, difficulty, gui=gui, dur=dur, seed=seed)


def main() -> None:
    os.environ.setdefault("SUMO_HOME", str(ROOT / ".venv" / "lib" / "python3.12" / "site-packages" / "sumo"))
    os.environ["PATH"] = f"{ROOT / '.venv' / 'bin'}:{os.environ.get('PATH', '')}"

    parser = argparse.ArgumentParser(description="PIXEL LANE V2 Demo")
    parser.add_argument("--mode", choices=["fixed", "v3", "v4", "compare", "district", "city"], default=None)
    parser.add_argument("--network", default="almaty_city")
    parser.add_argument("--difficulty", choices=["easy", "normal", "hard", "extreme"], default="normal")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--duration", type=int, default=3600)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    gui = not args.headless
    if args.mode:
        if args.mode == "city":
            print(json.dumps(run_demo_sim("almaty_city", "pl_atc_v3", gui=gui, dur=args.duration, seed=args.seed, difficulty=args.difficulty), indent=2))
        elif args.mode == "district":
            print(json.dumps(run_demo_sim("almaty_district", "pl_atc_v3", gui=gui, dur=args.duration, seed=args.seed, difficulty=args.difficulty), indent=2))
        elif args.mode == "compare":
            print(json.dumps(run_comparison(args.network, args.difficulty, gui=gui, dur=args.duration, seed=args.seed), indent=2))
        else:
            algo = {"fixed": "fixed", "v3": "pl_atc_v3", "v4": "pl_atc_v4"}[args.mode]
            print(json.dumps(run_demo_sim(args.network, algo, gui=gui, dur=args.duration, seed=args.seed, difficulty=args.difficulty), indent=2))
        return

    while True:
        print("\nPIXEL LANE — INTELLIGENT TRAFFIC CONTROL")
        print("1. Single Intersection — Fixed")
        print("2. Single Intersection — Adaptive")
        print("3. Almaty Corridor")
        print("4. Almaty District — 25 TLS")
        print("5. Almaty City — ~142 TLS")
        print("6. Fixed vs Adaptive — City Comparison")
        print("7. HARD MODE — Rush Hour")
        print("8. EXTREME MODE — Traffic Incident")
        print("9. View Comparison Results")
        print("0. Exit")
        ch = input("Выберите режим [0-9]: ").strip()
        if ch == "0":
            break
        elif ch == "1":
            run_demo_sim("almaty_single", "fixed", gui=gui, dur=args.duration)
        elif ch == "2":
            run_demo_sim("almaty_single", "pl_atc_v3", gui=gui, dur=args.duration)
        elif ch == "3":
            run_demo_sim("almaty_corridor", "pl_atc_v3", gui=gui, dur=args.duration)
        elif ch == "4":
            run_demo_sim("almaty_district", "pl_atc_v3", gui=gui, dur=args.duration)
        elif ch == "5":
            run_demo_sim("almaty_city", "pl_atc_v3", gui=gui, dur=args.duration, difficulty="normal")
        elif ch == "6":
            run_comparison("almaty_city", "hard", gui=gui, dur=args.duration)
        elif ch == "7":
            run_demo_sim("almaty_city", "pl_atc_v3", gui=gui, dur=args.duration, difficulty="hard")
        elif ch == "8":
            run_demo_sim("almaty_city", "pl_atc_v3", gui=gui, dur=args.duration, difficulty="extreme")
        elif ch == "9":
            p = DEMO_OUT / "city_comparison_results.json"
            print(p.read_text(encoding="utf-8") if p.exists() else "Результаты ещё не сформированы.")


if __name__ == "__main__":
    main()
