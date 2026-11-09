from backend.app.evaluation.runner import ExperimentRunner
from backend.app.lab.sandbox_policy import apply_policy, regression_reason
from backend.app.schemas import ActionProposal, ActionType, ControllerType, ExperimentRunRequest


def test_regression_reason_rejects_lost_survival_and_shorter_horizon():
    assert regression_reason(
        baseline_survived=True,
        baseline_steps=8,
        patched_survived=False,
        patched_steps=3,
    )
    assert regression_reason(
        baseline_survived=False,
        baseline_steps=4,
        patched_survived=False,
        patched_steps=2,
    )
    assert regression_reason(
        baseline_survived=True,
        baseline_steps=4,
        patched_survived=True,
        patched_steps=4,
    ) is None


def test_illegal_policy_action_is_rejected_without_being_called_legal():
    runner = ExperimentRunner()
    request = ExperimentRunRequest(
        scenario_id="dev_chronic_0001_congest",
        controller_type=ControllerType.NOOP,
        max_steps=1,
        seed=42,
    )
    result = apply_policy(
        runner,
        request,
        step=1,
        forced=ActionProposal(
            action_id="A99",
            action_type=ActionType.SWITCH_LINE,
            target_id=3,
            rationale="Outside the catalog.",
        ),
    )
    assert result.accepted is False
    assert "legal candidate catalog" in (result.rejection_reason or "")


def test_noop_policy_on_a_surviving_scenario_is_not_a_regression():
    runner = ExperimentRunner()
    request = ExperimentRunRequest(
        scenario_id="dev_chronic_0001_congest",
        controller_type=ControllerType.NOOP,
        max_steps=3,
        seed=42,
    )
    result = apply_policy(
        runner,
        request,
        step=1,
        forced=ActionProposal(action_id="A0", action_type=ActionType.NOOP, rationale="Force do-nothing once."),
    )
    assert result.accepted is True
    assert result.forced_action_id == "A0"
    assert result.survived is True
