"""C2. SUMO симуляциясын TraCI арқылы fixed немесе adaptive бағдаршаммен іске қосу.

Бағдаршамды осы скрипт басқарады (SUMO-ның өз бағдарламасы емес):
әр қадамда TraCI арқылы сигнал күйі беріледі. Контроллер — services/controller
модулі, яғни SUMO-да дәл сол fixed_signal_plan / calculate_signal_plan тексеріледі.

Adaptive режимде әр цикл соңында «виртуалды детектор» деректері (циклде әр
кіреберіске кірген көліктер саны + циклдегі ең үлкен кезек) Vision келісімшарты
форматында контроллерге беріледі, ол келесі циклдің жоспарын есептейді.

Іске қосу (репозиторий түбірінен):
    python services/simulation/runner.py --scenario S2_medium --mode adaptive --seed 42
    python services/simulation/runner.py --scenario S2_medium --mode fixed --seed 42 --gui
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "controller"))

from adaptive import allocate_greens, calculate_signal_plan  # noqa: E402
from fixed import fixed_signal_plan  # noqa: E402
from phases import load_config  # noqa: E402
from metrics import parse_tripinfo, trip_metrics  # noqa: E402
from scenarios import APPROACHES, SCENARIOS, TURN_SHARES, write_routes  # noqa: E402

NETWORK = HERE / "networks" / "intersection.net.xml"
CONTROLLER_CONFIG = HERE.parent / "controller" / "config.example.json"
RESULTS = HERE / "results"
TLS_ID = "C"
# fixed       — жасыл тең бөлінген тұрақты жоспар (қарапайым baseline);
# fixed_tuned — сценарийдің орташа сұранысына бір рет бапталған тұрақты жоспар
#               (Webster идеясы: критикалық ағынға пропорционал бөлу);
# adaptive    — әр цикл сайын детектор деректерімен қайта есептелетін жоспар.
MODES = ("fixed", "fixed_tuned", "adaptive")


def tuned_fixed_config(config: dict, scenario_id: str) -> dict:
    """Сценарийдің орташа сұранысына бапталған тұрақты жоспар конфигурациясы.

    Adaptive алгоритмімен бірдей бөлу ережесі қолданылады, бірақ бір рет,
    сценарийдің белгілі орташа ағыны (veh/h) бойынша — циклдан циклға өзгермейді.
    Бұл тұрақты жоспарды тарихи санау деректерімен баптаудың идеалды жағдайы.
    """
    cfg = load_config(config)
    flows = SCENARIOS[scenario_id]["flows"]
    loads = {p.id: float(max(flows[a] for a in p.approaches)) for p in cfg.phases}
    tuned = json.loads(json.dumps(config))
    tuned["timing"]["fixed_green_seconds"] = allocate_greens(loads, cfg)
    load_config(tuned)  # қауіпсіздік шектерін қайта тексеру
    return tuned


# ---------------------------------------------------------------- сигнал күйлері

def link_approaches(controlled_links: list, link_directions: list[str]) -> list[tuple[str, str]]:
    """Әр бағдаршам сілтемесі үшін (кіреберіс, бағыт) жұбы.

    controlled_links — traci.trafficlight.getControlledLinks нәтижесі,
    link_directions — әр сілтеменің бұрылысы: 's' тура, 'r' оңға, 'l' солға.
    """
    result = []
    for links, direction in zip(controlled_links, link_directions):
        in_lane = links[0][0]                      # мысалы "north_in_1"
        approach = in_lane.split("_in")[0]
        if approach not in APPROACHES:
            raise ValueError(f"Белгісіз кіреберіс жолағы: {in_lane}")
        result.append((approach, direction))
    return result


def signal_state(links: list[tuple[str, str]], green_approaches: set[str], color: str) -> str:
    """SUMO күй жолы: G — басым жасыл, g — жол беретін жасыл (солға бұрылыс), y, r.

    Фазаның кіреберістерінде солға бұрылыс 'g' — қарсы келе жатқан ағынға жол береді.
    """
    chars = []
    for approach, direction in links:
        if approach not in green_approaches or color == "all_red":
            chars.append("r")
        elif color == "yellow":
            chars.append("y")
        else:
            chars.append("g" if direction == "l" else "G")
    return "".join(chars)


def plan_steps(plan: dict) -> list[tuple[str, set[str], str, int]]:
    """Жоспар → (фаза, кіреберістер, түс, ұзақтық) тізбегі, бір цикл."""
    steps = []
    for p in plan["phases"]:
        approaches = set(p["approaches"])
        steps.append((p["id"], approaches, "green", p["green_seconds"]))
        steps.append((p["id"], approaches, "yellow", p["yellow_seconds"]))
        if p["all_red_seconds"] > 0:
            steps.append((p["id"], approaches, "all_red", p["all_red_seconds"]))
    return steps


# ---------------------------------------------------------------- симуляция

def _sumo_binary(gui: bool) -> str:
    import sumo  # eclipse-sumo pip пакеті

    os.environ.setdefault("SUMO_HOME", sumo.SUMO_HOME)
    from sumolib import checkBinary

    return checkBinary("sumo-gui" if gui else "sumo")


def run_simulation(scenario_id: str, mode: str, seed: int, simulation_seconds: int = 1800,
                   gui: bool = False, out_dir: Path | None = None,
                   controller_config: dict | None = None) -> dict:
    """Бір прогон. Нәтиже: сценарий, режим, seed, метрикалар және циклдер журналы."""
    if mode not in MODES:
        raise ValueError(f"mode {MODES} ішінен болуы керек, берілгені {mode!r}")
    if scenario_id not in SCENARIOS:
        raise ValueError(f"Белгісіз сценарий '{scenario_id}'. Бары: {sorted(SCENARIOS)}")
    import traci

    config = controller_config or json.loads(CONTROLLER_CONFIG.read_text())
    if mode == "fixed_tuned":
        config = tuned_fixed_config(config, scenario_id)
    run_id = f"{scenario_id}_{mode}_seed{seed}"
    out_dir = Path(out_dir or RESULTS / "runs") / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    routes = write_routes(scenario_id, out_dir / "routes.rou.xml", simulation_seconds)
    tripinfo = out_dir / "tripinfo.xml"

    cmd = [_sumo_binary(gui), "-n", str(NETWORK), "-r", str(routes),
           "--seed", str(seed), "--end", str(simulation_seconds),
           "--tripinfo-output", str(tripinfo), "--time-to-teleport", "300",
           "--no-step-log", "true", "--no-warnings", "true", "--duration-log.disable", "true"]
    if gui:
        cmd += ["--start", "--quit-on-end"]
    traci.start(cmd, label=run_id)
    conn = traci.getConnection(run_id)

    try:
        controlled = conn.trafficlight.getControlledLinks(TLS_ID)
        directions = []
        for links in controlled:
            in_lane, out_lane = links[0][0], links[0][1]
            direction = next(l[6] for l in conn.lane.getLinks(in_lane) if l[0] == out_lane)
            directions.append(direction)
        links = link_approaches(controlled, directions)

        plan = fixed_signal_plan(config)
        cycle_log = []
        entered = {a: 0 for a in APPROACHES}
        # Циклдегі ең үлкен кезек. Цикл соңындағы кезекті алуға болмайды: ол сәтте
        # соңғы фаза жаңа ғана қызмет көрсеткен, ал алдыңғы фаза қызылда тұр —
        # бұл бір фазаның пайдасына жүйелі ауытқу береді.
        peak_queue = {a: 0 for a in APPROACHES}
        seen: set[str] = set()
        queue_sum = 0
        steps_done = 0
        teleports = 0
        cycle_start = 0

        while steps_done < simulation_seconds:
            for phase_id, approaches, color, duration in plan_steps(plan):
                conn.trafficlight.setRedYellowGreenState(TLS_ID, signal_state(links, approaches, color))
                for _ in range(duration):
                    if steps_done >= simulation_seconds:
                        break
                    conn.simulationStep()
                    steps_done += 1
                    teleports += conn.simulation.getStartingTeleportNumber()
                    for a in APPROACHES:
                        edge = f"{a}_in"
                        for vid in conn.edge.getLastStepVehicleIDs(edge):
                            if vid not in seen:
                                seen.add(vid)
                                entered[a] += 1
                        halting = conn.edge.getLastStepHaltingNumber(edge)
                        queue_sum += halting
                        peak_queue[a] = max(peak_queue[a], halting)

            # Цикл аяқталды: журнал және келесі жоспар.
            queue_now = dict(peak_queue)
            traffic = {
                "intersection_id": config.get("intersection_id", "intersection_001"),
                "interval_seconds": steps_done - cycle_start,
                "vehicle_counts": dict(entered),
                "total_vehicles": sum(entered.values()),
                "queue_length": queue_now,
                "source": f"sumo:{run_id}",
            }
            cycle_log.append({"start_s": cycle_start, "mode": plan["mode"],
                              "greens": {p["id"]: p["green_seconds"] for p in plan["phases"]},
                              "counts": dict(entered), "peak_queue": queue_now})
            if mode == "adaptive" and traffic["interval_seconds"] > 0:
                plan = calculate_signal_plan(traffic, config)
            entered = {a: 0 for a in APPROACHES}
            peak_queue = {a: 0 for a in APPROACHES}
            cycle_start = steps_done

        in_network = conn.vehicle.getIDCount()
    finally:
        conn.close()

    metrics = trip_metrics(parse_tripinfo(tripinfo), simulation_seconds)
    metrics["average_queue_length_vehicles"] = round(queue_sum / max(steps_done, 1), 2)
    metrics["vehicles_in_network_at_end"] = in_network
    metrics["teleports"] = teleports

    result = {
        "scenario_id": scenario_id,
        "scenario": {
            "label": SCENARIOS[scenario_id]["label"],
            "flows_veh_h": dict(SCENARIOS[scenario_id]["flows"]),
            "turn_shares": dict(TURN_SHARES),
            "network": NETWORK.name,
        },
        "mode": mode,
        "seed": seed,
        "simulation_seconds": simulation_seconds,
        "status": "completed",
        "metrics": metrics,
        "cycles": len(cycle_log),
        "adaptive_cycles": sum(1 for c in cycle_log if c["mode"] == "adaptive"),
    }
    (out_dir / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    (out_dir / "cycles.json").write_text(json.dumps(cycle_log, indent=2, ensure_ascii=False))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SUMO + TraCI: бір прогон (C2).")
    parser.add_argument("--scenario", default="S2_medium", choices=sorted(SCENARIOS))
    parser.add_argument("--mode", default="fixed", choices=MODES)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--seconds", type=int, default=1800, help="Симуляция ұзақтығы, с")
    parser.add_argument("--gui", action="store_true", help="sumo-gui терезесімен (демо)")
    args = parser.parse_args(argv)
    try:
        result = run_simulation(args.scenario, args.mode, args.seed, args.seconds, args.gui)
    except Exception as err:  # SUMO / TraCI қателерін түсінікті шығару
        print(json.dumps({"scenario_id": args.scenario, "mode": args.mode, "seed": args.seed,
                          "status": "failed", "error": str(err)}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
