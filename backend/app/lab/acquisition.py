"""Deterministic Level 2 acquisition.

The next trial is the next pre-registered discovery attack with no recorded
outcome. Attacks are not invented and are not ranked by sealed metrics.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from backend.app.lab.discovery import load_discovery_space, run_discovery
from backend.app.lab.ledger import DEFAULT_STUDIES_DIR, StudyLedger, StudyLedgerError
from backend.app.lab.memory import DiscoveryArchive, DiscoveryMemoryRow, load_discovery_archive
from backend.app.lab.revision import revise
from backend.app.lab.schemas import Level2Record, StudyNote, StudyOutcome, StudyStatus
from backend.app.lab.study import STUDY_ID

LEVEL2_STUDY_ID = "study_level2_cycle"


class AcquisitionBoundaryError(PermissionError):
    """Raised when a proposed trial leaves the pre-registered discovery space."""


class AcquisitionDecision(BaseModel):
    status: str
    chronic_id: Optional[int] = None
    line_id: Optional[int] = None
    injection_step: Optional[int] = None
    seed: Optional[int] = None
    horizon: Optional[int] = None
    reason: str


def _covers(row: DiscoveryMemoryRow, chronic_id: int, injection_step: int, line_id: int) -> bool:
    return (
        row.chronic_id == chronic_id
        and row.injection_step == injection_step
        and row.line_id == line_id
        and bool(row.classification)
    )


def next_discovery_trial(space, archive: DiscoveryArchive) -> AcquisitionDecision:
    """Walk candidate_lines in file order. Do not rank and do not leave the space."""
    for line_id in space.candidate_lines:
        seen = any(
            _covers(row, space.chronic_id, space.injection_step, int(line_id))
            for row in archive.rows
        )
        if not seen:
            return AcquisitionDecision(
                status="next_trial",
                chronic_id=space.chronic_id,
                line_id=int(line_id),
                injection_step=space.injection_step,
                seed=space.seed,
                horizon=space.horizon,
                reason="Next pre-registered discovery attack whose outcome is absent.",
            )
    return AcquisitionDecision(
        status="nothing_left_to_test",
        reason="Every attack in the pre-registered discovery space already has an outcome.",
    )


def _already_in_study(archive: DiscoveryArchive, study_id: str, decision: AcquisitionDecision) -> bool:
    return any(
        row.study_id == study_id and _covers(row, decision.chronic_id, decision.injection_step, decision.line_id)
        for row in archive.rows
    )


def _write_note(
    studies_dir: Path,
    git_commit: str,
    space,
    archive: DiscoveryArchive,
    decision: AcquisitionDecision,
    revision,
) -> StudyNote:
    if revision.forecast_cap > revision.prior_forecast_cap:
        raise AcquisitionBoundaryError("Level 2 refuses to raise the forecast cap.")
    note_path = studies_dir / LEVEL2_STUDY_ID / "note.json"
    if note_path.exists():
        raise StudyLedgerError(f"Level 2 note already exists at {note_path}.")
    ran_trial = decision.status == "next_trial"
    limitations = [
        "Level 2 read discovery-split search rows, rejected patches, and negative results only.",
        "The sealed directory was not opened, and sealed metrics were not used to rank attacks.",
        "Acquisition walks studies/discovery_space.json in pre-registered order and does not invent attacks.",
        f"Acquisition status is {decision.status}. {decision.reason}",
        f"Revision status is {revision.status}. {revision.reason}",
        f"Forecast cap stays {revision.forecast_cap}. Prior cap was {revision.prior_forecast_cap}.",
        "The planner prompt hash is unchanged."
        if revision.prompt_hash == revision.prior_prompt_hash
        else "A revised prompt would apply only to a new discovery study; the prior prompt hash is retained.",
    ]
    if not ran_trial:
        limitations.append("No extra attack was run.")
    note = StudyNote(
        study_id=LEVEL2_STUDY_ID,
        created_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        git_commit=git_commit,
        discovery_space_id=space.space_id,
        sealed_manifest_hash=archive.sealed_manifest_hash or "",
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
            trial_line_id=decision.line_id if ran_trial else None,
            reason=f"{decision.reason} {revision.reason}",
        ),
        limitations=" ".join(limitations),
    )
    StudyLedger(studies_dir).save_study_note(LEVEL2_STUDY_ID, note)
    return note


def execute_level2_cycle(
    git_commit: str,
    studies_dir: Optional[Path] = None,
    space=None,
    runner=None,
) -> StudyNote:
    """Choose the next discovery trial. Run it only when it is still inside the pre-registered space."""
    studies_dir = Path(studies_dir) if studies_dir is not None else DEFAULT_STUDIES_DIR
    archive = load_discovery_archive(studies_dir)
    space = space or load_discovery_space()
    decision = next_discovery_trial(space, archive)
    revision = revise(archive, forecast_cap=int(space.budgets.get("forecast_budget", 5)))
    if decision.status != "next_trial":
        return _write_note(studies_dir, git_commit, space, archive, decision, revision)
    if decision.line_id not in set(space.candidate_lines):
        raise AcquisitionBoundaryError("Refusing a trial outside the pre-registered discovery space.")
    if decision.chronic_id != space.chronic_id or decision.injection_step != space.injection_step:
        raise AcquisitionBoundaryError("Refusing a trial that changes the pre-registered chronic or injection step.")
    if _already_in_study(archive, STUDY_ID, decision):
        raise AcquisitionBoundaryError("Refusing a trial that was already recorded in study_001.")
    from backend.app.evaluation.runner import ExperimentRunner

    active_runner = runner or ExperimentRunner()
    run_discovery(space, runner=active_runner, line_ids=[int(decision.line_id)])
    return _write_note(studies_dir, git_commit, space, archive, decision, revision)
