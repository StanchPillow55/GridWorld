"""Regressions for defects found by independent re-execution.

These tests encode the original failing behavior. They do not score held-out
chronics and they do not rewrite recorded experiment files.
"""

import json
from pathlib import Path

import numpy as np
import pytest

from backend.app.controllers.base import BaseController
from backend.app.controllers.direct_llm import DirectLLMController
from backend.app.controllers.llm_client import LLMJsonClient
from backend.app.controllers.refinement_llm import RefinementLLMController
from backend.app.controllers.selection import better_forecast
from backend.app.controllers.simulation_planner import SimulationGuidedPlanner
from backend.app.evaluation.metrics import build_forecast_verification, compute_metrics
from backend.app.evaluation.replay import reproduce_trajectory_in_fresh_env
from backend.app.evaluation.runner import ExperimentRunner
from backend.app.schemas import (
    ActionProposal,
    ActionType,
    CandidateAction,
    ControllerType,
    ExperimentRunRequest,
    ProposalRoundRecord,
    ReplayData,
    ResourceUsage,
    ScenarioDisturbance,
    StepObservation,
)
from backend.app.simulator import scenarios


def _step(index, rhos, done=False, forecast=None):
    values = [float(rho) for rho in rhos]
    return StepObservation(
        step=index,
        max_rho=max(values) if values else 0.0,
        mean_rho=float(np.mean(values)) if values else 0.0,
        line_rhos=values,
        line_status=[True] * len(values),
        total_load_mw=100.0,
        total_gen_mw=100.0,
        action_taken=ActionProposal(action_type=ActionType.NOOP, rationale="test"),
        reward=0.0,
        done=done,
        forecast_verification=forecast,
    )


def test_missing_forecasts_are_not_scored_as_perfect():
    metrics = compute_metrics(
        steps=[_step(0, [0.5, 0.2]), _step(1, [0.5, 0.2])],
        max_steps=1,
        execution_time_ms=1.0,
        resource_usage=ResourceUsage(),
    )
    assert metrics.forecast_mean_absolute_error is None
    assert metrics.survived is True
    assert metrics.hard_failure is False


def test_blackout_on_the_final_step_is_a_hard_failure():
    steps = [
        _step(0, [1.02, 0.4]),
        _step(1, [1.02, 0.4]),
        _step(2, [1.01, 0.4]),
        _step(3, [0.0, 0.0], done=True),
    ]
    metrics = compute_metrics(steps, max_steps=3, execution_time_ms=1.0, resource_usage=ResourceUsage())
    assert metrics.survival_steps == 3
    assert metrics.survived is False
    assert metrics.hard_failure is True
    # The zeroed game-over vector must not pull mean loading down.
    assert metrics.mean_line_utilization == pytest.approx((1.02 + 0.4 + 1.02 + 0.4 + 1.01 + 0.4) / 6, abs=1e-4)
    assert metrics.overload_violations == 3


def test_forecast_verification_rejects_mismatched_and_nonphysical_records():
    executed = ActionProposal(action_id="A1", action_type=ActionType.SWITCH_LINE, target_id=4)
    surviving = ProposalRoundRecord(
        round_index=1,
        action_id="A1",
        action_type=ActionType.SWITCH_LINE,
        target_id=4,
        rationale="toggle",
        simulated_max_rho=0.91,
        simulated_done=False,
        feedback="ok",
        selected=True,
    )
    verified = build_forecast_verification(executed, [surviving], actual_max_rho=0.93, actual_done=False)
    assert verified is not None
    assert verified.forecast_error == pytest.approx(0.02, abs=1e-6)

    collapsed = surviving.model_copy(update={"simulated_done": True, "simulated_max_rho": 0.0})
    assert build_forecast_verification(executed, [collapsed], 0.0, True) is None

    other = surviving.model_copy(update={"action_id": "A0", "action_type": ActionType.NOOP, "target_id": None})
    assert build_forecast_verification(executed, [other], 0.93, False) is None
    assert build_forecast_verification(executed, [surviving, surviving], 0.93, False) is None
    assert build_forecast_verification(executed, [surviving], 0.0, True) is None


