import requests

from backend.app.controllers.llm_client import LLMJsonClient
from backend.app.evaluation.runner import ExperimentRunner, IllegalInterventionError
from backend.app.schemas import (
    ActionProposal,
    ActionType,
    ActionIntervention,
    ControllerType,
    ExperimentRunRequest,
    RecordedStepAction,
    ResourceUsage,
    ScenarioConfig,
    ScenarioDisturbance,
    ScenarioSplit,
)
from backend.app.simulator.scenarios import BENCHMARK_SCENARIOS


def _dynamic_request(max_steps: int = 3) -> ExperimentRunRequest:
    scenario = ScenarioConfig(
        id="dyn_chronic1_line4_step2",
        name="Dynamic line-4 probe",
        description="Request-scoped scenario that must not enter the benchmark catalog.",
        split=ScenarioSplit.DEV,
        env_name="l2rpn_case14_sandbox",
        chronic_id=1,
        seed=42,
        max_steps=max_steps,
        disturbances=[ScenarioDisturbance(step=2, line_id=4, action="disconnect")],
    )
    return ExperimentRunRequest(
        scenario_id=scenario.id,
        scenario_config=scenario,
        controller_type=ControllerType.NOOP,
        seed=42,
        max_steps=max_steps,
        forecast_budget=5,
        catalog_cap=8,
    )


def test_dynamic_scenario_does_not_mutate_catalog_and_reproduces():
    before = {key: value.model_dump() for key, value in BENCHMARK_SCENARIOS.items()}
    runner = ExperimentRunner()
    first, first_replay = runner.run_experiment(_dynamic_request())
    second, second_replay = runner.run_experiment(_dynamic_request())

    assert set(BENCHMARK_SCENARIOS) == set(before)
    assert {key: value.model_dump() for key, value in BENCHMARK_SCENARIOS.items()} == before
    assert "dyn_chronic1_line4_step2" not in BENCHMARK_SCENARIOS
    assert first.scenario_source == "scenario_config"
    assert first.effective_scenario_id == "dyn_chronic1_line4_step2"
    assert first.candidate_catalog_limit == 8

    def signature(replay):
        return [
            (step.step, step.done, round(step.max_rho, 6), step.line_status, step.action_taken.action_id)
            for step in replay.steps
        ]

    assert signature(first_replay) == signature(second_replay)
    assert any(step.step == 2 and step.action_taken.exogenous for step in first_replay.steps)
    assert all(step.model_calls == [] for step in first_replay.steps)


def test_conflicting_scenario_identity_is_refused():
    scenario = _dynamic_request().scenario_config
    runner = ExperimentRunner()
    req = ExperimentRunRequest(
        scenario_id="dev_chronic_0001_congest",
        scenario_config=scenario,
        controller_type=ControllerType.NOOP,
        max_steps=1,
    )
    try:
        runner.run_experiment(req)
    except ValueError as exc:
        assert "ambiguous" in str(exc)
    else:
        raise AssertionError("conflicting scenario_id and scenario_config.id must be refused")
    assert "dyn_chronic1_line4_step2" not in BENCHMARK_SCENARIOS


def test_catalog_scenario_remains_the_default_path():
    runner = ExperimentRunner()
    record, replay = runner.run_experiment(ExperimentRunRequest(
        scenario_id="dev_chronic_0001_congest",
        controller_type=ControllerType.NOOP,
        max_steps=2,
    ))
    assert record.scenario_source == "catalog"
    assert record.effective_scenario_id == "dev_chronic_0001_congest"
    assert record.metrics.survival_steps >= 1
    assert replay.scenario_id == "dev_chronic_0001_congest"


def test_forecast_budget_stops_simulate_calls():
    runner = ExperimentRunner()
    record, _ = runner.run_experiment(ExperimentRunRequest(
        scenario_id="dev_chronic_0001_congest",
        controller_type=ControllerType.SIMULATION_PLANNER,
        max_steps=2,
        forecast_budget=1,
        catalog_cap=8,
    ))
    assert record.metrics.resource_usage.model_calls == 0
    assert 1 <= record.metrics.resource_usage.simulation_calls <= 2


