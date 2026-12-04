"""Automatic extraction of IntersectionGeometry per TLS from SUMO .net.xml via sumolib."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

import sumolib

CONTROLLER_DIR = Path(__file__).resolve().parents[2] / "controller"
if str(CONTROLLER_DIR) not in sys.path:
    sys.path.insert(0, str(CONTROLLER_DIR))

from pl_atc.models import IntersectionGeometry, LaneGeometry, PhaseDefinition  # noqa: E402


def extract_network_geometries(
    net_path: Path,
    default_saturation_flow_vph: float = 1800.0,
) -> Dict[str, IntersectionGeometry]:
    """Extract an independent IntersectionGeometry for every traffic light in a SUMO network."""
    net = sumolib.net.readNet(str(net_path), withPrograms=True)
    geometries: Dict[str, IntersectionGeometry] = {}

    for tls in net.getTrafficLights():
        tls_id = tls.getID()
        connections = tls.getConnections()

        incoming_edges_set: Set[str] = set()
        outgoing_edges_set: Set[str] = set()
        downstream_map: Dict[str, Set[str]] = {}
        lane_movements: Dict[str, Set[str]] = {}

        for in_lane, out_lane, _link_idx in connections:
            in_edge = in_lane.getEdge().getID()
            out_edge = out_lane.getEdge().getID()
            incoming_edges_set.add(in_edge)
            outgoing_edges_set.add(out_edge)
            downstream_map.setdefault(in_edge, set()).add(out_edge)
            conn_obj = in_lane.getConnection(out_lane)
            direction = conn_obj.getDirection() if conn_obj is not None else "s"
            lane_movements.setdefault(in_lane.getID(), set()).add(direction)

        incoming_edges = tuple(sorted(incoming_edges_set))
        outgoing_edges = tuple(sorted(outgoing_edges_set))

        lanes: List[LaneGeometry] = []
        for edge_id in incoming_edges:
            edge = net.getEdge(edge_id)
            for lane in edge.getLanes():
                lid = lane.getID()
                moves = tuple(sorted(lane_movements.get(lid, {"s"})))
                lanes.append(
                    LaneGeometry(
                        lane_id=lid,
                        edge_id=edge_id,
                        length_m=float(lane.getLength()),
                        speed_limit_mps=float(lane.getSpeed()),
                        saturation_flow_vph=default_saturation_flow_vph,
                        allowed_movements=moves,
                        is_shared=len(moves) > 1,
                    )
                )

        # Build green phases from TLS program (excluding all-yellow/all-red clearance phases)
        programs = tls.getPrograms()
        phases: List[PhaseDefinition] = []
        if programs:
            prog = next(iter(programs.values()))
            for idx, ph in enumerate(prog.getPhases()):
                state = ph.state
                if "G" in state or "g" in state:
                    served_edges: Set[str] = set()
                    for in_lane, _out_lane, link_idx in connections:
                        if link_idx < len(state) and state[link_idx] in ("G", "g"):
                            served_edges.add(in_lane.getEdge().getID())
                    if served_edges:
                        phases.append(
                            PhaseDefinition(
                                phase_id=f"{tls_id}_p{idx}",
                                approaches=tuple(sorted(served_edges)),
                            )
                        )

        # Fallback: one phase per incoming edge if program has no green phases
        if not phases:
            phases = [PhaseDefinition(phase_id=f"{tls_id}_p{i}", approaches=(e,)) for i, e in enumerate(incoming_edges)]

        # Conflict pairs: edges that never appear together in the same green phase
        co_occurring: Dict[str, Set[str]] = {e: set() for e in incoming_edges}
        for p in phases:
            for e1 in p.approaches:
                for e2 in p.approaches:
                    if e1 != e2:
                        co_occurring[e1].add(e2)

        conflicts: List[Tuple[str, str]] = []
        for i, e1 in enumerate(incoming_edges):
            for e2 in incoming_edges[i + 1 :]:
                if e2 not in co_occurring[e1]:
                    conflicts.append((e1, e2))

        # Neighboring TLS: TLS controlling any outgoing edge's target node
        neighbors: Set[str] = set()
        for out_eid in outgoing_edges:
            to_node = net.getEdge(out_eid).getToNode()
            if to_node is not None and to_node.getType() == "traffic_light":
                nid = to_node.getID()
                if nid != tls_id:
                    neighbors.add(nid)

        geometries[tls_id] = IntersectionGeometry(
            intersection_id=tls_id,
            tls_id=tls_id,
            incoming_edges=incoming_edges,
            outgoing_edges=outgoing_edges,
            lanes=tuple(lanes),
            phases=tuple(phases),
            conflicts=tuple(conflicts),
            neighbors=tuple(sorted(neighbors)),
            downstream_map={k: tuple(sorted(v)) for k, v in downstream_map.items()},
        )

    return geometries