def test_better_forecast_does_not_use_the_current_observation_as_a_forecast():
    # Current observed rho is 0.80. Noop forecasts 0.90. The alternate forecasts 0.85.
    # 0.85 does not beat the observation, but it is the better forecast.
    assert better_forecast(0.85, False, None, True) is True
    assert better_forecast(0.90, False, 0.85, False) is False
    assert better_forecast(0.0, True, None, True) is False
    assert better_forecast(1.5, False, None, True) is True
    assert better_forecast(1.8, False, 1.5, False) is False


class _ScriptedObservation:
    def __init__(self, current_rho, outcomes):
        self.rho = np.array([current_rho], dtype=float)
        self._outcomes = list(outcomes)

    def simulate(self, _action, time_step=1):
        rho, done = self._outcomes.pop(0)

        class _Sim:
            pass

        simulated = _Sim()
        simulated.rho = np.array([rho], dtype=float)
        return simulated, 0.0, done, {}


class _IdentityAdapter:
    def create_grid2op_action(self, proposal):
        return proposal, True


def test_planner_selects_the_lowest_surviving_forecast_not_the_current_rho():
    candidates = [
        CandidateAction(action_id="A0", action_type=ActionType.NOOP, description="Do nothing."),
        CandidateAction(action_id="A1", action_type=ActionType.SWITCH_LINE, target_id=4, description="Toggle line 4."),
    ]
    # Both forecasts are worse than the current 0.80 observation. A1 is still the better forecast.
    observation = _ScriptedObservation(0.80, [(0.90, False), (0.85, False)])
    proposal, rounds = SimulationGuidedPlanner(forecast_budget=2).act(
        observation, candidates, _IdentityAdapter(), step_idx=1
    )
    assert proposal.action_id == "A1"
    assert [record.selected for record in rounds] == [False, True]
    assert rounds[1].simulated_max_rho == pytest.approx(0.85, abs=1e-6)


def test_planner_prefers_a_surviving_overload_to_a_blackout_forecast():
    candidates = [
        CandidateAction(action_id="A0", action_type=ActionType.NOOP, description="Do nothing."),
        CandidateAction(action_id="A1", action_type=ActionType.SWITCH_LINE, target_id=9, description="Toggle line 9."),
    ]
    observation = _ScriptedObservation(1.017, [(0.0, True), (1.781, False)])
    proposal, rounds = SimulationGuidedPlanner(forecast_budget=2).act(
        observation, candidates, _IdentityAdapter(), step_idx=3
    )
    assert proposal.action_id == "A1"
    assert rounds[0].selected is False
    assert rounds[1].selected is True
    assert rounds[0].simulated_done is True


def _fixture_noop_replay() -> ReplayData:
    payload = json.loads(Path("experiments/fixtures/committed_baseline_vs_llm_experiment.json").read_text())
    return ReplayData.model_validate(payload["controllers"][0]["replay"])


def test_recorded_blackout_replay_rejects_a_fabricated_continuation():
    recorded = _fixture_noop_replay()
    reproducible, divergence = reproduce_trajectory_in_fresh_env(recorded)
    assert reproducible is True
    assert divergence < 1e-4

    continued = recorded.model_copy(deep=True)
    fabricated = continued.steps[-1].model_copy(deep=True)
    fabricated.step += 1
    fabricated.done = False
    fabricated.max_rho = 0.42
    continued.steps.append(fabricated)
    assert reproduce_trajectory_in_fresh_env(continued)[0] is False

    flipped = recorded.model_copy(deep=True)
    flipped.steps[-1].done = False
    assert reproduce_trajectory_in_fresh_env(flipped)[0] is False

    rewarded = recorded.model_copy(deep=True)
    rewarded.steps[1].reward = rewarded.steps[1].reward + 25.0
    assert reproduce_trajectory_in_fresh_env(rewarded)[0] is False

    line_loading = recorded.model_copy(deep=True)
    line_loading.steps[1].line_rhos[3] = line_loading.steps[1].line_rhos[3] + 0.2
    assert reproduce_trajectory_in_fresh_env(line_loading)[0] is False


