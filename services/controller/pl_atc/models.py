"""Typed data models for static road geometry and dynamic traffic state."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple


class DataProvenance(str, Enum):
    MEASURED = "measured"
    ESTIMATED = "estimated"
    SIMULATED = "simulated"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class MeasurementValue:
    """A single traffic measurement with explicit provenance."""

    value: Optional[float]
    provenance: DataProvenance = DataProvenance.SIMULATED
    unit: str = ""


@dataclass(frozen=True)
class LaneGeometry:
    """Static geometry of a single lane."""

    lane_id: str
    edge_id: str
    length_m: float
    speed_limit_mps: float = 13.89
    saturation_flow_vph: float = 1800.0
    allowed_movements: Tuple[str, ...] = ("straight",)
    is_shared: bool = False


@dataclass(frozen=True)
class PhaseDefinition:
    """Signal phase serving a set of non-conflicting movements/approaches."""

    phase_id: str
    approaches: Tuple[str, ...]
    movements: Tuple[str, ...] = ()


@dataclass(frozen=True)
class IntersectionGeometry:
    """Static road geometry for an arbitrary intersection."""

    intersection_id: str
    tls_id: str
    incoming_edges: Tuple[str, ...]
    outgoing_edges: Tuple[str, ...]
    lanes: Tuple[LaneGeometry, ...]
    phases: Tuple[PhaseDefinition, ...]
    conflicts: Tuple[Tuple[str, str], ...] = ()
    neighbors: Tuple[str, ...] = ()
    downstream_map: Dict[str, Tuple[str, ...]] = field(default_factory=dict)

    def lanes_for_edge(self, edge_id: str) -> List[LaneGeometry]:
        return [lane for lane in self.lanes if lane.edge_id == edge_id]


@dataclass(frozen=True)
class ApproachDynamicState:
    """Dynamic traffic state for a single incoming edge/approach."""

    edge_id: str
    vehicle_count: MeasurementValue
    queue_length_veh: MeasurementValue
    occupancy_ratio: MeasurementValue = field(
        default_factory=lambda: MeasurementValue(None, DataProvenance.UNAVAILABLE, "ratio")
    )
    avg_speed_mps: MeasurementValue = field(
        default_factory=lambda: MeasurementValue(None, DataProvenance.UNAVAILABLE, "m/s")
    )
    avg_wait_s: MeasurementValue = field(
        default_factory=lambda: MeasurementValue(None, DataProvenance.UNAVAILABLE, "s")
    )
    max_wait_s: MeasurementValue = field(
        default_factory=lambda: MeasurementValue(None, DataProvenance.UNAVAILABLE, "s")
    )
    arrival_rate_vph: MeasurementValue = field(
        default_factory=lambda: MeasurementValue(None, DataProvenance.UNAVAILABLE, "veh/h")
    )
    departure_rate_vph: MeasurementValue = field(
        default_factory=lambda: MeasurementValue(None, DataProvenance.UNAVAILABLE, "veh/h")
    )
    red_duration_s: float = 0.0
    downstream_occupancy_ratio: MeasurementValue = field(
        default_factory=lambda: MeasurementValue(None, DataProvenance.UNAVAILABLE, "ratio")
    )
    downstream_remaining_storage_veh: MeasurementValue = field(
        default_factory=lambda: MeasurementValue(None, DataProvenance.UNAVAILABLE, "veh")
    )
    turning_ratios: Dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class DynamicTrafficState:
    """Snapshot of dynamic traffic state for an intersection."""

    intersection_id: str
    interval_seconds: float
    timestamp_s: Optional[float]
    approaches: Dict[str, ApproachDynamicState]
    data_source: DataProvenance = DataProvenance.SIMULATED


@dataclass(frozen=True)
class PhaseExplanation:
    """Structured explanation of why a phase received its green duration."""

    phase_id: str
    green_seconds: int
    raw_pressure: float
    effective_pressure: float
    queue_term: float
    demand_term: float
    wait_term: float
    speed_term: float
    downstream_penalty: float
    blocked_downstream: bool
    starvation_override: bool
    reason: str


@dataclass(frozen=True)
class SignalPlanResult:
    """Complete output of PL-ATC for one cycle."""

    intersection_id: str
    variant: str
    mode: str
    cycle_seconds: int
    yellow_seconds: int
    all_red_seconds: int
    phases: Tuple[PhaseExplanation, ...]
    fallback_reason: Optional[str] = None
