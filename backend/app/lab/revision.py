"""Level 2 revision.

A revision may apply only to a new discovery study. The current archive has no
non-trivial discovery failure, so the decision is no_revision and the forecast
cap is not increased. Sealed losses are not an input.

Hypothesis generation and refinement append new records. They do not edit
historical classifications or study notes, and they do not call the scaffolding
revision engine.
"""

from __future__ import annotations

import json
import hashlib
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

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


class HypothesisRecordError(ValueError):
    """Raised when a hypothesis write would touch a historical study file."""


class HypothesisRefinement(BaseModel):
    """Pattern counts copied into a new record."""

    record_type: str = "hypothesis_refinement"
    append_only: bool = True
    rewrites_historical_classifications: bool = False
    source_study_ids: List[str] = Field(default_factory=list)
    classification_counts: Dict[str, int] = Field(default_factory=dict)
    non_trivial_failure_count: int = 0
    pattern: str


def generate_hypothesis(archive: DiscoveryArchive) -> dict:
    """State one hypothesis from the archive. Do not write it back into old notes."""
    non_trivial = [row for row in archive.rows if row.classification == "non_trivial_failure"]
    if not non_trivial:
        statement = (
            "H1: No recorded discovery attack is a non_trivial_failure under the strict rule. "
            "This is a new hypothesis record. Historical classifications were not edited."
        )
    else:
        statement = (
            f"H1: The archive records {len(non_trivial)} non_trivial_failure row(s). "
            "This is a new hypothesis record. Historical classifications were not edited."
        )
    return {
        "record_type": "hypothesis_generation",
        "hypothesis_id": "H1",
        "statement": statement,
        "source_study_ids": sorted({row.study_id for row in archive.rows}),
        "rewrites_historical_classifications": False,
    }


def refine_hypotheses(archive: DiscoveryArchive) -> HypothesisRefinement:
    """Count failure patterns. Do not rewrite the rows that were read."""
    before = [(row.study_id, row.line_id, row.classification) for row in archive.rows]
    counts: Dict[str, int] = {}
    for row in archive.rows:
        key = row.classification or "unclassified"
        counts[key] = counts.get(key, 0) + 1
    after = [(row.study_id, row.line_id, row.classification) for row in archive.rows]
    if before != after:
        raise RuntimeError("Hypothesis refinement mutated historical classifications.")
    non_trivial = counts.get("non_trivial_failure", 0)
    if non_trivial == 0:
        pattern = (
            "The discovery archive has no non_trivial_failure. "
            "Counts were copied into this new record. Historical classifications were not edited."
        )
    else:
        pattern = (
            "Failure patterns were copied into a new record. "
            "Historical classifications were not edited."
        )
    return HypothesisRefinement(
        source_study_ids=sorted({row.study_id for row in archive.rows}),
        classification_counts=counts,
        non_trivial_failure_count=non_trivial,
        pattern=pattern,
    )


def append_hypothesis_record(path: Path, record: dict) -> None:
    """Append one record. Refuse historical classification files and sealed paths."""
    path = Path(path)
    if path.name in {"search.json", "note.json", "space.json", "scoreboard.json", "manifest.json"}:
        raise HypothesisRecordError(f"Refusing to rewrite historical file {path.name}.")
    if any(part.startswith("study_001") or part.startswith("study_sealed") or part == "sealed" for part in path.parts):
        raise HypothesisRecordError(f"Refusing to write a hypothesis into {path}.")
    current: list = []
    if path.exists():
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(loaded, list):
            raise HypothesisRecordError(f"{path.name} is not an append-only list.")
        current = loaded
    current.append(record)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
