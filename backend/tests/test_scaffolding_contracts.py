"""Unit and integration tests for extensible simulator and controller adapter contracts."""

import pytest
import numpy as np

from backend.app.schemas import (
    ActionProposal,
    ActionType,
    CandidateAction,
    GridTopology,
    ResourceUsage,
    StepObservation,
)
from backend.app.controllers.noop import NoopController
from backend.app.controllers.simple_heuristic import SimpleHeuristicController
from backend.app.controllers.simulation_planner import SimulationGuidedPlanner
from backend.app.simulator.grid2op_adapter import Grid2OpAdapter
from backend.app.scaffolding.contracts.adapters import (
    SimulatorAdapterContract,
    GridControllerContract,
    Grid2OpSimulatorAdapter,
    GridControllerAdapter,
)


def test_simulator_adapter_protocol_runtime_check():
    """Verify runtime protocol checkability for SimulatorAdapterContract."""
    sim_adapter = Grid2OpSimulatorAdapter()
    assert isinstance(sim_adapter, SimulatorAdapterContract)

    # Incomplete class missing 'step' and 'reset' must fail runtime check
    class IncompleteSimulator:
        def get_topology(self):
            return None

    assert not isinstance(IncompleteSimulator(), SimulatorAdapterContract)


def test_grid_controller_protocol_runtime_check():
    """Verify runtime protocol checkability for GridControllerContract."""
    noop = NoopController()
    adapted_noop = GridControllerAdapter(noop)
    assert isinstance(adapted_noop, GridControllerContract)

    # Class missing 'get_resource_usage'
    class MissingTelemetryController:
        name = "test"
        controller_type = "custom"
        def act(self, obs, cands):
            return ActionProposal(action_type=ActionType.NOOP), []
        def reset(self):
            pass

    assert not isinstance(MissingTelemetryController(), GridControllerContract)


def test_grid2op_simulator_adapter_lifecycle():
    """Verify complete reset, candidate generation, step, and topology lifecycle."""
    adapter = Grid2OpSimulatorAdapter()
    try:
        init_obs = adapter.reset(scenario_id="dev_chronic_0001_congest")
        assert isinstance(init_obs, StepObservation)
        assert init_obs.step == 0
        assert init_obs.done is False
        assert len(init_obs.line_rhos) == 20

        # Topology verification
        topo = adapter.get_topology()
        assert isinstance(topo, GridTopology)
        assert topo.n_sub == 14
        assert topo.n_line == 20

        # Candidates verification
        candidates = adapter.get_candidates(max_candidates=5)
        assert len(candidates) >= 1
        assert candidates[0].action_id == "A0"
        assert candidates[0].action_type == ActionType.NOOP

        # Step physical environment
        next_step, reward, done, info = adapter.step(
            ActionProposal(action_type=ActionType.NOOP, rationale="Maintain baseline")
        )
        assert isinstance(next_step, StepObservation)
        assert next_step.step == 1
        assert isinstance(reward, float)
        assert isinstance(done, bool)
        assert isinstance(info, dict)
    finally:
        adapter.close()


def test_grid_controller_adapter_execution():
    """Verify controller adapter wrapping existing controllers and delegating execution."""
    raw_planner = SimulationGuidedPlanner(forecast_budget=3)
    controller = GridControllerAdapter(raw_planner)

    assert "Simulation-Guided" in controller.name
    assert controller.controller_type == "simulation_planner"

    # Reset controller
    controller.reset()
    usage = controller.get_resource_usage()
    assert isinstance(usage, ResourceUsage)
    assert usage.simulation_calls == 0

    # Execute action through contract
    sim_adapter = Grid2OpSimulatorAdapter()
    try:
        sim_adapter.reset(scenario_id="dev_chronic_0001_congest")
        candidates = sim_adapter.get_candidates(max_candidates=4)
        proposal, records = controller.act(
            observation=sim_adapter.current_obs,
            candidates=candidates,
            adapter=sim_adapter.raw_adapter,
            step_idx=1,
        )
        assert isinstance(proposal, ActionProposal)
        assert isinstance(records, list)

        post_usage = controller.get_resource_usage()
        assert post_usage.simulation_calls >= 0
    finally:
        sim_adapter.close()
