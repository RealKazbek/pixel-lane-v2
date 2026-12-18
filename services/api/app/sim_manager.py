"""Real headless SUMO + TraCI simulation session manager for FastAPI."""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import sumolib
import traci

ROOT = Path(__file__).resolve().parents[3]
SIM_DIR = ROOT / "services" / "simulation"
CTRL_DIR = ROOT / "services" / "controller"
for p in (ROOT, SIM_DIR, CTRL_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from adapters.geometry_adapter import extract_network_geometries  # noqa: E402
from adapters.state_adapter import TraCIStateCollector  # noqa: E402
from continuous_executor import ContinuousTLSExecutor, extract_native_programs  # noqa: E402
from pl_atc.config import PLATCConfig, Variant  # noqa: E402
from pl_atc.controller import PLATCController  # noqa: E402
from pl_atc.v4 import NeighborLink, PLATCV4Controller  # noqa: E402
from scripts.demo import _generate_demo_routes, _make_cfg  # noqa: E402

NET_DIR = SIM_DIR / "networks"


@dataclass
class SimSession:
    session_id: str
    network: str
    difficulty: str
    mode: str  # "compare", "fixed", "pl_atc_v3", "pl_atc_v4"
    duration_s: int = 3600
    seed: int = 42
    speed_multiplier: float = 5.0
    use_gui: bool = False
    paused: bool = False
    stopped: bool = False
    latest_frame: Dict[str, Any] = field(default_factory=dict)
    thread: Optional[threading.Thread] = None


class SimulationManager:
    def __init__(self) -> None:
        self.sessions: Dict[str, SimSession] = {}
        self.sel_params = json.loads(
            (ROOT / "services" / "optimization" / "configs" / "selected_pl_atc_config.json").read_text(encoding="utf-8")
        )

    def start_session(
        self,
        network: str = "almaty_district",
        difficulty: str = "normal",
        mode: str = "compare",
        duration_s: int = 3600,
        seed: int = 42,
        speed_multiplier: float = 5.0,
        use_gui: bool = False,
    ) -> str:
        sid = uuid.uuid4().hex[:8]
        sess = SimSession(
            session_id=sid,
            network=network,
            difficulty=difficulty,
            mode=mode,
            duration_s=duration_s,
            seed=seed,
            speed_multiplier=speed_multiplier,
            use_gui=use_gui,
        )
        self.sessions[sid] = sess
        t = threading.Thread(target=self._run_loop, args=(sess,), daemon=True)
        sess.thread = t
        t.start()
        return sid

    def _run_loop(self, sess: SimSession) -> None:
        net_path = NET_DIR / f"{sess.network}.net.xml"
        net = sumolib.net.readNet(str(net_path))
        geoms = extract_network_geometries(net_path)
        progs = extract_native_programs(net_path)

        algos = ["fixed", "pl_atc_v3"] if sess.mode == "compare" else [sess.mode]
        execs: Dict[str, Dict[str, ContinuousTLSExecutor]] = {}
        cols: Dict[str, Dict[str, TraCIStateCollector]] = {}
        ctrls: Dict[str, Dict[str, Any]] = {}

        for a in algos:
            execs[a] = {tid: ContinuousTLSExecutor(progs[tid]) for tid in geoms if tid in progs}
            cols[a] = {tid: TraCIStateCollector(g) for tid, g in geoms.items()}
            ctrls[a] = {}
            if a in ("pl_atc_v3", "pl_atc_v4"):
                for tid, g in geoms.items():
                    if tid not in progs:
                        continue
                    cfg = _make_cfg(g, progs[tid], self.sel_params)
                    ctrls[a][tid] = PLATCV4Controller(g, cfg) if a == "pl_atc_v4" else PLATCController(g, cfg)

        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path("/tmp/pixel_lane_routes_cache")
            cache_dir.mkdir(parents=True, exist_ok=True)
            rou = cache_dir / f"{sess.network}_{sess.difficulty}_{sess.duration_s}_{sess.seed}.rou.xml"
            if not rou.exists():
                sess.latest_frame = {"session_id": sess.session_id, "status": "preparing_routes", "time_s": 0}
                _generate_demo_routes(net_path, rou, dur=sess.duration_s, seed=sess.seed, difficulty=sess.difficulty)
            sess.latest_frame = {"session_id": sess.session_id, "status": "initializing_sumo", "time_s": 0}
            sumo_bin = sumolib.checkBinary("sumo-gui" if sess.use_gui else "sumo")
            conns: Dict[str, Any] = {}
            tls_decisions: Dict[str, Dict[str, Any]] = {a: {} for a in algos}

            try:
                for a in algos:
                    lbl = f"{sess.session_id}_{a}"
                    traci.start(
                        [
                            sumo_bin, "-n", str(net_path), "-r", str(rou),
                            "--seed", str(sess.seed), "--end", str(sess.duration_s),
                            "--no-step-log", "true", "--no-warnings", "true",
                        ],
                        label=lbl,
                    )
                    conns[a] = traci.getConnection(lbl)

                for step in range(sess.duration_s):
                    while sess.paused and not sess.stopped:
                        time.sleep(0.1)
                    if sess.stopped:
                        break

                    for a in algos:
                        conn = conns[a]
                        if a != "fixed":
                            for tid, ex in execs[a].items():
                                st, _ = ex.current_state(step)
                                conn.trafficlight.setRedYellowGreenState(tid, st)
                        conn.simulationStep()
                        if a != "fixed":
                            for tid, ex in execs[a].items():
                                cols[a][tid].step(conn, set(), 1.0)
                                if (step - ex.program.offset_s) % ex.cycle_seconds == ex.cycle_seconds - 1:
                                    snap = cols[a][tid].snapshot(conn, float(ex.cycle_seconds), float(step))
                                    cols[a][tid].reset_interval()
                                    if a == "pl_atc_v3":
                                        plan = ctrls[a][tid].calculate_plan(snap)
                                    else:
                                        links = {
                                            e: NeighborLink("up", tid, e, 200.0, snap.approaches[e].avg_speed_mps.value or 10.0, snap.approaches[e].arrival_rate_vph.value or 0.0, 0.7)
                                            for e in geoms[tid].incoming_edges
                                        }
                                        plan = ctrls[a][tid].calculate_plan(snap, neighbor_links=links)
                                    greens = {p.phase_id: p.green_seconds for p in plan.phases}
                                    ex.update_green_durations({
                                        ex.green_indices[i]: p.green_seconds
                                        for i, p in enumerate(plan.phases) if i < len(ex.green_indices)
                                    })
                                    tls_decisions[a][tid] = {
                                        "greens": greens,
                                        "reason": plan.phases[0].reason if plan.phases else "",
                                        "state": conn.trafficlight.getRedYellowGreenState(tid),
                                        "phase": conn.trafficlight.getPhase(tid),
                                    }
                        for tid in execs[a]:
                            st_now = conn.trafficlight.getRedYellowGreenState(tid)
                            ph_now = conn.trafficlight.getPhase(tid)
                            if tid not in tls_decisions[a]:
                                tls_decisions[a][tid] = {
                                    "greens": {},
                                    "reason": "fixed" if a == "fixed" else "initial",
                                    "state": st_now,
                                    "phase": ph_now,
                                }
                            else:
                                tls_decisions[a][tid]["state"] = st_now
                                tls_decisions[a][tid]["phase"] = ph_now

                    # Stream edge-level 2GIS congestion without individual vehicle markers
                    frame_panels: Dict[str, Any] = {}
                    sim_edges = [e for e in net.getEdges() if not e.isSpecial()]
                    for a in algos:
                        conn = conns[a]
                        vids = conn.vehicle.getIDList()
                        speeds = []
                        waits = []
                        halting = 0
                        for vid in vids[:800]:
                            spd = conn.vehicle.getSpeed(vid)
                            wt = conn.vehicle.getWaitingTime(vid)
                            speeds.append(spd)
                            waits.append(wt)
                            if spd < 0.1:
                                halting += 1

                        edge_states: Dict[str, List[Any]] = {}
                        for e in sim_edges:
                            eid = e.getID()
                            vc = conn.edge.getLastStepVehicleNumber(eid)
                            if vc == 0:
                                continue
                            espd = conn.edge.getLastStepMeanSpeed(eid)
                            ehalt = conn.edge.getLastStepHaltingNumber(eid)
                            ratio = espd / max(1.0, e.getSpeed())
                            if ehalt >= 3 or ratio < 0.10:
                                lvl = 4
                            elif ratio < 0.25:
                                lvl = 3
                            elif ratio < 0.50:
                                lvl = 2
                            elif ratio < 0.75:
                                lvl = 1
                            else:
                                lvl = 0
                            edge_states[eid] = [lvl, round(espd * 3.6, 1), vc, ehalt]

                        frame_panels[a] = {
                            "active_vehicles": len(vids),
                            "completed_trips": conn.simulation.getArrivedNumber(),
                            "avg_speed_mps": round(sum(speeds) / len(speeds), 2) if speeds else 0.0,
                            "mean_wait_s": round(sum(waits) / len(waits), 2) if waits else 0.0,
                            "total_queue": halting,
                            "edges": edge_states,
                            "tls": tls_decisions[a],
                        }

                    sess.latest_frame = {
                        "session_id": sess.session_id,
                        "status": "paused" if sess.paused else "running",
                        "time_s": step,
                        "duration_s": sess.duration_s,
                        "paused": sess.paused,
                        "stopped": sess.stopped,
                        "panels": frame_panels,
                    }
                    if sess.speed_multiplier < 50:
                        time.sleep(max(0.01, 0.2 / max(1.0, sess.speed_multiplier)))
            except Exception as exc:
                sess.latest_frame = {"error": str(exc), "stopped": True}
            finally:
                for conn in conns.values():
                    try:
                        conn.close()
                    except Exception:
                        pass
                sess.stopped = True


manager = SimulationManager()
