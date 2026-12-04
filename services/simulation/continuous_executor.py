"""Continuous per-TLS signal state machine preserving native cycle durations and offsets."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Set, Tuple

import sumolib


@dataclass(frozen=True)
class NativePhase:
    state: str
    duration_s: int
    is_green: bool


@dataclass(frozen=True)
class NativeTLSProgram:
    tls_id: str
    offset_s: int
    phases: Tuple[NativePhase, ...]

    @property
    def cycle_seconds(self) -> int:
        return sum(p.duration_s for p in self.phases)


def extract_native_programs(net_path: Path) -> Dict[str, NativeTLSProgram]:
    """Extract native SUMO signal programs (phases, durations, offset) for every TLS."""
    net = sumolib.net.readNet(str(net_path), withPrograms=True)
    result: Dict[str, NativeTLSProgram] = {}
    for tls in net.getTrafficLights():
        tid = tls.getID()
        programs = tls.getPrograms()
        if not programs:
            continue
        prog = next(iter(programs.values()))
        offset = int(round(float(getattr(prog, "getOffset", lambda: 0.0)())))
        phases = tuple(
            NativePhase(
                state=ph.state,
                duration_s=max(1, int(round(float(ph.duration)))),
                is_green=("G" in ph.state or "g" in ph.state),
            )
            for ph in prog.getPhases()
        )
        result[tid] = NativeTLSProgram(tls_id=tid, offset_s=offset, phases=phases)
    return result


class ContinuousTLSExecutor:
    """Continuous, offset-aware per-TLS executor with no forced 90s cycle or step_idx reset."""

    def __init__(self, program: NativeTLSProgram) -> None:
        self.program = program
        self.green_indices: List[int] = [i for i, p in enumerate(program.phases) if p.is_green]
        self.durations: List[int] = [p.duration_s for p in program.phases]
        self.total_steps = 0

    def update_green_durations(self, new_greens_by_phase_idx: Dict[int, int]) -> None:
        """Update green durations for the next cycle without resetting active timers."""
        for idx, dur in new_greens_by_phase_idx.items():
            if idx in self.green_indices:
                self.durations[idx] = max(1, int(dur))

    @property
    def cycle_seconds(self) -> int:
        return max(1, sum(self.durations))

    def current_state(self, sim_step: int) -> Tuple[str, bool]:
        """Return (SUMO signal state string, is_cycle_boundary) at sim_step."""
        cyc = self.cycle_seconds
        pos = (sim_step - self.program.offset_s) % cyc
        acc = 0
        for idx, dur in enumerate(self.durations):
            if pos < acc + dur:
                self.total_steps += 1
                return (self.program.phases[idx].state, pos == cyc - 1)
            acc += dur
        self.total_steps += 1
        return (self.program.phases[-1].state, True)