def test_trajectory_replay_keeps_later_actions_and_reports_invalid_swap():
    runner = ExperimentRunner()
    baseline_req = ExperimentRunRequest(
        scenario_id="dev_chronic_0001_congest",
        controller_type=ControllerType.NOOP,
        max_steps=3,
        seed=42,
    )
    _, replay = runner.run_experiment(baseline_req)
    recorded = [
        RecordedStepAction(step=step.step, action=step.action_taken)
        for step in replay.steps
        if step.step > 0 and not step.action_taken.exogenous
    ]
    illegal = ActionProposal(
        action_id="NOT_A_REAL_ACTION",
        action_type=ActionType.SWITCH_LINE,
        target_id=None,
        rationale="Prescribed action that cannot be applied.",
    )
    intervened = baseline_req.model_copy(deep=True)
    intervened.action_intervention = ActionIntervention(
        mode="trajectory_replay",
        step=1,
        replacement=illegal,
        recorded_actions=recorded,
    )
    record, replay2 = runner.run_experiment(intervened)
    step1 = next(step for step in replay2.steps if step.step == 1)
    assert step1.action_taken.action_id == "NOT_A_REAL_ACTION"
    assert step1.proposed_action_invalid is True
    assert step1.physical_action == "SAFE_NOOP"
    assert record.metrics.invalid_actions >= 1
    later = [step for step in replay2.steps if step.step > 1 and not step.action_taken.exogenous]
    assert later
    assert all(step.action_taken.action_type == ActionType.NOOP for step in later)


def test_policy_intervention_rejects_action_outside_catalog():
    runner = ExperimentRunner()
    req = ExperimentRunRequest(
        scenario_id="dev_chronic_0001_congest",
        controller_type=ControllerType.NOOP,
        max_steps=2,
        action_intervention=ActionIntervention(
            mode="policy_intervention",
            step=1,
            replacement=ActionProposal(
                action_id="A99",
                action_type=ActionType.SWITCH_LINE,
                target_id=3,
                rationale="Not in the legal catalog.",
            ),
        ),
    )
    try:
        runner.run_experiment(req)
    except IllegalInterventionError as exc:
        assert "not in the legal candidate catalog" in str(exc)
    else:
        raise AssertionError("out-of-catalog policy intervention must be rejected")


def test_llm_client_records_only_a_real_call(monkeypatch):
    class _Response:
        status_code = 200
        text = "{\"action_id\": \"A0\"}"

        def json(self):
            return {
                "message": {"content": "{\"action_id\": \"A0\", \"rationale\": \"hold\"}"},
                "prompt_eval_count": 4,
                "eval_count": 2,
            }

    def fake_post(url, json=None, timeout=None):
        assert url.endswith("/api/chat")
        return _Response()

    monkeypatch.setattr(requests, "post", fake_post)
    client = LLMJsonClient(api_key=None, ollama_url="http://127.0.0.1:9")
    parsed = client.complete_json([{"role": "user", "content": "choose"}], ResourceUsage())
    assert parsed["action_id"] == "A0"
    assert len(client.events) == 1
    event = client.events[0]
    assert event["invoked"] is True
    assert event["parsed"] is True
    assert event["source"].startswith("ollama:")
    assert len(event["prompt_sha256"]) == 64
    assert "hold" in event["raw_output"]


def test_llm_client_failure_is_not_labeled_as_success(monkeypatch):
    def fake_post(url, json=None, timeout=None):
        raise OSError("connection refused")

    monkeypatch.setattr(requests, "post", fake_post)
    client = LLMJsonClient(api_key=None, ollama_url="http://127.0.0.1:9")
    usage = ResourceUsage()
    parsed = client.complete_json([{"role": "user", "content": "choose"}], usage)
    assert parsed is None
    assert usage.model_calls == 0
    assert len(client.events) == 1
    assert client.events[0]["parsed"] is False
    assert client.events[0]["raw_output"] is None
