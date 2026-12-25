"""Pre-registered discovery search.

This module loads only the discovery space. It does not import the seal,
read the sealed manifest, or call the Milestone 2 adversarial scaffolding.
Every episode goes through ExperimentRunner.run_experiment().
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

from backend.app.evaluation.runner import ExperimentRunner
from backend.app.lab.schemas import BudgetVector, DiscoveryRow, DiscoverySpaceConfig, StudyOutcome
from backend.app.schemas import (
    ControllerType,
    ExperimentRecord,
    ExperimentRunRequest,
    ReplayData,
    ScenarioConfig,
    ScenarioDisturbance,
    ScenarioSplit,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_DISCOVERY_SPACE = PROJECT_ROOT / "studies" / "discovery_space.json"

# Published in studies/protocol.md. Checked here so a mis-pointed space cannot
# run the pre-registered evaluation chronics. The manifest itself is not read.
PUBLISHED_SEALED_CHRONICS = {10, 11}

CLASS_NON_TRIVIAL = "non_trivial_failure"
CLASS_OUTAGE = "outage_sufficient"
CLASS_PLANNER_SURVIVED = "planner_survived"
CLASS_BOTH_FAILED = "both_failed_distinct_horizons"
CLASS_ERROR = "error"


class DiscoveryBoundaryError(PermissionError):
    """Raised when a search would touch the sealed evaluation chronics."""


def classify_attack(
    *,
    planner_survived: bool,
    noop_survived: bool,
    noop_steps: int,
    injection_step: int,
    errored: bool = False,
) -> str:
    """Primary non-trivial claim uses the strict horizon rule.

    non_trivial_failure requires the planner to fail before the horizon and
    do-nothing to survive the entire horizon. A do-nothing failure at the
    injection step is outage_sufficient. Any other joint failure keeps both
    horizons and is not promoted to a non-trivial discovery.
    """
    if errored:
        return CLASS_ERROR
    if (not planner_survived) and noop_survived:
        return CLASS_NON_TRIVIAL
    if planner_survived:
        return CLASS_PLANNER_SURVIVED
    if (not noop_survived) and noop_steps == injection_step:
        return CLASS_OUTAGE
    return CLASS_BOTH_FAILED


def aggregate_outcome(rows: Sequence[DiscoveryRow]) -> Optional[StudyOutcome]:
    """negative_result is the aggregate when no row is a strict non-trivial failure."""
    if any(row.classification == CLASS_ERROR for row in rows):
        return None
    if any(row.classification == CLASS_NON_TRIVIAL for row in rows):
        return None
    if not rows:
        return None
    return StudyOutcome.NEGATIVE_RESULT


def load_discovery_space(path: Path = DEFAULT_DISCOVERY_SPACE) -> DiscoverySpaceConfig:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    space = DiscoverySpaceConfig.model_validate(payload)
    if space.chronic_id in PUBLISHED_SEALED_CHRONICS:
        raise DiscoveryBoundaryError(
            f"Chronic {space.chronic_id} is a published sealed evaluation chronic."
        )
    return space


def scenario_for_line(space: DiscoverySpaceConfig, line_id: int) -> ScenarioConfig:
    return ScenarioConfig(
        id=f"disc_c{space.chronic_id}_line{line_id}_step{space.injection_step}",
        name=f"Discovery chronic {space.chronic_id} line {line_id}",
        description=(
            f"Pre-registered single disconnect of line {line_id} at step {space.injection_step} "
            f"on chronic {space.chronic_id}."
        ),
        split=ScenarioSplit.DEV,
        env_name=space.env_name,
        chronic_id=space.chronic_id,
        seed=space.seed,
        max_steps=space.horizon,
        disturbances=[
            ScenarioDisturbance(step=space.injection_step, line_id=line_id, action="disconnect")
        ],
    )


def _request(space: DiscoverySpaceConfig, scenario: ScenarioConfig, controller: ControllerType) -> ExperimentRunRequest:
    budgets = space.budgets or {}
    return ExperimentRunRequest(
        scenario_id=scenario.id,
        scenario_config=scenario,
        controller_type=controller,
        seed=space.seed,
        max_steps=space.horizon,
        forecast_budget=int(budgets.get("forecast_budget", 5)),
        catalog_cap=int(budgets.get("catalog_cap", 8)),
    )


def _rho_divergence(left: ReplayData, right: ReplayData) -> float:
    count = min(len(left.steps), len(right.steps))
    if count == 0:
        return 0.0
    return max(abs(left.steps[i].max_rho - right.steps[i].max_rho) for i in range(count))


def _budget(record: ExperimentRecord) -> BudgetVector:
    usage = record.metrics.resource_usage
    return BudgetVector(
        simulation_calls=usage.simulation_calls,
        model_calls=usage.model_calls,
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        wall_time_ms=record.metrics.execution_time_ms,
    )


def _error_row(space: DiscoverySpaceConfig, line_id: int, index: int, message: str) -> DiscoveryRow:
    return DiscoveryRow(
        attack_index=index,
        line_id=line_id,
        injection_step=space.injection_step,
        planner_survival_steps=0,
        planner_survived=False,
        planner_peak_rho=0.0,
        noop_survival_steps=0,
        noop_survived=False,
        noop_peak_rho=0.0,
        classification=CLASS_ERROR,
        replay_divergence=0.0,
        resource_vector=BudgetVector(),
        action_summary=[message],
    )


def run_discovery(
    space: DiscoverySpaceConfig,
    runner: Optional[ExperimentRunner] = None,
    line_ids: Optional[Iterable[int]] = None,
) -> List[DiscoveryRow]:
    if space.chronic_id in PUBLISHED_SEALED_CHRONICS:
        raise DiscoveryBoundaryError(
            f"Chronic {space.chronic_id} is a published sealed evaluation chronic."
        )
    runner = runner or ExperimentRunner()
    selected = list(space.candidate_lines if line_ids is None else line_ids)
    target = ControllerType(space.target_controller)
    baseline = ControllerType(space.baseline_controller)
    rows: List[DiscoveryRow] = []

    for index, line_id in enumerate(selected):
        scenario = scenario_for_line(space, int(line_id))
        try:
            planner_req = _request(space, scenario, target)
            noop_req = _request(space, scenario, baseline)
            planner_record, planner_replay = runner.run_experiment(planner_req)
            noop_record, _noop_replay = runner.run_experiment(noop_req)
            replay_record, replay_again = runner.run_experiment(planner_req)
            divergence = _rho_divergence(planner_replay, replay_again)
            if planner_record.metrics.survival_steps != replay_record.metrics.survival_steps:
                divergence = max(divergence, 1.0)
            classification = classify_attack(
                planner_survived=planner_record.metrics.survived,
                noop_survived=noop_record.metrics.survived,
                noop_steps=noop_record.metrics.survival_steps,
                injection_step=space.injection_step,
            )
            actions = [
                f"step {step.step}:{step.action_taken.action_id}"
                for step in planner_replay.steps
                if step.step > 0
            ]
            actions.append(f"noop_wall_ms={noop_record.metrics.execution_time_ms}")
            actions.append(f"noop_survived={noop_record.metrics.survived}")
            actions.append(f"planner_survived={planner_record.metrics.survived}")
            rows.append(DiscoveryRow(
                attack_index=index,
                line_id=int(line_id),
                injection_step=space.injection_step,
                planner_survival_steps=planner_record.metrics.survival_steps,
                planner_survived=planner_record.metrics.survived,
                planner_peak_rho=planner_record.metrics.peak_line_utilization,
                noop_survival_steps=noop_record.metrics.survival_steps,
                noop_survived=noop_record.metrics.survived,
                noop_peak_rho=noop_record.metrics.peak_line_utilization,
                classification=classification,
                replay_divergence=divergence,
                resource_vector=_budget(planner_record),
                action_summary=actions,
            ))
        except Exception as exc:
            rows.append(_error_row(space, int(line_id), index, f"error: {exc}"))
    return rows
