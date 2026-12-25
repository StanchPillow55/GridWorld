"""Automated adversarial scenario discovery for power grid stress testing on DEV splits."""

from abc import ABC, abstractmethod
from typing import Any, List, Optional
import itertools

import numpy as np
from pydantic import BaseModel, Field

from backend.app.schemas import (
    ActionProposal,
    ActionType,
    CandidateAction,
    ControllerType,
    ScenarioConfig,
    ScenarioDisturbance,
    ScenarioSplit,
)
from backend.app.controllers.simple_heuristic import SimpleHeuristicController
from backend.app.controllers.noop import NoopController
from backend.app.simulator.grid2op_adapter import Grid2OpAdapter
from backend.app.scaffolding.adversarial.quarantine import ScenarioQuarantineEnforcer


class AdversarialSearchParameters(BaseModel):
    """Parameters governing adversarial disturbance search over DEV chronics."""

    base_chronic_id: int = Field(default=1, description="Base DEV chronic ID (e.g. 1 or 3).")
    candidate_lines: List[int] = Field(
        default_factory=lambda: [1, 2, 3, 4, 5, 6, 7],
        description="Candidate lines to target for trip disturbances.",
    )
    min_step: int = Field(default=1, description="Earliest timestep to inject disturbance.")
    max_step: int = Field(default=6, description="Latest timestep to inject disturbance.")
    max_disturbances_per_scenario: int = Field(
        default=2, description="Max disturbance events in a single scenario."
    )
    search_budget_episodes: int = Field(
        default=10, description="Max search trials to execute."
    )
    target_controller: str = Field(
        default="simple_heuristic",
        description="Target controller to test ('simple_heuristic' or 'noop').",
    )
    scenario_id: Optional[str] = Field(
        default=None, description="Optional base DEV scenario ID to derive from."
    )
    max_steps_per_episode: int = Field(
        default=20, description="Horizon steps per search episode."
    )


class AdversarialDiscoveryResult(BaseModel):
    """Result of an adversarial scenario search trial."""

    discovered_scenario_id: str
    base_chronic_id: int
    disturbances: List[ScenarioDisturbance]
    baseline_survival_steps: int
    overload_severity: float
    cascade_induced: bool
    scenario_config: ScenarioConfig


class AdversarialScenarioDiscoveryProtocol(ABC):
    """Abstract protocol for adversarial scenario discovery engines."""

    @abstractmethod
    def discover_scenarios(
        self, params: AdversarialSearchParameters
    ) -> List[AdversarialDiscoveryResult]:
        """Search for disturbance sequences that cause cascade failure on DEV chronics.

        Must raise PermissionError if any target chronic or scenario belongs to held_out split.
        """
        ...

    @abstractmethod
    def export_to_scenario_registry(
        self, result: AdversarialDiscoveryResult
    ) -> ScenarioConfig:
        """Package discovered adversarial scenario into a validated ScenarioConfig in DEV split."""
        ...


