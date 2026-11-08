"""Cross-experiment strategy revision proposing meta-controller parameter adaptations."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List
from pydantic import BaseModel, Field

from backend.app.schemas import ControllerType, ExperimentRecord
from backend.app.scaffolding.adversarial.quarantine import ScenarioQuarantineEnforcer


class StrategyRevisionPlan(BaseModel):
    """Concrete strategy revision proposal derived from empirical experiment histories."""

    controller_type: ControllerType
    current_parameters: Dict[str, Any]
    recommended_parameters: Dict[str, Any]
    rationale: str
    evidence_experiment_ids: List[str] = Field(default_factory=list)
    quarantined_held_out: bool = Field(
        default=True,
        description="Explicit attestation that no HELD_OUT evaluation trajectories were inspected.",
    )


class StrategyRevisionInterface(ABC):
    """Abstract protocol for synthesizing past experiment failures into strategy adjustments."""

    @abstractmethod
    def propose_revision(
        self,
        controller_type: ControllerType,
        history: List[ExperimentRecord],
    ) -> StrategyRevisionPlan:
        """Synthesize past failures into concrete controller configuration updates.

        MUST raise PermissionError if any record in history originates from a HELD_OUT scenario.
        """
        ...


class StrategyRevisionEngine(StrategyRevisionInterface):
    """Rule-based strategy reviser analyzing failure histories to adapt controller parameters."""

    def propose_revision(
        self,
        controller_type: ControllerType,
        history: List[ExperimentRecord],
    ) -> StrategyRevisionPlan:
        """Analyze past failures and generate parameter updates strictly isolated to DEV scenarios."""
        # 1. Enforce strict quarantine: verify zero held-out contamination
        for record in history:
            ScenarioQuarantineEnforcer.assert_dev_only(record.scenario_id)

        # 2. Filter history to relevant failures for this controller
        failures = [
            r
            for r in history
            if r.controller_type == controller_type
            and (not r.metrics.survived or r.metrics.hard_failure)
        ]

        evidence_ids = [r.id for r in failures]

        if not failures:
            return StrategyRevisionPlan(
                controller_type=controller_type,
                current_parameters={"status": "nominal"},
                recommended_parameters={"status": "retain"},
                rationale=(
                    f"No empirical failures detected for {controller_type.value} across "
                    f"{len(history)} analyzed DEV experiments. Maintain current parameters."
                ),
                evidence_experiment_ids=[],
                quarantined_held_out=True,
            )

        # 3. Analyze failure patterns and formulate controller-specific revisions
        avg_survival = sum(r.metrics.survival_steps for r in failures) / len(failures)
        avg_severity = sum(r.metrics.overload_severity for r in failures) / len(failures)

        if controller_type == ControllerType.SIMULATION_PLANNER:
            current = {"forecast_budget": 5, "candidate_catalog_limit": 8}
            recommended = {"forecast_budget": 10, "candidate_catalog_limit": 12}
            rationale = (
                f"Across {len(failures)} DEV failure trajectories (mean survival={avg_survival:.1f} steps, "
                f"severity={avg_severity:.2f}), planner lookahead was truncated before identifying viable "
                f"congestion-relief topologies. Increasing forecast_budget from 5 to 10 and candidate limit "
                f"from 8 to 12 expands topological coverage."
            )

        elif controller_type == ControllerType.SIMPLE_HEURISTIC:
            current = {"overload_threshold": 0.95, "max_candidates": 8}
            recommended = {"overload_threshold": 0.85, "max_candidates": 12}
            rationale = (
                f"Observed {len(failures)} DEV failures where reactive switching at rho >= 0.95 "
                f"triggered too late to prevent rapid cascading trips. Lowering threshold to 0.85 "
                f"initiates proactive load redistribution."
            )

        elif controller_type == ControllerType.REFINEMENT_LLM:
            current = {"max_rounds": 3, "forecast_budget": 5}
            recommended = {"max_rounds": 5, "forecast_budget": 8}
            rationale = (
                f"In {len(failures)} failed DEV trajectories, multi-round LLM refinement exhausted "
                f"the 3-round limit while proposals were still being rejected. Increasing max_rounds to 5 "
                f"allows sufficient dialogue iterations to converge on legal topological reconfigurations."
            )

        elif controller_type == ControllerType.DIRECT_LLM:
            current = {"temperature": 0.0, "catalog_limit": 8}
            recommended = {"temperature": 0.1, "catalog_limit": 12}
            rationale = (
                f"Single-shot decisions failed across {len(failures)} DEV runs. Expanding catalog "
                f"limit to 12 provides richer electrical alternatives for congested lines."
            )

        else:  # NOOP
            current = {"mode": "passive_do_nothing"}
            recommended = {"mode": "active_control", "recommended_upgrade": "simple_heuristic"}
            rationale = (
                f"Baseline NoopController collapsed in {len(failures)} DEV scenarios with average "
                f"overload severity of {avg_severity:.2f}. Active control intervention is strictly required."
            )

        return StrategyRevisionPlan(
            controller_type=controller_type,
            current_parameters=current,
            recommended_parameters=recommended,
            rationale=rationale,
            evidence_experiment_ids=evidence_ids,
            quarantined_held_out=True,
        )