def test_committed_fixture_replays_reexecute():
    payload = json.loads(Path("experiments/fixtures/committed_baseline_vs_llm_experiment.json").read_text())
    assert len(payload["controllers"]) >= 2
    for entry in payload["controllers"]:
        replay = ReplayData.model_validate(entry["replay"])
        reproducible, divergence = reproduce_trajectory_in_fresh_env(replay)
        assert reproducible is True, entry["record"]["id"]
        assert divergence < 1e-3


def test_development_and_held_out_chronics_are_disjoint():
    development = list(scenarios.list_scenarios("dev"))
    held_out = list(scenarios.list_scenarios("held_out"))
    assert development and held_out
    assert {item.chronic_id for item in development}.isdisjoint({item.chronic_id for item in held_out})
    assert len({item.id for item in scenarios.BENCHMARK_SCENARIOS.values()}) == len(scenarios.BENCHMARK_SCENARIOS)
    controller_source = "\n".join(
        path.read_text(encoding="utf-8") for path in Path("backend/app/controllers").glob("*.py")
    )
    assert "heldout_" not in controller_source
    assert "held_out" not in controller_source


def test_duplicate_disturbances_on_one_step_are_rejected(monkeypatch):
    probe = scenarios.BENCHMARK_SCENARIOS["dev_chronic_0001_congest"].model_copy(deep=True)
    probe.id = "dev_duplicate_disturbance_probe"
    probe.disturbances = [
        ScenarioDisturbance(step=2, line_id=3, action="disconnect"),
        ScenarioDisturbance(step=2, line_id=4, action="disconnect"),
    ]
    monkeypatch.setitem(scenarios.BENCHMARK_SCENARIOS, probe.id, probe)
    runner = ExperimentRunner()
    with pytest.raises(ValueError, match="multiple disturbances"):
        runner.run_experiment(
            ExperimentRunRequest(scenario_id=probe.id, controller_type=ControllerType.NOOP, max_steps=4)
        )


def test_dev_disturbance_disconnect_replays_with_line_status(monkeypatch):
    probe = scenarios.BENCHMARK_SCENARIOS["dev_chronic_0001_congest"].model_copy(deep=True)
    probe.id = "dev_disturbance_probe"
    probe.disturbances = [ScenarioDisturbance(step=2, line_id=3, action="disconnect")]
    monkeypatch.setitem(scenarios.BENCHMARK_SCENARIOS, probe.id, probe)
    runner = ExperimentRunner()
    _record, replay = runner.run_experiment(
        ExperimentRunRequest(scenario_id=probe.id, controller_type=ControllerType.NOOP, max_steps=4)
    )
    disconnected = [step for step in replay.steps if step.step >= 2]
    assert disconnected
    assert all(step.line_status[3] is False for step in disconnected)
    assert _record.metrics.actions_taken == 0
    assert all(step.action_taken.exogenous for step in replay.steps if step.step == 2)
    reproducible, divergence = reproduce_trajectory_in_fresh_env(replay)
    assert reproducible is True
    assert divergence < 1e-4


def test_noop_collapse_at_horizon_is_hard_failure_and_has_no_forecast_mae():
    runner = ExperimentRunner()
    record, _replay = runner.run_experiment(
        ExperimentRunRequest(
            scenario_id="dev_chronic_0003_overload",
            controller_type=ControllerType.NOOP,
            max_steps=3,
        )
    )
    assert record.metrics.survival_steps == 3
    assert record.metrics.hard_failure is True
    assert record.metrics.survived is False
    assert record.metrics.forecast_mean_absolute_error is None
    assert record.metrics.mean_line_utilization > 0.45


class _ExcessiveRedispatch(BaseController):
    def __init__(self):
        super().__init__(name="excessive", controller_type="direct_llm")

    def act(self, observation, candidates, adapter, step_idx=1):
        return (
            ActionProposal(
                action_id="R0",
                action_type=ActionType.REDISPATCH,
                target_id=0,
                redispatch_val=5000.0,
                rationale="Request far above the generator ramp.",
            ),
            [],
        )


