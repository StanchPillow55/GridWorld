"""One Level 2-style cycle for the traffic domain.

The next trial is the next pre-registered traffic disturbance with no recorded
outcome. The cycle walks studies/traffic/discovery_space.json only. It does not
open either seal and it does not rank trials by sealed metrics.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from backend.app.lab.ledger import DEFAULT_STUDIES_DIR, StudyLedger, StudyLedgerError
from backend.app.lab.schemas import Level2Record, StudyNote, StudyOutcome, StudyStatus
from backend.app.lab.traffic.discovery import (
    DISCOVERY_STUDY_ID,
    DOMAIN,
    TrafficSpace,
    load_traffic_space,
    run_traffic_discovery,
)
from backend.app.lab.traffic.memory import TrafficArchive, TrafficMemoryRow, load_traffic_archive
from backend.app.lab.traffic.revision import revise_traffic

CYCLE_STUDY_ID = "study_level3_traffic_cycle"


class TrafficAcquisitionError(PermissionError):
    """Raised when a proposed trial leaves the pre-registered traffic space."""


class TrafficAcquisition(BaseModel):
    status: str
    route_id: Optional[int] = None
    disturbance_id: Optional[int] = None
    injection_step: Optional[int] = None
    seed: Optional[int] = None
    horizon: Optional[int] = None
    reason: str


def _covers(row: TrafficMemoryRow, space: TrafficSpace, disturbance_id: int) -> bool:
    return (
        row.route_id == space.route_id
        and row.injection_step == space.injection_step
        and row.disturbance_id == disturbance_id
        and bool(row.classification)
    )


def next_traffic_trial(space: TrafficSpace, archive: TrafficArchive) -> TrafficAcquisition:
    for item in space.disturbances:
        seen = any(_covers(row, space, item.disturbance_id) for row in archive.rows)
        if not seen:
            return TrafficAcquisition(
                status="next_trial",
                route_id=space.route_id,
                disturbance_id=item.disturbance_id,
                injection_step=space.injection_step,
                seed=space.seed,
                horizon=space.horizon,
                reason="Next pre-registered traffic disturbance whose outcome is absent.",
            )
    return TrafficAcquisition(
        status="nothing_left_to_test",
        reason="Every disturbance in the pre-registered traffic discovery space already has an outcome.",
    )


def _write_cycle_note(
    studies_dir: Path,
    git_commit: str,
    space: TrafficSpace,
    archive: TrafficArchive,
    decision: TrafficAcquisition,
    revision,
) -> StudyNote:
    if revision.forecast_cap > revision.prior_forecast_cap:
        raise TrafficAcquisitionError("The traffic cycle refuses to raise the forecast cap.")
    note_path = studies_dir / CYCLE_STUDY_ID / "note.json"
    if note_path.exists():
        raise StudyLedgerError(f"Traffic cycle note already exists at {note_path}.")
    ran_trial = decision.status == "next_trial"
    limitations = [
        "The traffic cycle read traffic discovery rows only.",
        "It did not open the grid seal or the traffic seal, and sealed metrics were not used to rank disturbances.",
        "Acquisition walks studies/traffic/discovery_space.json in pre-registered order and does not invent disturbances.",
        "It does not walk the grid discovery space and it does not change the grid planner forecast cap of 5.",
        "When a trial is run, level2.trial_line_id is the traffic disturbance id, not a grid line.",
        f"Acquisition status is {decision.status}. {decision.reason}",
        f"Revision status is {revision.status}. {revision.reason}",
        f"The traffic forecast cap stays {revision.forecast_cap}. Prior cap was {revision.prior_forecast_cap}.",
        "The corridor policy hash is unchanged."
        if revision.prompt_hash == revision.prior_prompt_hash
        else "A revised corridor policy would apply only to a new traffic study; the prior hash is retained.",
    ]
    if not ran_trial:
        limitations.append("No extra disturbance was run.")
    note = StudyNote(
        study_id=CYCLE_STUDY_ID,
        domain=DOMAIN,
        created_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        git_commit=git_commit,
        discovery_space_id=space.space_id,
        sealed_manifest_hash=archive.sealed_manifest_hash or space.sealed_manifest_hash,
        status=StudyStatus.COMPLETED,
        outcome=StudyOutcome.NOTHING_LEFT_TO_TEST if not ran_trial else None,
        scoreboard=[],
        sealed_table=[],
        level2=Level2Record(
            acquisition=decision.status,
            revision=revision.status,
            forecast_cap=revision.forecast_cap,
            prior_forecast_cap=revision.prior_forecast_cap,
            prompt_hash=revision.prompt_hash,
            prior_prompt_hash=revision.prior_prompt_hash,
            trial_line_id=decision.disturbance_id if ran_trial else None,
            reason=f"{decision.reason} {revision.reason}",
        ),
        limitations=" ".join(limitations),
    )
    StudyLedger(studies_dir).save_study_note(CYCLE_STUDY_ID, note)
    return note


def execute_traffic_cycle(
    git_commit: str,
    studies_dir: Optional[Path] = None,
    space: Optional[TrafficSpace] = None,
) -> StudyNote:
    """Choose the next traffic disturbance. Run it only inside the pre-registered space."""
    if not git_commit:
        raise TrafficAcquisitionError("A cycle note requires the code commit SHA.")
    studies_dir = Path(studies_dir) if studies_dir is not None else DEFAULT_STUDIES_DIR
    archive = load_traffic_archive(studies_dir)
    space = space or load_traffic_space()
    decision = next_traffic_trial(space, archive)
    revision = revise_traffic(archive, forecast_cap=int(space.budgets.get("forecast_budget", 3)))
    if decision.status != "next_trial":
        return _write_cycle_note(studies_dir, git_commit, space, archive, decision, revision)
    known = {item.disturbance_id for item in space.disturbances}
    if decision.disturbance_id not in known:
        raise TrafficAcquisitionError("Refusing a disturbance outside the pre-registered traffic space.")
    if decision.route_id != space.route_id or decision.injection_step != space.injection_step:
        raise TrafficAcquisitionError("Refusing a trial that changes the pre-registered route or injection step.")
    if any(row.study_id == DISCOVERY_STUDY_ID and _covers(row, space, int(decision.disturbance_id)) for row in archive.rows):
        raise TrafficAcquisitionError("Refusing a disturbance that was already recorded in the traffic discovery study.")
    run_traffic_discovery(space, disturbance_ids=[int(decision.disturbance_id)])
    return _write_cycle_note(studies_dir, git_commit, space, archive, decision, revision)
