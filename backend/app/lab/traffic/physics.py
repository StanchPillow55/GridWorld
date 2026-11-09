"""Deterministic single-lane traffic corridor.

A queue grows when arrivals exceed the residual capacity. Jam is the failure.
The meter action lowers arrivals. There is no shared reward with the power grid
and no random draw. Seed is recorded by the caller for protocol parity.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


def capacity_at(step: int, injection_step: int, base_capacity: int, residual_capacity: int) -> int:
    if step >= injection_step:
        return residual_capacity
    return base_capacity


def transition(queue: int, capacity: int, inflow: int) -> int:
    """Vehicles that do not fit in this step's capacity stay in the queue."""
    served = min(queue + inflow, capacity)
    return queue + inflow - served


def inflow_for(action: str, base_inflow: int, meter_inflow: int) -> int:
    if action == "meter":
        return meter_inflow
    if action == "noop":
        return base_inflow
    raise ValueError(f"Unknown corridor action {action!r}.")


@dataclass(frozen=True)
class CorridorSpec:
    route_id: int
    disturbance_id: int
    residual_capacity: int
    seed: int
    horizon: int
    injection_step: int
    jam_limit: int
    base_capacity: int
    base_inflow: int
    meter_inflow: int
    initial_queue: int
    forecast_cap: int
    catalog: Tuple[str, ...]