def test_runtime_illegal_redispatch_is_counted(monkeypatch):
    monkeypatch.setattr(
        "backend.app.evaluation.runner.instantiate_controller",
        lambda *args, **kwargs: _ExcessiveRedispatch(),
    )
    runner = ExperimentRunner()
    record, _replay = runner.run_experiment(
        ExperimentRunRequest(
            scenario_id="dev_chronic_0001_congest",
            controller_type=ControllerType.NOOP,
            max_steps=1,
        )
    )
    assert record.metrics.invalid_actions >= 1


def test_openai_failure_is_attributed_to_the_provider_that_answered(monkeypatch):
    calls = []

    class _Response:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append((url, json))
        if "api.openai.com" in url:
            return _Response(503, {})
        return _Response(
            200,
            {
                "message": {"content": "{\"action_id\": \"A0\", \"rationale\": \"hold\"}"},
                "prompt_eval_count": 4,
                "eval_count": 2,
            },
        )

    monkeypatch.setattr("backend.app.controllers.llm_client.requests.post", fake_post)
    controller = DirectLLMController(api_key="sk-test", ollama_url="http://ollama.local")

    class _Obs:
        rho = np.array([0.4, 0.2])

    proposal, _rounds = controller.act(
        _Obs(),
        [CandidateAction(action_id="A0", action_type=ActionType.NOOP, description="Do nothing.")],
        adapter=None,
    )
    assert proposal.action_id == "A0"
    assert "ollama:llama3.2:latest" in proposal.rationale
    assert "gpt-4o-mini" not in proposal.rationale
    assert controller.fallback_used is False
    ollama_payloads = [payload for url, payload in calls if "api.openai.com" not in url]
    assert ollama_payloads[0]["model"] == "llama3.2:latest"
    assert calls[0][1]["model"] == "gpt-4o-mini"


class _RhoObs:
    rho = np.array([1.02, 0.4])


def _catalog():
    return [
        CandidateAction(action_id="A0", action_type=ActionType.NOOP, description="Do nothing."),
        CandidateAction(action_id="A1", action_type=ActionType.SWITCH_LINE, target_id=4, description="Toggle line 4."),
    ]


def test_unknown_direct_llm_id_is_rejected_not_relabeled(monkeypatch):
    def fake_complete(self, messages, usage):
        self.last_provider = "ollama"
        self.last_model = "llama3.2:latest"
        usage.model_calls += 1
        return {"action_id": "A99", "rationale": "open a line that is not listed"}

    monkeypatch.setattr(LLMJsonClient, "complete_json", fake_complete)
    controller = DirectLLMController(api_key=None, ollama_url="http://ollama.local")
    proposal, rounds = controller.act(_RhoObs(), _catalog(), adapter=None)
    assert rounds == []
    assert proposal.action_type == ActionType.NOOP
    assert proposal.action_id == "INVALID"
    assert proposal.target_id is None
    assert "Rejected output" in proposal.rationale
    assert "unreachable" not in proposal.rationale.lower()
    assert controller.fallback_used is False
    assert controller.unknown_action_detected is True
    assert controller.resource_usage.simulation_calls == 0


def test_unknown_refinement_id_is_not_simulated_as_a_substitute(monkeypatch):
    def fake_complete(self, messages, usage):
        self.last_provider = "ollama"
        self.last_model = "llama3.2:latest"
        usage.model_calls += 1
        return {"action_id": "NOPE", "rationale": "not a catalog id"}

    monkeypatch.setattr(LLMJsonClient, "complete_json", fake_complete)
    controller = RefinementLLMController(api_key=None, ollama_url="http://ollama.local", max_rounds=3)
    proposal, rounds = controller.act(_RhoObs(), _catalog(), adapter=None)
    assert len(rounds) == 3
    assert all(record.feedback.startswith("Rejected:") for record in rounds)
    assert all(record.selected is False for record in rounds)
    assert controller.resource_usage.simulation_calls == 0
    assert proposal.action_type == ActionType.NOOP
    assert proposal.action_id == "INVALID"
    assert "Rejected output" in proposal.rationale
    assert controller.fallback_used is False
    assert controller.unknown_action_detected is True


