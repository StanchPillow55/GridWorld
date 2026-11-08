import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Optional, Tuple, List
import numpy as np

from backend.app.schemas import (
    ExperimentRunRequest,
    ExperimentRecord,
    ReplayData,
    ControllerType,
    ActionProposal,
    ActionType,
    StepObservation
)
from backend.app.simulator.grid2op_adapter import Grid2OpAdapter
from backend.app.simulator.scenarios import get_scenario
from backend.app.controllers.noop import NoopController
from backend.app.controllers.simple_heuristic import SimpleHeuristicController
from backend.app.controllers.simulation_planner import SimulationGuidedPlanner
from backend.app.controllers.direct_llm import DirectLLMController
from backend.app.controllers.refinement_llm import RefinementLLMController
from backend.app.evaluation.metrics import build_forecast_verification, compute_metrics
from backend.app.evaluation.replay import build_replay_data
from backend.app.persistence.experiments import save_experiment_record


def instantiate_controller(controller_type: ControllerType, forecast_budget: int = 5, max_rounds: int = 3):
    if controller_type == ControllerType.NOOP:
        return NoopController()
    elif controller_type == ControllerType.SIMPLE_HEURISTIC:
        return SimpleHeuristicController()
    elif controller_type == ControllerType.SIMULATION_PLANNER:
        return SimulationGuidedPlanner(forecast_budget=forecast_budget)
    elif controller_type == ControllerType.DIRECT_LLM:
        return DirectLLMController()
    elif controller_type == ControllerType.REFINEMENT_LLM:
        return RefinementLLMController(max_rounds=max_rounds)
    else:
        raise ValueError(f"Unknown controller type: {controller_type}")


class DisturbanceExecutionError(RuntimeError):
    """Raised when physical disturbance injection fails or encounters numerical solver breakdown."""
    def __init__(self, message: str, step_idx: int, line_id: int, action: str, original_exc: Optional[Exception] = None):
        super().__init__(message)
        self.step_idx = step_idx
        self.line_id = line_id
        self.action = action
        self.original_exc = original_exc


