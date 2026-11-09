"""Assemble an auditable study note from discovery evidence.

Sealed scenarios are hashed and then left unread. A negative discovery result
is recorded as negative_result. A qualifying row is diagnosed; it is not invented.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from backend.app.evaluation.runner import ExperimentRunner
from backend.app.lab.counterfactual import trajectory_swap
from backend.app.lab.discovery import (
    CLASS_NON_TRIVIAL,
    aggregate_outcome,
    load_discovery_space,
    run_discovery,
    scenario_for_line,
)
from backend.app.lab.ledger import StudyLedger
from backend.app.lab.sandbox_policy import apply_policy
from backend.app.lab.schemas import (
    CounterfactualResult,
    DiscoveryRow,
    DiscoverySpaceConfig,
    SandboxPolicyResult,
    StudyNote,
    StudyOutcome,
    StudyStatus,
)
from backend.app.schemas import ActionProposal, ActionType, ControllerType, ExperimentRunRequest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
MANIFEST_PATH = PROJECT_ROOT / "studies" / "sealed" / "manifest.json"
HASH_PATH = PROJECT_ROOT / "studies" / "sealed" / "manifest.sha256"
STUDY_ID = "study_001_chronic1_planner"


def registered_seal_hash() -> str:
    digest = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
    registered = HASH_PATH.read_text(encoding="utf-8").strip()
    if digest != registered:
        raise RuntimeError("Sealed manifest bytes do not match the registered SHA-256.")
    return registered


def _first_qualifying(rows: List[DiscoveryRow]) -> Optional[DiscoveryRow]:
    return next((row for row in rows if row.classification == CLASS_NON_TRIVIAL), None)


def _diagnose(space: DiscoverySpaceConfig, row: DiscoveryRow, runner: ExperimentRunner) -> tuple[CounterfactualResult, Optional[SandboxPolicyResult]]:
    scenario = scenario_for_line(space, row.line_id)
    request = ExperimentRunRequest(
        scenario_id=scenario.id,
        scenario_config=scenario,
        controller_type=ControllerType(space.target_controller),
        seed=space.seed,
        max_steps=space.horizon,
        forecast_budget=int(space.budgets.get("forecast_budget", 5)),
        catalog_cap=int(space.budgets.get("catalog_cap", 8)),
    )
    record, replay = runner.run_experiment(request)
    controller_steps = [
        step for step in replay.steps
        if step.step > 0 and not step.action_taken.exogenous and step.action_taken.action_type != ActionType.NOOP
    ]
    target = controller_steps[0] if controller_steps else None
    if target is None:
        result = CounterfactualResult(
            step=space.injection_step,
            original_action_id="none",
            substituted_action_id="A0",
            original_survival_steps=record.metrics.survival_steps,
            substituted_survival_steps=record.metrics.survival_steps,
            original_peak_rho=record.metrics.peak_line_utilization,
            substituted_peak_rho=record.metrics.peak_line_utilization,
            delta_rho=0.0,
            outcome="unexplained_by_single_action",
            is_positive_control=False,
            survival_changed=False,
        )
        return result, None
    replacement = ActionProposal(
        action_id="A0",
        action_type=ActionType.NOOP,
        rationale="Single-action trajectory swap to do-nothing.",
    )
    diagnosed = trajectory_swap(
        runner,
        request,
        replay,
        step=target.step,
        replacement=replacement,
        original_action_id=target.action_taken.action_id or "unknown",
        original_steps=record.metrics.survival_steps,
        original_survived=record.metrics.survived,
        original_peak=record.metrics.peak_line_utilization,
    )
    policy = apply_policy(runner, request, step=target.step, forced=replacement)
    return diagnosed, policy


def execute_study(
    git_commit: str,
    runner: Optional[ExperimentRunner] = None,
    ledger: Optional[StudyLedger] = None,
    line_ids: Optional[List[int]] = None,
    study_id: str = STUDY_ID,
) -> StudyNote:
    runner = runner or ExperimentRunner()
    ledger = ledger or StudyLedger()
    space = load_discovery_space()
    seal_hash = registered_seal_hash()
    if study_id not in ledger.list_studies():
        ledger.init_study(study_id, space, seal_hash)
    ledger.set_status(study_id, StudyStatus.DISCOVERY_RUNNING)
    rows = run_discovery(space, runner=runner, line_ids=line_ids)
    ledger.save_search_table(study_id, rows)
    qualifying = _first_qualifying(rows)
    outcome = aggregate_outcome(rows)
    counterfactual = None
    sandbox = None
    status = StudyStatus.DISCOVERY_CLOSED
    limitations = [
        "Level 1 discovery searched the pre-registered chronic-1 line outages only.",
        "This discovery study did not execute sealed chronics 10 and 11. Hash verification is not authorization.",
        "Direct LLM was not run as a matched arm.",
        "Resource categories are not summed into one budget.",
    ]
    if any(row.classification == "error" for row in rows):
        status = StudyStatus.FAILED
        outcome = None
        limitations.append("At least one discovery episode raised an exception. Those rows are stored as error.")
    elif qualifying is not None:
        counterfactual, sandbox = _diagnose(space, qualifying, runner)
        ledger.save_counterfactuals(study_id, [counterfactual])
        if sandbox is not None:
            ledger.save_sandbox(study_id, sandbox)
        status = StudyStatus.DIAGNOSIS_CLOSED
        if counterfactual.outcome == "unexplained_by_single_action":
            outcome = StudyOutcome.UNEXPLAINED_BY_SINGLE_ACTION
        else:
            outcome = None
        limitations.append(
            "A qualifying discovery row was diagnosed with one trajectory swap and one policy intervention. "
            "That diagnosis is not a sealed evaluation and is not a claim that the patch generalizes."
        )
    elif outcome == StudyOutcome.NEGATIVE_RESULT:
        limitations.append(
            "No attack met the strict non_trivial_failure rule (planner fails before the horizon while do-nothing survives it). "
            "negative_result is the study outcome."
        )

    note = StudyNote(
        study_id=study_id,
        created_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        git_commit=git_commit,
        discovery_space_id=space.space_id,
        sealed_manifest_hash=seal_hash,
        status=status,
        outcome=outcome,
        reported_case=qualifying,
        counterfactual=counterfactual,
        sandbox_patch=sandbox,
        scoreboard=[],
        limitations=" ".join(limitations),
    )
    ledger.save_study_note(study_id, note)
    ledger.set_status(study_id, status)
    return note