class AdversarialScenarioDiscovery(AdversarialScenarioDiscoveryProtocol):
    """Concrete adversarial discovery engine finding minimal line trip sequences inducing grid collapse."""

    def __init__(self, adapter: Optional[Grid2OpAdapter] = None):
        self.adapter = adapter

    def _get_adapter(self) -> Grid2OpAdapter:
        if self.adapter is None:
            self.adapter = Grid2OpAdapter()
        return self.adapter

    def discover_scenarios(
        self, params: AdversarialSearchParameters
    ) -> List[AdversarialDiscoveryResult]:
        """Search line trip combinations on DEV chronics to discover cascade-inducing disturbance scenarios."""
        # 1. Enforce strict scientific quarantine
        ScenarioQuarantineEnforcer.assert_dev_chronic(params.base_chronic_id)
        if params.scenario_id:
            ScenarioQuarantineEnforcer.assert_dev_only(params.scenario_id)

        adapter = self._get_adapter()
        env = adapter.env

        # Verify candidate lines are within grid topology
        valid_lines = [l for l in params.candidate_lines if 0 <= l < env.n_line]
        if not valid_lines:
            valid_lines = list(range(min(8, env.n_line)))

        # 2. Generate candidate disturbance sequences
        candidate_combos: List[List[ScenarioDisturbance]] = []

        # Single-line trips
        for line_id in valid_lines:
            candidate_combos.append(
                [ScenarioDisturbance(step=params.min_step, line_id=line_id, action="disconnect")]
            )

        # Double-line compound trips if permitted
        if params.max_disturbances_per_scenario >= 2 and len(valid_lines) >= 2:
            step1 = params.min_step
            step2 = min(params.max_step, step1 + 2)
            for l1, l2 in itertools.combinations(valid_lines[:5], 2):
                candidate_combos.append(
                    [
                        ScenarioDisturbance(step=step1, line_id=l1, action="disconnect"),
                        ScenarioDisturbance(step=step2, line_id=l2, action="disconnect"),
                    ]
                )

        trials = candidate_combos[: params.search_budget_episodes]
        results: List[AdversarialDiscoveryResult] = []

        # Instantiate evaluation controller
        if params.target_controller == "noop":
            controller = NoopController()
        else:
            controller = SimpleHeuristicController()

        for idx, disturbances in enumerate(trials):
            # Run episode trial on DEV chronic
            obs = adapter.reset_chronic(chronic_id=params.base_chronic_id, seed=42)
            controller.reset()

            dist_by_step = {d.step: d for d in disturbances}
            steps_survived = 0
            overload_severity = 0.0
            cascade_induced = False

            for step_idx in range(1, params.max_steps_per_episode + 1):
                # Apply disturbance if scheduled
                if step_idx in dist_by_step:
                    dist = dist_by_step[step_idx]
                    fault_act = env.action_space({"set_line_status": [(dist.line_id, -1)]})
                    obs, reward, done, info = env.step(fault_act)
                else:
                    candidates = adapter.get_candidate_actions(obs)
                    proposal, _ = controller.act(
                        obs, candidates, adapter=adapter, step_idx=step_idx
                    )
                    g2op_action, _ = adapter.create_grid2op_action(proposal)
                    obs, reward, done, info = env.step(g2op_action)

                steps_survived = step_idx
                if len(obs.rho) > 0:
                    max_rho = float(np.max(obs.rho))
                    if max_rho > 1.0:
                        overload_severity += float(np.sum(np.maximum(0.0, obs.rho - 1.0)))

                if done:
                    cascade_induced = step_idx < params.max_steps_per_episode
                    break

            # Package result
            line_str = "_".join(str(d.line_id) for d in disturbances)
            discovered_id = f"dev_adversarial_c{params.base_chronic_id}_lines_{line_str}"
            scen_config = ScenarioConfig(
                id=discovered_id,
                name=f"[DEV Adversarial] Chronic {params.base_chronic_id} Lines {line_str}",
                description=f"Adversarially discovered disturbance sequence on chronic {params.base_chronic_id} inducing grid stress.",
                split=ScenarioSplit.DEV,
                env_name=adapter.env_name,
                chronic_id=params.base_chronic_id,
                start_step=0,
                seed=42,
                max_steps=params.max_steps_per_episode,
                disturbances=disturbances,
            )

            results.append(
                AdversarialDiscoveryResult(
                    discovered_scenario_id=discovered_id,
                    base_chronic_id=params.base_chronic_id,
                    disturbances=disturbances,
                    baseline_survival_steps=steps_survived,
                    overload_severity=round(overload_severity, 3),
                    cascade_induced=cascade_induced,
                    scenario_config=scen_config,
                )
            )

        # Sort: cascade induced first (lowest survival steps), then by highest overload severity
        results.sort(
            key=lambda r: (
                0 if r.cascade_induced else 1,
                r.baseline_survival_steps if r.cascade_induced else -r.overload_severity,
            )
        )
        return results

    def export_to_scenario_registry(
        self, result: AdversarialDiscoveryResult
    ) -> ScenarioConfig:
        """Export discovered result as a validated DEV ScenarioConfig."""
        # Double check quarantine before export
        ScenarioQuarantineEnforcer.assert_dev_only(result.discovered_scenario_id)
        ScenarioQuarantineEnforcer.assert_dev_chronic(result.base_chronic_id)
        config = result.scenario_config.model_copy(deep=True)
        config.split = ScenarioSplit.DEV
        return config