class ExperimentRunner:
    """Executes strictly instrumented head-to-head grid control experiments."""

    def __init__(self, adapter: Optional[Grid2OpAdapter] = None):
        self.adapter = adapter or Grid2OpAdapter()
        self._run_lock = threading.Lock()

    def run_experiment(self, req: ExperimentRunRequest) -> Tuple[ExperimentRecord, ReplayData]:
        with self._run_lock:
            return self._run_experiment(req)

    def _run_experiment(self, req: ExperimentRunRequest) -> Tuple[ExperimentRecord, ReplayData]:
        scenario = get_scenario(req.scenario_id)
        seed = req.seed if req.seed is not None else scenario.seed
        max_steps = req.max_steps if req.max_steps is not None else scenario.max_steps

        controller = instantiate_controller(
            controller_type=req.controller_type,
            forecast_budget=req.forecast_budget,
            max_rounds=req.max_proposals_per_step
        )
        controller.reset()

        obs = self.adapter.reset_chronic(chronic_id=scenario.chronic_id, seed=seed)

        start_time = time.perf_counter()
        steps: List[StepObservation] = []
        invalid_actions = 0
        actions_summary = []

        # Record initial step 0 observation
        init_step = self.adapter.observation_to_step(
            obs=obs,
            step_idx=0,
            action_taken=ActionProposal(action_type=ActionType.NOOP, rationale="Initial state at chronic start"),
            reward=0.0,
            done=False
        )
        steps.append(init_step)

        disturbances_by_step = {}
        for disturbance in scenario.disturbances:
            if disturbance.step in disturbances_by_step:
                raise ValueError(
                    f"Scenario {scenario.id} schedules multiple disturbances at step {disturbance.step}. "
                    "Each disturbance consumes one environment step and must use its own timestep."
                )
            disturbances_by_step[disturbance.step] = disturbance
        env = self.adapter.env

        for step_idx in range(1, max_steps + 1):
            # 1. Scheduled physical disturbance. One env.step per step index.
            # A failure here must abort the episode. Swallowing it would publish
            # a trajectory that never applied the scenario's disturbance.
            if step_idx in disturbances_by_step:
                dist = disturbances_by_step[step_idx]
                if dist.line_id < 0 or dist.line_id >= env.n_line:
                    raise ValueError(
                        f"Invalid disturbance at step {step_idx}: Line {dist.line_id} is out of bounds (0..{env.n_line - 1})."
                    )

                if dist.action == "disconnect":
                    fault_act = env.action_space({"set_line_status": [(dist.line_id, -1)]})
                    action_desc = "forced offline"
                elif dist.action == "reconnect":
                    fault_act = env.action_space({"set_line_status": [(dist.line_id, 1)]})
                    action_desc = "reconnected online"
                else:
                    raise ValueError(f"Unsupported disturbance action: {dist.action}")

                try:
                    obs, reward, done, info = env.step(fault_act)
                except Exception as exc:
                    raise DisturbanceExecutionError(
                        f"Disturbance execution failed at step {step_idx} for line {dist.line_id}: {exc}",
                        step_idx=step_idx,
                        line_id=dist.line_id,
                        action=dist.action,
                        original_exc=exc,
                    ) from exc

                if info.get("is_illegal") or info.get("is_ambiguous"):
                    invalid_actions += 1
                actions_summary.append(f"Step {step_idx}: Physical disturbance: Line {dist.line_id} {action_desc}.")

                step_obs = self.adapter.observation_to_step(
                    obs=obs,
                    step_idx=step_idx,
                    action_taken=ActionProposal(
                        action_id=f"D{dist.line_id}",
                        action_type=ActionType.SWITCH_LINE,
                        target_id=dist.line_id,
                        rationale=f"Exogenous physical disturbance: Line {dist.line_id} {action_desc}.",
                        exogenous=True,
                    ),
                    reward=reward,
                    done=done,
                    done_reason="Blackout triggered by external disturbance" if done else None,
                    fallback_used=False
                )
                steps.append(step_obs)
                if done:
                    break
                continue

            # 2. Controller decision cycle
            candidates = self.adapter.get_candidate_actions(obs)
            candidate_ids = {c.action_id.upper() for c in candidates}

            proposal, proposal_records = controller.act(
                observation=obs,
                candidates=candidates,
                adapter=self.adapter,
                step_idx=step_idx
            )

            is_malformed = (
                getattr(controller, "unknown_action_detected", False)
                or proposal.action_id == "INVALID"
                or (proposal.action_id is not None and proposal.action_id.upper() not in candidate_ids)
            )

            g2op_action, is_valid = self.adapter.create_grid2op_action(proposal)
            if is_malformed or not is_valid:
                invalid_actions += 1

            # Step physical environment exactly once
            obs, reward, done, info = env.step(g2op_action)
            if info.get("is_illegal") or info.get("is_ambiguous"):
                invalid_actions += 1

            actual_max_rho = float(np.max(obs.rho)) if len(obs.rho) > 0 else 0.0
            forecast_verif = build_forecast_verification(
                proposal=proposal,
                proposal_records=proposal_records,
                actual_max_rho=actual_max_rho,
                actual_done=bool(done),
            )

            done_reason = None
            if done:
                exc_list = info.get("exception", [])
                done_reason = f"Grid collapsed: {exc_list[0] if exc_list else 'thermal cascade or power flow divergence'}"

            step_obs = self.adapter.observation_to_step(
                obs=obs,
                step_idx=step_idx,
                action_taken=proposal,
                reward=reward,
                done=done,
                done_reason=done_reason,
                fallback_used=controller.fallback_used
            )
            step_obs.proposals_history = proposal_records
            step_obs.forecast_verification = forecast_verif
            steps.append(step_obs)

            if proposal.action_type != ActionType.NOOP:
                actions_summary.append(f"Step {step_idx} ({req.controller_type.value}): {proposal.rationale}")

            if done:
                break

        exec_time_ms = (time.perf_counter() - start_time) * 1000.0

        provenance = self.adapter.get_provenance_metadata(
            max_steps=max_steps,
            disturbances=scenario.disturbances
        )

        metrics = compute_metrics(
            steps=steps,
            max_steps=max_steps,
            execution_time_ms=exec_time_ms,
            resource_usage=controller.resource_usage,
            invalid_actions=invalid_actions,
            fallback_used=controller.fallback_used
        )

        exp_id = f"exp_{req.scenario_id}_{req.controller_type.value}_{uuid.uuid4().hex[:6]}"
        topology = self.adapter.get_topology()

        record = ExperimentRecord(
            id=exp_id,
            scenario_id=req.scenario_id,
            controller_type=req.controller_type,
            timestamp=datetime.now(timezone.utc).isoformat(),
            provenance=provenance,
            metrics=metrics,
            actions_summary=actions_summary,
            forecast_budget=req.forecast_budget,
            max_proposals_per_step=req.max_proposals_per_step,
            candidate_catalog_limit=8,
        )

        replay = build_replay_data(
            experiment_id=exp_id,
            scenario_id=req.scenario_id,
            controller_type=req.controller_type,
            provenance=provenance,
            topology=topology,
            metrics=metrics,
            steps=steps
        )

        save_experiment_record(record, replay)
        return record, replay
