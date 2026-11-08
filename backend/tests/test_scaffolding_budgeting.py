"""Unit and integration tests for fair controller budgeting and comparative disclosures."""

import pytest
import numpy as np

from backend.app.schemas import (
    ActionProposal,
    ActionType,
    CandidateAction,
    ControllerType,
    ExperimentMetrics,
    ExperimentRecord,
    ProvenanceMetadata,
    ResourceUsage,
)
from backend.app.controllers.simple_heuristic import SimpleHeuristicController
from backend.app.scaffolding.budgeting.budgets import (
    BudgetEnforcedControllerWrapper,
    BudgetEnforcementStatus,
    BudgetExceededError,
    ControllerBudgetConfig,
)
from backend.app.scaffolding.budgeting.disclosure import (
    ComparativeBenchmarkDisclosure,
)


def test_controller_budget_config_defaults_and_aliases():
    """Verify ControllerBudgetConfig defaults and alias translation."""
    cfg = ControllerBudgetConfig()
    assert cfg.max_total_actions == 15
    assert cfg.action_cooldown_steps == 1
    assert cfg.forecast_budget_per_step == 5
    assert cfg.max_forecast_budget_total == 50
    assert cfg.max_token_budget_total == 100000

    # Test alias inputs
    custom_cfg = ControllerBudgetConfig(
        max_actions=10,
        action_cooldown=3,
        simulation_budget_per_step=8,
        token_budget=50000,
    )
    assert custom_cfg.max_total_actions == 10
    assert custom_cfg.action_cooldown_steps == 3
    assert custom_cfg.forecast_budget_per_step == 8
    assert custom_cfg.max_token_budget_total == 50000

    # Test properties
    assert custom_cfg.max_actions == 10
    assert custom_cfg.action_cooldown == 3
    assert custom_cfg.simulation_budget_per_step == 8
    assert custom_cfg.token_budget == 50000


def test_budget_exceeded_error_attributes():
    """Verify BudgetExceededError is a RuntimeError with structured attributes."""
    err = BudgetExceededError(resource="token_budget", limit=1000, consumed=1500)
    assert isinstance(err, RuntimeError)
    assert err.resource == "token_budget"
    assert err.limit == 1000
    assert err.consumed == 1500
    assert "token_budget" in str(err)


class DummyMockController:
    """Mock controller that attempts to switch a line every turn."""

    def __init__(self):
        self.name = "DummySwitchController"
        self.controller_type = "dummy"
        self.resource_usage = ResourceUsage()
        self.fallback_used = False

    def act(self, obs, candidates, adapter=None, step_idx=1):
        return (
            ActionProposal(
                action_id="A1",
                action_type=ActionType.SWITCH_LINE,
                target_id=2,
                rationale="Attempt line switch",
            ),
            [],
        )

    def reset(self):
        self.resource_usage = ResourceUsage()


def test_budget_enforced_controller_cooldown():
    """Verify operational cooldown enforcement between consecutive actions."""
    mock_ctrl = DummyMockController()
    cfg = ControllerBudgetConfig(max_total_actions=5, action_cooldown_steps=2)
    wrapper = BudgetEnforcedControllerWrapper(mock_ctrl, budget_config=cfg, strict_mode=False)

    candidates = [
        CandidateAction(action_id="A0", action_type=ActionType.NOOP, description="NOOP"),
        CandidateAction(action_id="A1", action_type=ActionType.SWITCH_LINE, target_id=2, description="Switch 2"),
    ]

    class MockObs:
        rho = np.array([0.5, 0.5])

    # Step 1: First action permitted
    p1, _ = wrapper.act(MockObs(), candidates, step_idx=1)
    assert p1.action_type == ActionType.SWITCH_LINE
    assert wrapper.actions_taken == 1

    # Step 2: Cooldown active (elapsed 1 <= cooldown 2) -> gracefully suppressed to NOOP
    p2, _ = wrapper.act(MockObs(), candidates, step_idx=2)
    assert p2.action_type == ActionType.NOOP
    assert "Budget Enforced" in p2.rationale
    assert wrapper.actions_taken == 1  # Not incremented on suppressed action

    # Step 3: Still in cooldown (elapsed 2 <= cooldown 2) -> suppressed
    p3, _ = wrapper.act(MockObs(), candidates, step_idx=3)
    assert p3.action_type == ActionType.NOOP
    assert wrapper.actions_taken == 1

    # Step 4: Cooldown elapsed (elapsed 3 > cooldown 2) -> permitted
    p4, _ = wrapper.act(MockObs(), candidates, step_idx=4)
    assert p4.action_type == ActionType.SWITCH_LINE
    assert wrapper.actions_taken == 2


