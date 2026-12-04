"""Execution parity tests: Native SUMO fixed program vs ContinuousTLSExecutor."""

import random
import tempfile
from pathlib import Path

import sumolib
import traci

from continuous_executor import ContinuousTLSExecutor, extract_native_programs
from metrics_v2 import parse_tripinfo_extended

NET_DIR = Path(__file__).resolve().parents[1] / "networks"


def _run_parity(net_path: Path, use_executor: bool, dur: int = 180, seed: int = 1):
    net = sumolib.net.readNet(str(net_path))
    progs = extract_native_programs(net_path)
    execs = {tid: ContinuousTLSExecutor(p) for tid, p in progs.items()}

    edges = [e for e in net.getEdges() if not e.isSpecial() and e.allows("passenger")]
    rng = random.Random(seed)
    od = []
    for _ in range(80):
        u, v = rng.choice(edges), rng.choice(edges)
        if u.getID() != v.getID():
            path, _ = net.getShortestPath(u, v)
            if path and len(path) >= 2:
                od.append((u.getID(), v.getID()))

    with tempfile.TemporaryDirectory() as tmp:
        rou = Path(tmp) / "trips.rou.xml"
        lines = ["<routes>", '  <vType id="car" maxSpeed="13.89"/>']
        for i, (u, v) in enumerate(od[:30]):
            lines.append(f'  <trip id="t_{i}" type="car" depart="{i * 3.0}" from="{u}" to="{v}"/>')
        lines.append("</routes>")
        rou.write_text("\n".join(lines), encoding="utf-8")
        tripinfo = Path(tmp) / "tripinfo.xml"

        traci.start([
            sumolib.checkBinary("sumo"), "-n", str(net_path), "-r", str(rou),
            "--seed", str(seed), "--end", str(dur),
            "--tripinfo-output", str(tripinfo), "--tripinfo-output.write-unfinished", "true",
            "--no-step-log", "true", "--no-warnings", "true",
        ])
        states = []
        try:
            for step in range(dur):
                if use_executor:
                    for tid, ex in execs.items():
                        st, _ = ex.current_state(step)
                        traci.trafficlight.setRedYellowGreenState(tid, st)
                traci.simulationStep()
                states.append({tid: traci.trafficlight.getRedYellowGreenState(tid) for tid in progs})
        finally:
            traci.close()
        metrics = parse_tripinfo_extended(tripinfo, float(dur))
    return states, metrics


def test_execution_parity_almaty_single():
    net_path = NET_DIR / "almaty_single.net.xml"
    s_native, m_native = _run_parity(net_path, use_executor=False)
    s_exec, m_exec = _run_parity(net_path, use_executor=True)
    assert s_native == s_exec
    assert m_native["mean_waiting_time_s"] == m_exec["mean_waiting_time_s"]
    assert m_native["completed_trips"] == m_exec["completed_trips"]
