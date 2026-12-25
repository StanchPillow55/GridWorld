"""Cross-experiment trajectory history querying and automated failure diagnosis."""

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Optional

import numpy as np
from pydantic import BaseModel, Field

from backend.app.schemas import (
    ControllerType,
    ExperimentRecord,
    ReplayData,
    ScenarioSplit,
)
from backend.app.scaffolding.adversarial.quarantine import ScenarioQuarantineEnforcer


class HistoryFilter(BaseModel):
    """Filter criteria for querying historical experiment runs."""

    scenario_id: Optional[str] = None
    controller_type: Optional[ControllerType] = None
    only_failures: bool = False
    min_overload_violations: Optional[int] = None
    min_survival_steps: Optional[int] = None
    max_survival_steps: Optional[int] = None
    split: Optional[ScenarioSplit] = None
    exclude_held_out: bool = Field(
        default=True,
        description="Strictly exclude HELD_OUT scenarios to prevent evaluation data leakage.",
    )
    limit: int = 50


class FailureDiagnosis(BaseModel):
    """Structured diagnostic summary of an experiment termination."""

    experiment_id: str
    scenario_id: str
    controller_type: ControllerType
    failure_step: int
    critical_line: int
    critical_line_rho: float
    action_attempted: Optional[str] = None
    diagnosis_category: str  # "thermal_cascade", "blackout_external", "power_flow_divergence", "unaddressed_overload"
    suggested_revision: str
    quarantine_verified: bool = True


class ExperimentHistoryProtocol(ABC):
    """Abstract protocol for querying and diagnosing historical experiment records."""

    @abstractmethod
    def query_experiments(self, filter_criteria: HistoryFilter) -> List[ExperimentRecord]:
        """Query experiment records matching filter criteria."""
        ...

    @abstractmethod
    def get_replay(self, experiment_id: str) -> Optional[ReplayData]:
        """Retrieve full step-by-step trajectory replay for an experiment."""
        ...

    @abstractmethod
    def diagnose_failures(self, experiment_id: str) -> Optional[FailureDiagnosis]:
        """Perform automated post-mortem failure analysis on an experiment."""
        ...


class ExperimentHistoryRepository(ExperimentHistoryProtocol):
    """Concrete repository querying past experiments from the file-backed persistence layer."""

    def __init__(self, experiments_dir: Optional[Path] = None):
        self.experiments_dir = experiments_dir or Path("experiments")

    def query_experiments(self, filter_criteria: HistoryFilter) -> List[ExperimentRecord]:
        """Query summary records matching criteria with quarantine enforcement."""
        if not self.experiments_dir.exists():
            return []

        records: List[ExperimentRecord] = []
        for summary_file in sorted(
            self.experiments_dir.glob("*_summary.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ):
            try:
                with open(summary_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                record = ExperimentRecord.model_validate(data)
            except Exception:
                continue

            # Quarantine filter: discard held-out scenarios if requested
            if filter_criteria.exclude_held_out:
                if not ScenarioQuarantineEnforcer.is_dev_scenario(record.scenario_id):
                    continue

            # Scenario ID filter
            if (
                filter_criteria.scenario_id is not None
                and record.scenario_id != filter_criteria.scenario_id
            ):
                continue

            # Controller type filter
            if (
                filter_criteria.controller_type is not None
                and record.controller_type != filter_criteria.controller_type
            ):
                continue

            # Failure filter
            if filter_criteria.only_failures:
                if record.metrics.survived and not record.metrics.hard_failure:
                    continue

            # Overload violations filter
            if (
                filter_criteria.min_overload_violations is not None
                and record.metrics.overload_violations < filter_criteria.min_overload_violations
            ):
                continue

            # Survival steps filters
            if (
                filter_criteria.min_survival_steps is not None
                and record.metrics.survival_steps < filter_criteria.min_survival_steps
            ):
                continue
            if (
                filter_criteria.max_survival_steps is not None
                and record.metrics.survival_steps > filter_criteria.max_survival_steps
            ):
                continue

            records.append(record)
            if len(records) >= filter_criteria.limit:
                break

        return records

    def get_replay(self, experiment_id: str) -> Optional[ReplayData]:
        """Fetch ReplayData JSON by experiment ID."""
        replay_file = self.experiments_dir / f"{experiment_id}_replay.json"
        if not replay_file.exists():
            return None
        try:
            with open(replay_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            return ReplayData.model_validate(data)
        except Exception:
            return None

    def diagnose_failures(self, experiment_id: str) -> Optional[FailureDiagnosis]:
        """Analyze failure mechanism from trajectory replay."""
        summary_file = self.experiments_dir / f"{experiment_id}_summary.json"
        if not summary_file.exists():
            return None

        with open(summary_file, "r", encoding="utf-8") as f:
            rec_data = json.load(f)
        record = ExperimentRecord.model_validate(rec_data)

        # If run survived cleanly without hard failure, no failure to diagnose
        if record.metrics.survived and not record.metrics.hard_failure:
            return None

        replay = self.get_replay(experiment_id)
        failure_step = record.metrics.survival_steps
        critical_line = 0
        critical_rho = 0.0
        action_attempted = None
        category = "thermal_cascade"
        suggestion = "Review topological line routing to distribute thermal flow."

        if replay and replay.steps:
            # Find the step preceding or at terminal collapse
            target_step = None
            for s in reversed(replay.steps):
                if s.line_rhos and any(r > 0.0 for r in s.line_rhos):
                    target_step = s
                    break

            if target_step is None and replay.steps:
                target_step = replay.steps[-1]

            if target_step:
                failure_step = target_step.step
                if target_step.line_rhos:
                    critical_line = int(np.argmax(target_step.line_rhos))
                    critical_rho = float(np.max(target_step.line_rhos))
                if target_step.action_taken:
                    action_attempted = (
                        f"{target_step.action_taken.action_id} "
                        f"({target_step.action_taken.action_type.value})"
                    )

            # Categorize failure
            if critical_rho >= 1.0:
                category = "thermal_cascade"
                suggestion = (
                    f"Line {critical_line} breached thermal limit (rho={critical_rho:.2f}). "
                    f"Increase forecast budget or reduce switching threshold to alleviate Line {critical_line} before tripping."
                )
            elif record.metrics.hard_failure:
                category = "power_flow_divergence"
                suggestion = (
                    "Power flow solver failed to converge. Inspect busbar connectivity "
                    "or avoid splitting sub-grids into non-viable electrical islands."
                )
            else:
                category = "unaddressed_overload"
                suggestion = (
                    f"Overload persisted without timely mitigation. "
                    f"Ensure candidate catalog contains adjacent line switching actions for Line {critical_line}."
                )

        return FailureDiagnosis(
            experiment_id=record.id,
            scenario_id=record.scenario_id,
            controller_type=record.controller_type,
            failure_step=failure_step,
            critical_line=critical_line,
            critical_line_rho=round(critical_rho, 3),
            action_attempted=action_attempted,
            diagnosis_category=category,
            suggested_revision=suggestion,
            quarantine_verified=ScenarioQuarantineEnforcer.is_dev_scenario(record.scenario_id),
        )
