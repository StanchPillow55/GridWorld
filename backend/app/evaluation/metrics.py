from typing import List, Optional, Sequence
import numpy as np
from backend.app.schemas import (
    ExperimentMetrics,
    StepObservation,
    ActionProposal,
    ActionType,
    ProposalRoundRecord,
    ForecastVerification,
    ResourceUsage
)


def _nonphysical_terminal(step: StepObservation) -> bool:
    """Game-over observations from Grid2Op zero the flow vector. Those zeros are not loadings."""
    if not step.done or not step.line_rhos:
        return False
    return all((not np.isfinite(rho)) or float(rho) == 0.0 for rho in step.line_rhos)


def build_forecast_verification(
    proposal: ActionProposal,
    proposal_records: Sequence[ProposalRoundRecord],
    actual_max_rho: float,
    actual_done: bool,
) -> Optional[ForecastVerification]:
    """Attach a thermal forecast error only when both sides are physical loadings.

    The selected record must be the action that was executed. A collapsing
    simulation, a sentinel rho, or a zeroed game-over observation is not a
    loading and is left unverified instead of being scored as zero error.
    """
    selected = [record for record in proposal_records if record.selected]
    if len(selected) != 1:
        return None
    record = selected[0]
    if record.action_id != proposal.action_id:
        return None
    if record.simulated_done or record.simulated_max_rho >= 900.0:
        return None
    if actual_done and actual_max_rho <= 1e-8:
        return None
    return ForecastVerification(
        forecasted_max_rho=record.simulated_max_rho,
        actual_max_rho=actual_max_rho,
        forecast_error=round(abs(actual_max_rho - record.simulated_max_rho), 4),
    )


def compute_metrics(
    steps: List[StepObservation],
    max_steps: int,
    execution_time_ms: float,
    resource_usage: ResourceUsage,
    invalid_actions: int = 0,
    fallback_used: bool = False
) -> ExperimentMetrics:
    if not steps:
        return ExperimentMetrics(
            survival_steps=0,
            max_steps=max_steps,
            survived=False,
            hard_failure=True,
            peak_line_utilization=0.0,
            mean_line_utilization=0.0,
            overload_violations=0,
            overload_severity=0.0,
            actions_taken=0,
            invalid_actions=invalid_actions,
            forecast_mean_absolute_error=None,
            execution_time_ms=execution_time_ms,
            resource_usage=resource_usage,
            fallback_used=fallback_used
        )

    # Step 0 is the initial reset condition; survival_steps counts control steps completed.
    survival_steps = max(0, len(steps) - 1)
    last_step = steps[-1]
    # done on the final allowed step is still a collapse. Chronic horizons used
    # here are thousands of steps, so done is a game over rather than time expiry.
    survived = bool(survival_steps >= max_steps and not last_step.done)
    hard_failure = bool(last_step.done)

    physical_steps = [step for step in steps if not _nonphysical_terminal(step)]
    all_rhos = [float(rho) for step in physical_steps for rho in step.line_rhos if np.isfinite(rho)]
    peak_rho = float(max(all_rhos)) if all_rhos else 0.0
    mean_rho = float(np.mean(all_rhos)) if all_rhos else 0.0

    # One count per line-timestep at or above the emergency rating.
    overload_violations = sum(1 for rho in all_rhos if rho >= 1.0)
    overload_severity = float(sum((rho - 1.0) for rho in all_rhos if rho > 1.0))

    # Action counts
    actions_taken = sum(
        1
        for s in steps
        if s.action_taken.action_type != ActionType.NOOP and not s.action_taken.exogenous
    )

    # Forecast vs Actual verification error
    forecast_errors = [
        s.forecast_verification.forecast_error
        for s in steps
        if s.forecast_verification is not None
    ]
    mean_forecast_mae = float(np.mean(forecast_errors)) if forecast_errors else None

    # Any fallback used across steps
    overall_fallback = fallback_used or any(s.fallback_used for s in steps)

    return ExperimentMetrics(
        survival_steps=survival_steps,
        max_steps=max_steps,
        survived=survived,
        hard_failure=hard_failure,
        peak_line_utilization=round(peak_rho, 4),
        mean_line_utilization=round(mean_rho, 4),
        overload_violations=overload_violations,
        overload_severity=round(overload_severity, 4),
        actions_taken=actions_taken,
        invalid_actions=invalid_actions,
        forecast_mean_absolute_error=None if mean_forecast_mae is None else round(mean_forecast_mae, 4),
        execution_time_ms=round(execution_time_ms, 2),
        resource_usage=resource_usage,
        fallback_used=overall_fallback
    )