def test_disturbance_exception_propagates(monkeypatch):
    probe = scenarios.BENCHMARK_SCENARIOS["dev_chronic_0001_congest"].model_copy(deep=True)
    probe.id = "dev_disturbance_exception_probe"
    probe.disturbances = [ScenarioDisturbance(step=1, line_id=3, action="disconnect")]
    monkeypatch.setitem(scenarios.BENCHMARK_SCENARIOS, probe.id, probe)
    runner = ExperimentRunner()
    real_step = runner.adapter.env.step

    def step(action):
        status = getattr(action, "line_set_status", None)
        if status is not None and int(np.min(status)) < 0:
            raise RuntimeError("disturbance backend failure")
        return real_step(action)

    monkeypatch.setattr(runner.adapter.env, "step", step)
    with pytest.raises(RuntimeError, match="disturbance backend failure"):
        runner.run_experiment(
            ExperimentRunRequest(scenario_id=probe.id, controller_type=ControllerType.NOOP, max_steps=2)
        )


def test_recorded_budgets_stay_visible_when_controllers_do_not_share_them():
    runner = ExperimentRunner()
    record, _replay = runner.run_experiment(
        ExperimentRunRequest(
            scenario_id="dev_chronic_0001_congest",
            controller_type=ControllerType.NOOP,
            max_steps=1,
            forecast_budget=5,
            max_proposals_per_step=3,
        )
    )
    assert record.forecast_budget == 5
    assert record.max_proposals_per_step == 3
    assert record.candidate_catalog_limit == 8
    assert record.metrics.resource_usage.simulation_calls == 0
    assert record.metrics.resource_usage.model_calls == 0

    from backend.app.simulator.grid2op_adapter import Grid2OpAdapter

    adapter = Grid2OpAdapter()
    try:
        obs = adapter.reset_chronic(3, seed=42)
        candidates = adapter.get_candidate_actions(obs, max_candidates=8)
        planner = SimulationGuidedPlanner(forecast_budget=5)
        planner.act(obs, candidates, adapter)
        refinement = RefinementLLMController(api_key=None, ollama_url="http://invalid-host:9999", max_rounds=3)
        refinement.act(obs, candidates, adapter)
    finally:
        adapter.close()
    assert planner.resource_usage.simulation_calls == 5
    assert 1 <= refinement.resource_usage.simulation_calls <= 3
    assert planner.resource_usage.model_calls == 0
    assert refinement.resource_usage.model_calls == 0
    assert planner.resource_usage.simulation_calls != refinement.resource_usage.simulation_calls


def test_evaluator_records_invalid_actions_metric(monkeypatch):
    """Assert that when an invalid action proposal is emitted by a controller,
    the evaluator records invalid_actions >= 1 in ExperimentMetrics,
    does NOT mark fallback_used=True, and steps Grid2Op safely as NOOP.
    """
    class _MockInvalidLLMController(DirectLLMController):
        def act(self, observation, candidates, adapter, step_idx=1):
            self.unknown_action_detected = True
            self.fallback_used = False
            return (
                ActionProposal(
                    action_id="INVALID",
                    action_type=ActionType.NOOP,
                    rationale="[Rejected] Malformed action ID 'A999' not in candidate set",
                ),
                [],
            )

    monkeypatch.setattr(
        "backend.app.evaluation.runner.instantiate_controller",
        lambda *args, **kwargs: _MockInvalidLLMController(),
    )
    runner = ExperimentRunner()
    record, replay = runner.run_experiment(
        ExperimentRunRequest(
            scenario_id="dev_chronic_0001_congest",
            controller_type=ControllerType.DIRECT_LLM,
            max_steps=2,
        )
    )
    assert record.metrics.invalid_actions >= 2
    assert record.metrics.fallback_used is False
    assert len(replay.steps) == 3
    assert all(s.action_taken.action_id == "INVALID" for s in replay.steps[1:])


