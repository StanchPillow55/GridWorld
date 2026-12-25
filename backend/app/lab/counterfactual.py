"""Trajectory counterfactuals through ExperimentRunner.

One recorded action is replaced. Later recorded actions stay in their original
order. This module does not step the environment itself.
"""

from __future__ import annotations

from typing import Optional

from backend.app.evaluation.runner import ExperimentRunner
from backend.app.lab.schemas import CounterfactualResult
from backend.app.schemas import (
    ActionProposal,
    ActionType,
    ActionIntervention,
    ControllerType,
    ExperimentRunRequest,
    RecordedStepAction,
    ReplayData,
)

RHO_TOLERANCE = 1e-3


class PositiveControlNotObserved(RuntimeError):
    """The known chronic-0003 line-7 intervention was not present in the baseline."""


def _recorded(replay: ReplayData) -> list[RecordedStepAction]:
    return [
        RecordedStepAction(step=step.step, action=step.action_taken.model_copy(deep=True))
        for step in replay.steps
        if step.step > 0 and not step.action_taken.exogenous
    ]


def judge_swap(
    *,
    original_steps: int,
    substituted_steps: int,
    original_survived: bool,
    substituted_survived: bool,
    original_peak: float,
    substituted_peak: float,
) -> tuple[str, float, bool]:
    delta = substituted_peak - original_peak
    survival_changed = (original_steps != substituted_steps) or (original_survived != substituted_survived)
    loading_changed = abs(delta) > RHO_TOLERANCE
    if survival_changed or loading_changed:
        return "causal_candidate", delta, survival_changed
    # A single ineffective swap is not evidence of unavoidable physical islanding.
    return "unexplained_by_single_action", delta, False


def trajectory_swap(
    runner: ExperimentRunner,
    baseline: ExperimentRunRequest,
    replay: ReplayData,
    *,
    step: int,
    replacement: ActionProposal,
    original_action_id: str,
    original_steps: int,
    original_survived: bool,
    original_peak: float,
    is_positive_control: bool = False,
) -> CounterfactualResult:
    request = baseline.model_copy(deep=True)
    request.action_intervention = ActionIntervention(
        mode="trajectory_replay",
        step=step,
        replacement=replacement,
        recorded_actions=_recorded(replay),
    )
    record, swapped = runner.run_experiment(request)
    invalid_later = sum(
        1
        for item in swapped.steps
        if item.step != step and item.proposed_action_invalid and not item.action_taken.exogenous
    )
    outcome, delta, survival_changed = judge_swap(
        original_steps=original_steps,
        substituted_steps=record.metrics.survival_steps,
        original_survived=original_survived,
        substituted_survived=record.metrics.survived,
        original_peak=original_peak,
        substituted_peak=record.metrics.peak_line_utilization,
    )
    return CounterfactualResult(
        step=step,
        original_action_id=original_action_id,
        substituted_action_id=replacement.action_id or "A0",
        original_survival_steps=original_steps,
        substituted_survival_steps=record.metrics.survival_steps,
        original_peak_rho=original_peak,
        substituted_peak_rho=record.metrics.peak_line_utilization,
        delta_rho=delta,
        outcome=outcome,
        is_positive_control=is_positive_control,
        later_actions_invalid=invalid_later,
        survival_changed=survival_changed,
    )


def chronic0003_line7_noop_swap(
    runner: Optional[ExperimentRunner] = None,
    max_steps: int = 8,
    forecast_budget: int = 6,
) -> CounterfactualResult:
    """Known control: removing the planner's line-7 switch should cause failure.

    The beneficial intervention is the planner action that switches line 7.
    Replacing that action with do-nothing, while keeping later recorded actions,
    is expected to lose survival. It is not a blackout-avoidance result.
    """
    runner = runner or ExperimentRunner()
    request = ExperimentRunRequest(
        scenario_id="dev_chronic_0003_overload",
        controller_type=ControllerType.SIMULATION_PLANNER,
        max_steps=max_steps,
        forecast_budget=forecast_budget,
        seed=42,
        catalog_cap=8,
    )
    record, replay = runner.run_experiment(request)
    target = next(
        (
            step for step in replay.steps
            if step.action_taken.action_type == ActionType.SWITCH_LINE
            and step.action_taken.target_id == 7
            and not step.action_taken.exogenous
        ),
        None,
    )
    if target is None:
        raise PositiveControlNotObserved(
            "Simulation planner did not switch line 7 on dev_chronic_0003_overload; "
            "the known positive control was not observed."
        )
    replacement = ActionProposal(
        action_id="A0",
        action_type=ActionType.NOOP,
        rationale="Replace the recorded line-7 intervention with do-nothing.",
    )
    return trajectory_swap(
        runner,
        request,
        replay,
        step=target.step,
        replacement=replacement,
        original_action_id=target.action_taken.action_id or "line7",
        original_steps=record.metrics.survival_steps,
        original_survived=record.metrics.survived,
        original_peak=record.metrics.peak_line_utilization,
        is_positive_control=True,
    )
