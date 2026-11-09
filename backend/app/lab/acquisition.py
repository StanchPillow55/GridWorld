"""Deterministic Level 2 acquisition.

The recorded Level 2 cycle walks pre-registered attacks in file order. Section 6
ranks the same discovery-space attacks by Beta posterior variance. The prior is
declared below, before any archive is read. Attacks are not invented, and sealed
metrics are not a ranking input.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel

from backend.app.lab.discovery import (
    DEFAULT_DISCOVERY_SPACE,
    PUBLISHED_SEALED_CHRONICS,
    load_discovery_space,
    run_discovery,
)
from backend.app.lab.ledger import DEFAULT_STUDIES_DIR, StudyLedger, StudyLedgerError
from backend.app.lab.memory import (
    DiscoveryArchive,
    DiscoveryMemoryRow,
    learn_domain_heuristics,
    load_discovery_archive,
)
from backend.app.lab.revision import (
    PRE_REGISTERED_FORECAST_CAP,
    append_hypothesis_record,
    generate_hypothesis,
    refine_hypotheses,
    revise,
)
from backend.app.lab.schemas import Level2Record, ResourceFourVector, StudyNote, StudyOutcome, StudyStatus
from backend.app.lab.study import STUDY_ID

LEVEL2_STUDY_ID = "study_level2_cycle"
SECTION6_STUDY_ID = "study_level2_section6"
INTERNAL_REVIEW = "4583b7a0c558de2c47b3c151097d5eb57c8ca2c4"

# Declared before any study archive is read. Every pre-registered attack starts
# from this conjugate prior. Counts from the archive are added later, per attack.
PRIOR_ALPHA = 1.0
PRIOR_BETA = 1.0
EPISTEMIC_UNCERTAINTY = "beta_posterior_variance"
VARIANCE_FORMULA = "alpha*beta/((alpha+beta)^2*(alpha+beta+1))"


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
    epistemic_uncertainty: Optional[float] = None
    uncertainty_name: Optional[str] = None
    prior_alpha: Optional[float] = None
    prior_beta: Optional[float] = None
    experiment_ran: bool = False


class AttackBelief(BaseModel):
    """Beta posterior for one pre-registered attack after conditioning."""

    chronic_id: int
    line_id: int
    injection_step: int
    alpha: float
    beta: float
    variance: float
    observations: int
    successes: int
    failures: int
    prior_alpha: float = PRIOR_ALPHA
    prior_beta: float = PRIOR_BETA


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


def beta_posterior_variance(alpha: float, beta: float) -> float:
    """Epistemic uncertainty: variance of a Beta(alpha, beta) posterior."""
    total = alpha + beta
    return (alpha * beta) / (total * total * (total + 1.0))


def _forbidden_pool_path(path: Path) -> bool:
    parts = path.parts
    if "sealed" in parts or any(part.startswith("study_sealed") for part in parts):
        return True
    if path.name == "development_space_expansion.md":
        return True
    return False


def _is_traffic_row(row: DiscoveryMemoryRow) -> bool:
    return "traffic" in row.study_id


def rank_attacks(space, archive: DiscoveryArchive) -> List[AttackBelief]:
    """Posterior per pre-registered attack. The pool is space.candidate_lines only."""
    if space.domain != "grid2op.l2rpn_case14_sandbox":
        raise AcquisitionBoundaryError("Acquisition stays on the grid discovery space.")
    if int(space.chronic_id) in PUBLISHED_SEALED_CHRONICS:
        raise AcquisitionBoundaryError("Refusing to rank attacks on a sealed chronic.")
    beliefs: List[AttackBelief] = []
    for line_id in space.candidate_lines:
        matched = [
            row for row in archive.rows
            if not _is_traffic_row(row)
            and _covers(row, space.chronic_id, space.injection_step, int(line_id))
        ]
        successes = sum(row.classification == "non_trivial_failure" for row in matched)
        failures = len(matched) - successes
        alpha = PRIOR_ALPHA + successes
        beta = PRIOR_BETA + failures
        beliefs.append(AttackBelief(
            chronic_id=space.chronic_id,
            line_id=int(line_id),
            injection_step=space.injection_step,
            alpha=alpha,
            beta=beta,
            variance=beta_posterior_variance(alpha, beta),
            observations=len(matched),
            successes=successes,
            failures=failures,
            prior_alpha=PRIOR_ALPHA,
            prior_beta=PRIOR_BETA,
        ))
    return beliefs


def select_by_uncertainty(space, archive: DiscoveryArchive) -> AcquisitionDecision:
    """Pick the untested attack with the highest posterior variance.

    Ties break to the lowest line id. Sealed chronics and traffic rows are not
    candidates. This function does not run an episode.
    """
    beliefs = rank_attacks(space, archive)
    untested = [item for item in beliefs if item.observations == 0]
    if not untested:
        return AcquisitionDecision(
            status="nothing_left_to_test",
            uncertainty_name=EPISTEMIC_UNCERTAINTY,
            prior_alpha=PRIOR_ALPHA,
            prior_beta=PRIOR_BETA,
            experiment_ran=False,
            reason=(
                "Every attack in the pre-registered discovery space already has an outcome. "
                f"Epistemic uncertainty is {EPISTEMIC_UNCERTAINTY}. "
                f"The prior is Beta({PRIOR_ALPHA:g}, {PRIOR_BETA:g}). "
                "No experiment was run."
            ),
        )
    peak = max(item.variance for item in untested)
    tied = [item for item in untested if item.variance == peak]
    chosen = min(tied, key=lambda item: item.line_id)
    if chosen.line_id not in set(space.candidate_lines):
        raise AcquisitionBoundaryError("Refusing a recommendation outside the discovery space.")
    if chosen.chronic_id in PUBLISHED_SEALED_CHRONICS:
        raise AcquisitionBoundaryError("Refusing a sealed chronic as a live recommendation.")
    return AcquisitionDecision(
        status="next_trial",
        chronic_id=chosen.chronic_id,
        line_id=chosen.line_id,
        injection_step=chosen.injection_step,
        seed=space.seed,
        horizon=space.horizon,
        epistemic_uncertainty=chosen.variance,
        uncertainty_name=EPISTEMIC_UNCERTAINTY,
        prior_alpha=PRIOR_ALPHA,
        prior_beta=PRIOR_BETA,
        experiment_ran=False,
        reason=(
            f"Highest {EPISTEMIC_UNCERTAINTY} among pre-registered attacks with no recorded outcome. "
            f"Variance {chosen.variance:.12f}. Tie-break is the lowest line id. "
            "No experiment was run."
        ),
    )


def load_acquisition_pool(path: Path):
    """Load a discovery pool. Sealed paths and the expansion proposal are refused."""
    path = Path(path)
    if _forbidden_pool_path(path):
        raise AcquisitionBoundaryError(f"Refusing to rank from {path}.")
    if path.name != "discovery_space.json":
        raise AcquisitionBoundaryError("The acquisition pool is studies/discovery_space.json only.")
    return load_discovery_space(path)


def operational_acquisition(studies_dir: Optional[Path] = None) -> AcquisitionDecision:
    """Rank the live discovery space. Do not run an episode and do not write a note."""
    if studies_dir is not None and _forbidden_pool_path(Path(studies_dir)):
        raise AcquisitionBoundaryError(f"Refusing to rank from {studies_dir}.")
    space = load_acquisition_pool(DEFAULT_DISCOVERY_SPACE)
    archive = load_discovery_archive(studies_dir)
    return select_by_uncertainty(space, archive)


def _write_section6_note(studies_dir: Path, git_commit: str, space, archive, decision, revision, memory) -> StudyNote:
    if revision.forecast_cap > PRE_REGISTERED_FORECAST_CAP or revision.forecast_cap != revision.prior_forecast_cap:
        raise AcquisitionBoundaryError("Level 2 refuses to raise the forecast cap.")
    note_path = studies_dir / SECTION6_STUDY_ID / "note.json"
    if note_path.exists():
        raise StudyLedgerError(f"Section 6 note already exists at {note_path}.")
    limitations = [
        "Section 6 ranks studies/discovery_space.json by epistemic uncertainty.",
        f"The prior is Beta({PRIOR_ALPHA:g}, {PRIOR_BETA:g}) on the probability that a pre-registered attack is a non_trivial_failure. It is declared before conditioning on the archive.",
        f"Epistemic uncertainty is {EPISTEMIC_UNCERTAINTY}, {VARIANCE_FORMULA}. The tie-break is the lowest line id.",
        "The sealed directory, the traffic seal, and the sealed study were not opened to rank or revise.",
        f"Acquisition status is {decision.status}. {decision.reason}",
        f"Revision status is {revision.status}. {revision.reason}",
        f"Forecast cap stays {revision.forecast_cap}. Prior cap was {revision.prior_forecast_cap}.",
        "Status of live adaptive discovery: not demonstrated.",
        "Unit tests of the acquisition rule are not an operational discovery capability.",
        f"The internal review at {INTERNAL_REVIEW} is not independent validation.",
        memory.statement,
        "No experiment was run. No attack was invented.",
        "Forecasts, model calls, tokens, and wall time are four separate numbers: forecasts=0, model_calls=0, tokens=0, wall_time_ms=0.0. They are not summed.",
        "Hypothesis generation and refinement appended new records. Historical classifications and study notes were not edited.",
    ]
    note = StudyNote(
        study_id=SECTION6_STUDY_ID,
        created_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        git_commit=git_commit,
        discovery_space_id=space.space_id,
        sealed_manifest_hash=archive.sealed_manifest_hash or "",
        status=StudyStatus.COMPLETED,
        outcome=StudyOutcome.NOTHING_LEFT_TO_TEST,
        scoreboard=[],
        sealed_table=[],
        level2=Level2Record(
            acquisition=decision.status,
            revision=revision.status,
            forecast_cap=revision.forecast_cap,
            prior_forecast_cap=revision.prior_forecast_cap,
            prompt_hash=revision.prompt_hash,
            prior_prompt_hash=revision.prior_prompt_hash,
            trial_line_id=None,
            reason=f"{decision.reason} {revision.reason}",
            prior=f"Beta({PRIOR_ALPHA:g}, {PRIOR_BETA:g}) declared before conditioning",
            epistemic_uncertainty=EPISTEMIC_UNCERTAINTY,
            memory="empty" if memory.empty else "stored",
            resources=ResourceFourVector(forecasts=0, model_calls=0, tokens=0, wall_time_ms=0.0),
            live_adaptive_discovery="not_demonstrated",
        ),
        limitations=" ".join(limitations),
    )
    StudyLedger(studies_dir).save_study_note(SECTION6_STUDY_ID, note)
    return note


def execute_section6_cycle(
    git_commit: str,
    studies_dir: Optional[Path] = None,
    space=None,
) -> StudyNote:
    """Record section 6 when the discovery space is exhausted. Do not run an episode."""
    studies_dir = Path(studies_dir) if studies_dir is not None else DEFAULT_STUDIES_DIR
    if _forbidden_pool_path(studies_dir):
        raise AcquisitionBoundaryError(f"Refusing to rank from {studies_dir}.")
    archive = load_discovery_archive(studies_dir)
    space = space or load_acquisition_pool(DEFAULT_DISCOVERY_SPACE)
    decision = select_by_uncertainty(space, archive)
    if decision.status != "nothing_left_to_test" or decision.experiment_ran:
        raise AcquisitionBoundaryError("Section 6 will not run a grid episode or invent an attack.")
    requested = int(space.budgets.get("forecast_budget", PRE_REGISTERED_FORECAST_CAP))
    if requested > PRE_REGISTERED_FORECAST_CAP:
        raise AcquisitionBoundaryError("Level 2 refuses to raise the forecast cap.")
    revision = revise(archive, forecast_cap=requested)
    memory = learn_domain_heuristics(studies_dir)
    record_dir = studies_dir / SECTION6_STUDY_ID
    generated = generate_hypothesis(archive)
    refined = refine_hypotheses(archive).model_dump()
    refined["forecast_cap"] = revision.forecast_cap
    refined["prior_forecast_cap"] = revision.prior_forecast_cap
    refined["forecast_cap_increased"] = False
    append_hypothesis_record(record_dir / "hypotheses.json", generated)
    append_hypothesis_record(record_dir / "hypotheses.json", refined)
    memory_path = record_dir / "memory.json"
    if memory_path.exists():
        raise StudyLedgerError(f"Section 6 memory record already exists at {memory_path}.")
    memory_path.write_text(json.dumps(memory.model_dump(), indent=2) + "\n", encoding="utf-8")
    return _write_section6_note(studies_dir, git_commit, space, archive, decision, revision, memory)