def test_replay_rejects_generator_prod_p_vector_divergence():
    """Assert that divergence in generator prod_p vector triggers validation rejection."""
    payload = json.loads(Path("experiments/fixtures/committed_baseline_vs_llm_experiment.json").read_text())
    recorded = ReplayData.model_validate(payload["controllers"][0]["replay"])
    # Seed prod_p on all steps
    for step in recorded.steps:
        step.prod_p = [float(step.total_gen_mw) / 5.0] * 5
    tampered = recorded.model_copy(deep=True)
    tampered.steps[1].prod_p[0] += 0.5
    is_reproducible, _ = reproduce_trajectory_in_fresh_env(tampered)
    assert is_reproducible is False


def test_replay_rejects_load_p_vector_divergence():
    """Assert that divergence in load_p vector triggers validation rejection."""
    payload = json.loads(Path("experiments/fixtures/committed_baseline_vs_llm_experiment.json").read_text())
    recorded = ReplayData.model_validate(payload["controllers"][0]["replay"])
    for step in recorded.steps:
        step.load_p = [float(step.total_load_mw) / 11.0] * 11
    tampered = recorded.model_copy(deep=True)
    tampered.steps[1].load_p[0] += 0.5
    is_reproducible, _ = reproduce_trajectory_in_fresh_env(tampered)
    assert is_reproducible is False


def test_disturbance_out_of_bounds_rejected(monkeypatch):
    probe = scenarios.BENCHMARK_SCENARIOS["dev_chronic_0001_congest"].model_copy(deep=True)
    probe.id = "dev_oob_disturbance_probe"
    probe.disturbances = [ScenarioDisturbance(step=1, line_id=999, action="disconnect")]
    monkeypatch.setitem(scenarios.BENCHMARK_SCENARIOS, probe.id, probe)
    runner = ExperimentRunner()
    with pytest.raises(ValueError, match="out of bounds"):
        runner.run_experiment(
            ExperimentRunRequest(scenario_id=probe.id, controller_type=ControllerType.NOOP, max_steps=2)
        )


def test_disturbance_solver_failure_atomic_containment(monkeypatch):
    probe = scenarios.BENCHMARK_SCENARIOS["dev_chronic_0001_congest"].model_copy(deep=True)
    probe.id = "dev_atomic_disturbance_probe"
    probe.disturbances = [ScenarioDisturbance(step=1, line_id=3, action="disconnect")]
    monkeypatch.setitem(scenarios.BENCHMARK_SCENARIOS, probe.id, probe)
    runner = ExperimentRunner()
    real_step = runner.adapter.env.step

    def faulty_step(action):
        status = getattr(action, "line_set_status", None)
        if status is not None and int(np.min(status)) < 0:
            raise RuntimeError("numerical solver breakdown")
        return real_step(action)

    monkeypatch.setattr(runner.adapter.env, "step", faulty_step)
    from backend.app.evaluation.runner import DisturbanceExecutionError
    with pytest.raises(DisturbanceExecutionError) as exc_info:
        runner.run_experiment(
            ExperimentRunRequest(scenario_id=probe.id, controller_type=ControllerType.NOOP, max_steps=2)
        )
    assert exc_info.value.step_idx == 1
    assert exc_info.value.line_id == 3
    assert exc_info.value.action == "disconnect"
    assert issubclass(DisturbanceExecutionError, RuntimeError)


def test_replay_returns_rich_report():
    payload = json.loads(Path("experiments/fixtures/committed_baseline_vs_llm_experiment.json").read_text())
    recorded = ReplayData.model_validate(payload["controllers"][0]["replay"])
    result = reproduce_trajectory_in_fresh_env(recorded)
    assert isinstance(result, tuple)
    assert len(result) == 2
    assert result.is_reproducible is True
    assert result.max_divergence < 1e-3
    assert result.report["steps_checked"] > 0
    from backend.app.evaluation.replay import verify_replay_trajectory
    is_rep, reason, report = verify_replay_trajectory(recorded)
    assert is_rep is True
    assert "verified" in reason.lower()
    assert report["steps_checked"] > 0

