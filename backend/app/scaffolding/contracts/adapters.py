"""Adapter contracts decoupling numerical power-flow simulators and autonomous grid controllers."""

from typing import Any, Dict, List, Optional, Protocol, Tuple, runtime_checkable
import inspect

from backend.app.schemas import (
    ActionProposal,
    ActionType,
    CandidateAction,
    GridTopology,
    ProposalRoundRecord,
    ResourceUsage,
    StepObservation,
)
from backend.app.simulator.grid2op_adapter import Grid2OpAdapter
from backend.app.simulator.scenarios import get_scenario


@runtime_checkable
class SimulatorAdapterContract(Protocol):
    """Runtime-checkable protocol defining the standard interface for power grid simulators."""

    def reset(self, scenario_id: Optional[str] = None, **kwargs: Any) -> StepObservation:
        """Reset the simulator environment to initial state and return initial StepObservation."""
        ...

    def step(
        self, action_proposal: ActionProposal
    ) -> Tuple[StepObservation, float, bool, Dict[str, Any]]:
        """Advance the simulation by applying an action proposal.

        Returns:
            (step_observation, reward, done, info_dict)
        """
        ...

    def get_topology(self) -> GridTopology:
        """Return standardized electrical grid topology."""
        ...

    def get_candidates(self, max_candidates: int = 8) -> List[CandidateAction]:
        """Return discrete candidate actions available in current state."""
        ...

    def close(self) -> None:
        """Cleanly release simulator environment and solver backend."""
        ...


@runtime_checkable
class GridControllerContract(Protocol):
    """Runtime-checkable protocol defining the standard interface for autonomous grid controllers."""

    name: str
    controller_type: str

    def act(
        self,
        observation: Any,
        candidates: List[CandidateAction],
        adapter: Optional[Any] = None,
        step_idx: int = 1,
    ) -> Tuple[ActionProposal, List[ProposalRoundRecord]]:
        """Compute and return an action proposal alongside round execution records."""
        ...

    def reset(self) -> None:
        """Reset controller internal state, telemetry, and cache before an episode."""
        ...

    def get_resource_usage(self) -> ResourceUsage:
        """Return resource usage telemetry accumulated during control execution."""
        ...


class Grid2OpSimulatorAdapter:
    """Concrete wrapper adapting Grid2OpAdapter to satisfy SimulatorAdapterContract."""

    def __init__(
        self,
        adapter: Optional[Grid2OpAdapter] = None,
        env_name: str = "l2rpn_case14_sandbox",
    ):
        self.env_name = env_name
        self.adapter = adapter if adapter is not None else Grid2OpAdapter(env_name=env_name)
        self._obs: Any = None
        self._step_idx: int = 0
        self._last_step_obs: Optional[StepObservation] = None

    def reset(
        self,
        scenario_id: Optional[str] = None,
        chronic_id: Optional[int] = None,
        seed: Optional[int] = None,
        **kwargs: Any,
    ) -> StepObservation:
        """Reset simulator using scenario_id or direct chronic_id/seed parameters."""
        cid = chronic_id if chronic_id is not None else 0
        s = seed if seed is not None else 42

        if scenario_id is not None:
            try:
                scenario_cfg = get_scenario(scenario_id)
                cid = scenario_cfg.chronic_id
                s = scenario_cfg.seed
            except Exception:
                pass

        self._obs = self.adapter.reset_chronic(chronic_id=cid, seed=s)
        self._step_idx = 0

        initial_proposal = ActionProposal(
            action_type=ActionType.NOOP,
            rationale="Initial state at chronic start",
        )
        self._last_step_obs = self.adapter.observation_to_step(
            obs=self._obs,
            step_idx=0,
            action_taken=initial_proposal,
            reward=0.0,
            done=False,
        )
        return self._last_step_obs

    def step(
        self, action_proposal: ActionProposal
    ) -> Tuple[StepObservation, float, bool, Dict[str, Any]]:
        """Convert action proposal to Grid2Op action, step physical env, and return StepObservation."""
        if self._obs is None:
            self.reset()

        g2op_action, is_valid = self.adapter.create_grid2op_action(action_proposal)
        next_obs, reward, done, info = self.adapter.env.step(g2op_action)
        self._step_idx += 1
        self._obs = next_obs

        done_reason = None
        if done:
            exc_list = info.get("exception", [])
            done_reason = f"Grid collapsed: {exc_list[0] if exc_list else 'thermal cascade or power flow divergence'}"

        step_obs = self.adapter.observation_to_step(
            obs=next_obs,
            step_idx=self._step_idx,
            action_taken=action_proposal,
            reward=reward,
            done=done,
            done_reason=done_reason,
            fallback_used=False,
        )
        self._last_step_obs = step_obs
        return step_obs, float(reward), bool(done), info

    def get_topology(self) -> GridTopology:
        """Return cached or extracted network topology."""
        return self.adapter.get_topology()

    def get_candidates(self, max_candidates: int = 8) -> List[CandidateAction]:
        """Generate legal candidate action catalog based on current observation."""
        if self._obs is None:
            self.reset()
        return self.adapter.get_candidate_actions(self._obs, max_candidates=max_candidates)

    def close(self) -> None:
        """Safely close underlying Grid2Op environment."""
        self.adapter.close()

    @property
    def raw_adapter(self) -> Grid2OpAdapter:
        return self.adapter

    @property
    def current_obs(self) -> Any:
        return self._obs

    @property
    def step_idx(self) -> int:
        return self._step_idx


class GridControllerAdapter:
    """Concrete wrapper adapting any BaseController or custom controller to GridControllerContract."""

    def __init__(self, controller: Any):
        self.controller = controller

    @property
    def name(self) -> str:
        return getattr(self.controller, "name", "anonymous_controller")

    @property
    def controller_type(self) -> str:
        ctrl_type = getattr(self.controller, "controller_type", "custom")
        if hasattr(ctrl_type, "value"):
            return str(ctrl_type.value)
        return str(ctrl_type)

    def act(
        self,
        observation: Any,
        candidates: List[CandidateAction],
        adapter: Optional[Any] = None,
        step_idx: int = 1,
    ) -> Tuple[ActionProposal, List[ProposalRoundRecord]]:
        """Invoke wrapped controller act method handling parameter variations."""
        sig = inspect.signature(self.controller.act)
        param_count = len(sig.parameters)

        if param_count <= 2:
            return self.controller.act(observation, candidates)
        elif param_count == 3:
            return self.controller.act(observation, candidates, adapter)
        else:
            return self.controller.act(observation, candidates, adapter, step_idx)

    def reset(self) -> None:
        """Invoke wrapped controller reset."""
        if hasattr(self.controller, "reset") and callable(self.controller.reset):
            self.controller.reset()

    def get_resource_usage(self) -> ResourceUsage:
        """Retrieve resource usage from wrapped controller."""
        if hasattr(self.controller, "get_resource_usage") and callable(
            self.controller.get_resource_usage
        ):
            return self.controller.get_resource_usage()
        if hasattr(self.controller, "resource_usage") and isinstance(
            self.controller.resource_usage, ResourceUsage
        ):
            return self.controller.resource_usage
        return ResourceUsage()

    @property
    def raw_controller(self) -> Any:
        return self.controller

    def __getattr__(self, name: str) -> Any:
        return getattr(self.controller, name)
