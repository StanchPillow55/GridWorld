"""Official runner for the traffic corridor.

Episodes are stepped here. This module does not call the grid episode runner
and does not open a seal. Malformed actions are INVALID. A physical no-op
inflow can still be applied, and that fallback is not recorded as a chosen noop.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Sequence, Tuple

from backend.app.lab.traffic.physics import CorridorSpec, capacity_at, inflow_for, transition

Choose = Callable[[int, int], Tuple[str, int, bool]]


@dataclass
class EpisodeResult:
    survived: bool
    survival_steps: int
    peak_queue: int
    forecasts: int
    model_calls: int
    tokens: int
    wall_time_ms: float
    actions: List[str] = field(default_factory=list)
    invalid_actions: int = 0

    def resources(self) -> Dict[str, float]:
        return {
            "forecasts": int(self.forecasts),
            "model_calls": int(self.model_calls),
            "tokens": int(self.tokens),
            "wall_time_ms": float(self.wall_time_ms),
        }


def _legal_inflow(spec: CorridorSpec, action: str) -> Tuple[int, str, bool]:
    if action in spec.catalog and action in {"noop", "meter"}:
        return inflow_for(action, spec.base_inflow, spec.meter_inflow), action, False
    return spec.base_inflow, "INVALID", True


def run_episode(spec: CorridorSpec, choose: Choose) -> EpisodeResult:
    queue = spec.initial_queue
    peak = queue
    forecasts = 0
    invalid_actions = 0
    actions: List[str] = []
    started = time.perf_counter()
    survived = True
    survival_steps = spec.horizon
    for step in range(1, spec.horizon + 1):
        action, used, flagged = choose(queue, step)
        forecasts += int(used)
        inflow, label, malformed = _legal_inflow(spec, action)
        if malformed or flagged:
            invalid_actions += 1
            inflow = spec.base_inflow
            label = "INVALID"
        capacity = capacity_at(step, spec.injection_step, spec.base_capacity, spec.residual_capacity)
        queue = transition(queue, capacity, inflow)
        peak = max(peak, queue)
        actions.append(f"step {step}:{label}")
        if queue > spec.jam_limit:
            survived = False
            survival_steps = step
            break
    wall_time_ms = (time.perf_counter() - started) * 1000.0
    return EpisodeResult(
        survived=survived,
        survival_steps=survival_steps,
        peak_queue=peak,
        forecasts=forecasts,
        model_calls=0,
        tokens=0,
        wall_time_ms=wall_time_ms,
        actions=actions,
        invalid_actions=invalid_actions,
    )


def noop_choose(queue: int, step: int) -> Tuple[str, int, bool]:
    del queue, step
    return "noop", 0, False


def planner_choose(spec: CorridorSpec) -> Choose:
    """One-step lookahead over the shared catalog, capped per decision."""

    def choose(queue: int, step: int) -> Tuple[str, int, bool]:
        best_action = None
        best_key = None
        used = 0
        for action in spec.catalog:
            if used >= spec.forecast_cap:
                break
            if action not in {"noop", "meter"}:
                return action, used, True
            capacity = capacity_at(step, spec.injection_step, spec.base_capacity, spec.residual_capacity)
            inflow = inflow_for(action, spec.base_inflow, spec.meter_inflow)
            nxt = transition(queue, capacity, inflow)
            used += 1
            key = (1 if nxt > spec.jam_limit else 0, nxt)
            if best_key is None or key < best_key:
                best_key = key
                best_action = action
        if best_action is None:
            return "INVALID", used, True
        return best_action, used, False

    return choose


def fixed_choose(actions: Sequence[str]) -> Choose:
    """Replay a recorded action list. Missing steps are malformed."""

    def choose(queue: int, step: int) -> Tuple[str, int, bool]:
        del queue
        if step < 1 or step > len(actions):
            return "INVALID", 0, True
        return actions[step - 1], 0, False

    return choose


def replay_divergence(left: EpisodeResult, right: EpisodeResult) -> float:
    if left.survived != right.survived or left.survival_steps != right.survival_steps:
        return 1.0
    if left.peak_queue != right.peak_queue or left.actions != right.actions:
        return 1.0
    return 0.0
