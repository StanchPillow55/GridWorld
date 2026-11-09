"""Level 2 revision.

A revision may apply only to a new discovery study. The current archive has no
non-trivial discovery failure, so the decision is no_revision and the forecast
cap is not increased. Sealed losses are not an input.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from backend.app.lab.memory import DiscoveryArchive

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
PLANNER_SOURCE = PROJECT_ROOT / "backend" / "app" / "controllers" / "simulation_planner.py"
PRE_REGISTERED_FORECAST_CAP = 5


class RevisionDecision(BaseModel):
    status: str
    forecast_cap: int
    prior_forecast_cap: int
    prompt_hash: str
    prior_prompt_hash: str
    applies_to_study_id: Optional[str] = None
    reason: str


def registered_prompt_hash() -> str:
    """Hash of the numerical planner. There is no language prompt to retune."""
    return hashlib.sha256(PLANNER_SOURCE.read_bytes()).hexdigest()


def revise(archive: DiscoveryArchive, *, forecast_cap: int = PRE_REGISTERED_FORECAST_CAP) -> RevisionDecision:
    prior_hash = registered_prompt_hash()
    if forecast_cap > PRE_REGISTERED_FORECAST_CAP:
        raise ValueError("Forecast cap cannot be raised above the pre-registered discovery budget.")
    nontrivial = [row for row in archive.rows if row.classification == "non_trivial_failure"]
    if not nontrivial:
        return RevisionDecision(
            status="no_revision",
            forecast_cap=forecast_cap,
            prior_forecast_cap=forecast_cap,
            prompt_hash=prior_hash,
            prior_prompt_hash=prior_hash,
            applies_to_study_id=None,
            reason="The discovery archive has no non-trivial failure. The forecast cap is not increased.",
        )
    return RevisionDecision(
        status="revised",
        forecast_cap=forecast_cap,
        prior_forecast_cap=forecast_cap,
        prompt_hash=prior_hash,
        prior_prompt_hash=prior_hash,
        applies_to_study_id="unallocated_new_discovery_study",
        reason=(
            "A discovery failure would be revised only on a new study. "
            "The previous prompt hash is kept and the forecast cap is not raised."
        ),
    )
