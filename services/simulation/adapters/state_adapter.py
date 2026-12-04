"""Real-time TraCI traffic state collector without double-counting."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Set

CONTROLLER_DIR = Path(__file__).resolve().parents[2] / "controller"
if str(CONTROLLER_DIR) not in sys.path:
    sys.path.insert(0, str(CONTROLLER_DIR))

from pl_atc.models import (  # noqa: E402
    ApproachDynamicState,
    DataProvenance,
    DynamicTrafficState,
    IntersectionGeometry,
    MeasurementValue,
)


class TraCIStateCollector:
    """Collects per-TLS dynamic traffic state from TraCI over a control interval."""

    def __init__(self, geometry: IntersectionGeometry) -> None:
        self.geometry = geometry
        self._seen_vehicles: Dict[str, Set[str]] = {e: set() for e in geometry.incoming_edges}
        self._red_duration: Dict[str, float] = {e: 0.0 for e in geometry.incoming_edges}

    def reset_interval(self) -> None:
        for s in self._seen_vehicles.values():
            s.clear()

    def step(self, conn, active_green_edges: Set[str], dt: float = 1.0) -> None:
        """Record one simulation step: unique arrivals per edge and red durations."""
        for edge_id in self.geometry.incoming_edges:
            vids = conn.edge.getLastStepVehicleIDs(edge_id)
            self._seen_vehicles[edge_id].update(vids)
            if edge_id in active_green_edges:
                self._red_duration[edge_id] = 0.0
            else:
                self._red_duration[edge_id] += dt

    def snapshot(self, conn, interval_seconds: float, sim_time_s: float) -> DynamicTrafficState:
        """Build a DynamicTrafficState snapshot at the end of an interval."""
        approaches: Dict[str, ApproachDynamicState] = {}

        for edge_id in self.geometry.incoming_edges:
            veh_count = float(len(self._seen_vehicles[edge_id]))
            halting = float(conn.edge.getLastStepHaltingNumber(edge_id))
            avg_speed = float(conn.edge.getLastStepMeanSpeed(edge_id))
            occ_pct = float(conn.edge.getLastStepOccupancy(edge_id)) / 100.0
            wait_s = float(conn.edge.getWaitingTime(edge_id))
            n_cur = max(1, conn.edge.getLastStepVehicleNumber(edge_id))
            avg_wait = wait_s / n_cur

            ds_edges = self.geometry.downstream_map.get(edge_id, ())
            if ds_edges:
                ds_occ = max(float(conn.edge.getLastStepOccupancy(de)) / 100.0 for de in ds_edges)
                ds_prov = DataProvenance.SIMULATED
            else:
                ds_occ = 0.0
                ds_prov = DataProvenance.UNAVAILABLE

            arr_vph = veh_count * (3600.0 / max(1.0, interval_seconds))

            approaches[edge_id] = ApproachDynamicState(
                edge_id=edge_id,
                vehicle_count=MeasurementValue(veh_count, DataProvenance.SIMULATED, "veh"),
                queue_length_veh=MeasurementValue(halting, DataProvenance.SIMULATED, "veh"),
                occupancy_ratio=MeasurementValue(occ_pct, DataProvenance.SIMULATED, "ratio"),
                avg_speed_mps=MeasurementValue(avg_speed, DataProvenance.SIMULATED, "m/s"),
                avg_wait_s=MeasurementValue(avg_wait, DataProvenance.SIMULATED, "s"),
                arrival_rate_vph=MeasurementValue(arr_vph, DataProvenance.SIMULATED, "veh/h"),
                red_duration_s=self._red_duration[edge_id],
                downstream_occupancy_ratio=MeasurementValue(ds_occ, ds_prov, "ratio"),
            )

        return DynamicTrafficState(
            intersection_id=self.geometry.intersection_id,
            interval_seconds=interval_seconds,
            timestamp_s=sim_time_s,
            approaches=approaches,
            data_source=DataProvenance.SIMULATED,
        )
