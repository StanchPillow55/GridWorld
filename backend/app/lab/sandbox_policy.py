"""Policy intervention: force one legal action, then resume the original controller."""

from __future__ import annotations

from typing import Optional, Sequence

from backend.app.evaluation.runner import ExperimentRunner, IllegalInterventionError
from backend.app.lab.schemas import BudgetVector, SandboxPolicyResult
from backend.app.schemas import ActionProposal, ActionIntervention, ExperimentRecord, ExperimentRunRequest


def regression_reason(
    *,
    baseline_survived: bool,
    baseline_steps: int,
    patched_survived: bool,
    patched_steps: int,
) -> Optional[str]:
    if baseline_survived and not patched_survived:
        return "patched policy lost survival on a scenario the baseline survived"
    if patched_steps < baseline_steps:
        return "patched policy survived fewer steps than the baseline"
    return None


def _budget(record: ExperimentRecord) -> BudgetVector:
    usage = record.metrics.resource_usage
    return BudgetVector(
        simulation_calls=usage.simulation_calls,
        model_calls=usage.model_calls,
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        wall_time_ms=record.metrics.execution_time_ms,
    )


def apply_policy(
    runner: ExperimentRunner,
    baseline_request: ExperimentRunRequest,
    *,
    step: int,
    forced: ActionProposal,
    regression_requests: Sequence[ExperimentRunRequest] = (),
) -> SandboxPolicyResult:
    baseline, _ = runner.run_experiment(baseline_request)
    patched_request = baseline_request.model_copy(deep=True)
    patched_request.action_intervention = ActionIntervention(
        mode="policy_intervention",
        step=step,
        replacement=forced,
    )
    try:
        patched, replay = runner.run_experiment(patched_request)
    except IllegalInterventionError as exc:
        return SandboxPolicyResult(
            step=step,
            forced_action_id=forced.action_id or "INVALID",
            survival_steps=0,
            survived=False,
            peak_rho=0.0,
            resource_vector=BudgetVector(),
            accepted=False,
            rejection_reason=str(exc),
        )

    reasons = []
    own = regression_reason(
        baseline_survived=baseline.metrics.survived,
        baseline_steps=baseline.metrics.survival_steps,
        patched_survived=patched.metrics.survived,
        patched_steps=patched.metrics.survival_steps,
    )
    if own:
        reasons.append(f"{baseline_request.scenario_id}: {own}")

    for reg in regression_requests:
        reg_base, _ = runner.run_experiment(reg)
        reg_req = reg.model_copy(deep=True)
        reg_req.action_intervention = ActionIntervention(
            mode="policy_intervention",
            step=step,
            replacement=forced,
        )
        try:
            reg_patched, _ = runner.run_experiment(reg_req)
        except IllegalInterventionError as exc:
            reasons.append(f"{reg.scenario_id}: {exc}")
            continue
        reason = regression_reason(
            baseline_survived=reg_base.metrics.survived,
            baseline_steps=reg_base.metrics.survival_steps,
            patched_survived=reg_patched.metrics.survived,
            patched_steps=reg_patched.metrics.survival_steps,
        )
        if reason:
            reasons.append(f"{reg.scenario_id}: {reason}")

    forced_step = next((item for item in replay.steps if item.step == step), None)
    applied = forced_step is not None and forced_step.physical_action == (forced.action_id or "A0")
    if not applied:
        reasons.append("forced action was not the physical action at the intervention step")

    return SandboxPolicyResult(
        step=step,
        forced_action_id=forced.action_id or "A0",
        survival_steps=patched.metrics.survival_steps,
        survived=patched.metrics.survived,
        peak_rho=patched.metrics.peak_line_utilization,
        resource_vector=_budget(patched),
        accepted=not reasons,
        rejection_reason="; ".join(reasons) if reasons else None,
    )