def test_budget_enforced_controller_strict_mode():
    """Verify strict_mode raises BudgetExceededError on violation."""
    mock_ctrl = DummyMockController()
    cfg = ControllerBudgetConfig(max_total_actions=1, action_cooldown_steps=1)
    wrapper = BudgetEnforcedControllerWrapper(mock_ctrl, budget_config=cfg, strict_mode=True)

    candidates = [
        CandidateAction(action_id="A1", action_type=ActionType.SWITCH_LINE, target_id=2, description="Switch 2"),
    ]

    class MockObs:
        rho = np.array([0.5])

    # Step 1: Action permitted
    p1, _ = wrapper.act(MockObs(), candidates, step_idx=1)
    assert p1.action_type == ActionType.SWITCH_LINE

    # Step 2: Cooldown active and action quota exhausted in strict mode -> raises BudgetExceededError
    with pytest.raises(BudgetExceededError):
        wrapper.act(MockObs(), candidates, step_idx=2)


def test_budget_enforced_simulation_and_model_limits():
    """Verify computational budget limits on simulation and model calls."""
    mock_ctrl = DummyMockController()
    cfg = ControllerBudgetConfig(
        forecast_budget_per_step=2,
        max_forecast_budget_total=3,
        max_model_calls_total=2,
        max_token_budget_total=500,
    )
    wrapper = BudgetEnforcedControllerWrapper(mock_ctrl, budget_config=cfg)

    # Simulation calls
    assert wrapper.check_forecast_permitted() is True
    wrapper.consume_simulation_call(count=1)
    wrapper.consume_simulation_call(count=1)
    assert wrapper.forecasts_used_this_step == 2

    # Step budget exceeded
    assert wrapper.check_forecast_permitted() is False
    with pytest.raises(BudgetExceededError):
        wrapper.consume_simulation_call(count=1)

    # Next step: step counter resets, but total approaches limit
    wrapper.forecasts_used_this_step = 0
    wrapper.consume_simulation_call(count=1)
    assert wrapper.forecasts_used_total == 3

    # Total simulation budget exhausted
    with pytest.raises(BudgetExceededError):
        wrapper.consume_simulation_call(count=1)

    # Model calls & tokens
    wrapper.consume_model_call(prompt_tokens=200, completion_tokens=100)
    assert wrapper.tokens_used_total == 300
    assert wrapper.model_calls_total == 1

    # Breaching token ceiling
    with pytest.raises(BudgetExceededError):
        wrapper.consume_model_call(prompt_tokens=150, completion_tokens=100)  # 300 + 250 > 500


def test_comparative_benchmark_disclosure_table():
    """Verify ComparativeBenchmarkDisclosure construction and Markdown table formatting."""
    record = ExperimentRecord(
        id="exp_test_001",
        scenario_id="dev_chronic_0001_congest",
        controller_type=ControllerType.SIMPLE_HEURISTIC,
        timestamp="2026-11-08T12:00:00Z",
        provenance=ProvenanceMetadata(
            timestamp_utc="2026-11-08T12:00:00Z",
            python_version="3.12.7",
            grid2op_version="1.12.6",
            backend_class="PandaPowerBackend",
            platform="Darwin",
            env_name="l2rpn_case14_sandbox",
            chronic_subpath="1",
            chronic_id=1,
            start_step=0,
            seed=101,
            max_steps=30,
            disturbances=[],
        ),
        metrics=ExperimentMetrics(
            survival_steps=30,
            max_steps=30,
            survived=True,
            hard_failure=False,
            peak_line_utilization=0.92,
            mean_line_utilization=0.65,
            overload_violations=0,
            overload_severity=0.0,
            actions_taken=3,
            invalid_actions=0,
            execution_time_ms=1200.0,
            resource_usage=ResourceUsage(
                simulation_calls=0,
                model_calls=0,
                total_tokens=0,
            ),
            fallback_used=False,
        ),
    )

    disclosure = ComparativeBenchmarkDisclosure.from_experiment_record(record)
    assert disclosure.controller_type == "simple_heuristic"
    assert disclosure.actions_taken == 3
    assert disclosure.survived is True

    # Generate Markdown comparison table
    table = ComparativeBenchmarkDisclosure.generate_comparison_table([disclosure])
    assert "Controller" in table
    assert "Actions (Used/Budg)" in table
    assert "simple_heuristic" in table
    assert "dev_chronic_0001_congest" in table
