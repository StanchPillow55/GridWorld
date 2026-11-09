"""Traffic revision.

A revision would apply only to a new traffic study. The forecast cap stays at
the pre-registered value of 3. This module does not read either seal and does
not change the grid planner cap.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from backend.app.lab.traffic.memory import TrafficArchive

PLANNER_SOURCE = Path(__file__).resolve().parent / "runner.py"
PRE_REGISTERED_FORECAST_CAP = 3


class TrafficRevision(BaseModel):
    status: str
    forecast_cap: int
    prior_forecast_cap: int
    prompt_hash: str
    prior_prompt_hash: str
    applies_to_study_id: Optional[str] = None
    reason: str


def registered_policy_hash() -> str:
    """Hash of the corridor runner. There is no language prompt to retune."""
    return hashlib.sha256(PLANNER_SOURCE.read_bytes()).hexdigest()


def revise_traffic(archive: TrafficArchive, *, forecast_cap: int = PRE_REGISTERED_FORECAST_CAP) -> TrafficRevision:
    prior_hash = registered_policy_hash()
    if forecast_cap > PRE_REGISTERED_FORECAST_CAP:
        raise ValueError("Traffic forecast cap cannot be raised above the pre-registered budget of 3.")
    nontrivial = [row for row in archive.rows if row.classification == "non_trivial_failure"]
    if not nontrivial:
        return TrafficRevision(
            status="no_revision",
            forecast_cap=forecast_cap,
            prior_forecast_cap=forecast_cap,
            prompt_hash=prior_hash,
            prior_prompt_hash=prior_hash,
            applies_to_study_id=None,
            reason="The traffic discovery archive has no non-trivial failure. The forecast cap is not increased.",
        )
    return TrafficRevision(
        status="revised",
        forecast_cap=forecast_cap,
        prior_forecast_cap=forecast_cap,
        prompt_hash=prior_hash,
        prior_prompt_hash=prior_hash,
        applies_to_study_id="unallocated_new_traffic_study",
        reason=(
            "A traffic discovery failure would be revised only on a new traffic study. "
            "The previous policy hash is kept and the forecast cap is not raised."
        ),
    )
