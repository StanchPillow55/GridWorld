import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.app.lab.scoreboard import (
    USER_AUTHORIZED_SEALED_EVAL,
    SealedEvaluationUnauthorized,
    evaluate_sealed,
    matched_comparison_contract,
)
from backend.app.schemas import ResourceUsage

REGISTERED_MANIFEST_HASH = "550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60"


def test_matched_contract_keeps_direct_llm_unmatched():
    contract = matched_comparison_contract()
    assert "simulation_planner" in contract["matched_controllers"]
    assert "direct_llm" in contract["unmatched_controllers"]
    assert "direct_llm" not in contract["matched_controllers"]
    assert contract["resource_vector"] == ["forecasts", "model_calls", "tokens", "wall_time_ms"]
    assert contract["forecasts_are"] == "simulation_calls"
    assert "tokens" in contract["resource_vector"]


def test_sealed_evaluation_is_refused_and_does_not_change_the_manifest():
    manifest = Path("studies/sealed/manifest.json")
    before = hashlib.sha256(manifest.read_bytes()).hexdigest()
    with pytest.raises(SealedEvaluationUnauthorized):
        evaluate_sealed(authorization="", discovery_closed=False)
    with pytest.raises(SealedEvaluationUnauthorized):
        evaluate_sealed(authorization="builder-token", discovery_closed=True)
    after = hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert before == after
    assert before == Path("studies/sealed/manifest.sha256").read_text(encoding="utf-8").strip()
    assert before == REGISTERED_MANIFEST_HASH


class _RejectingRunner:
    def run_experiment(self, request):
        raise AssertionError("default sealed path must not call ExperimentRunner")


def _fake_metrics():
    usage = ResourceUsage(simulation_calls=4, model_calls=0, prompt_tokens=0, completion_tokens=0, total_tokens=0)
    metrics = SimpleNamespace(
        survived=True,
        survival_steps=10,
        max_steps=10,
        peak_line_utilization=0.5,
        execution_time_ms=1.25,
        fallback_used=False,
        resource_usage=usage,
    )
    return SimpleNamespace(metrics=metrics)


class _RecordingRunner:
    def __init__(self):
        self.calls = []

    def run_experiment(self, request):
        self.calls.append(request)
        return _fake_metrics(), None


def test_default_sealed_path_still_refuses():
    manifest = Path("studies/sealed/manifest.json")
    before = hashlib.sha256(manifest.read_bytes()).hexdigest()
    recorded = Path("studies/sealed/manifest.sha256").read_text(encoding="utf-8").strip()
    with pytest.raises(SealedEvaluationUnauthorized):
        evaluate_sealed(runner=_RejectingRunner())
    with pytest.raises(SealedEvaluationUnauthorized):
        evaluate_sealed(authorization="", discovery_closed=False, runner=_RejectingRunner())
    with pytest.raises(SealedEvaluationUnauthorized):
        evaluate_sealed(authorization="builder-token", discovery_closed=True, runner=_RejectingRunner())
    with pytest.raises(SealedEvaluationUnauthorized):
        evaluate_sealed(
            authorization=USER_AUTHORIZED_SEALED_EVAL,
            discovery_closed=True,
            runner=_RejectingRunner(),
        )
    with pytest.raises(SealedEvaluationUnauthorized):
        evaluate_sealed(
            authorization=USER_AUTHORIZED_SEALED_EVAL,
            discovery_closed=True,
            manifest_hash="0" * 64,
            runner=_RejectingRunner(),
        )
    with pytest.raises(SealedEvaluationUnauthorized):
        evaluate_sealed(
            authorization=USER_AUTHORIZED_SEALED_EVAL,
            discovery_closed=False,
            manifest_hash=recorded,
            runner=_RejectingRunner(),
        )
    after = hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert before == after == REGISTERED_MANIFEST_HASH


def test_authorized_sealed_eval_uses_the_manifest_and_a_supplied_runner():
    manifest_path = Path("studies/sealed/manifest.json")
    before = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    recorded = Path("studies/sealed/manifest.sha256").read_text(encoding="utf-8").strip()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    runner = _RecordingRunner()
    result = evaluate_sealed(
        authorization=USER_AUTHORIZED_SEALED_EVAL,
        discovery_closed=True,
        manifest_hash=recorded,
        runner=runner,
        include_direct_llm=False,
    )
    expected_ids = [row["scenario_id"] for row in manifest["sealed_scenarios"]]
    assert [call.scenario_id for call in runner.calls[0::2]] == expected_ids
    assert [call.controller_type.value for call in runner.calls] == [
        value
        for _scenario in expected_ids
        for value in ("simulation_planner", "noop")
    ]
    assert all(call.forecast_budget == 5 and call.catalog_cap == 8 for call in runner.calls)
    assert all(call.seed == 42 and call.max_steps == 10 for call in runner.calls)
    assert result["manifest_hash"] == REGISTERED_MANIFEST_HASH
    assert result["manifest_difference"] is None
    assert result["direct_llm_status"] == "omitted: not requested"
    assert [row.scenario_id for row in result["rows"]] == expected_ids
    assert all(row.classification == "planner_survived" for row in result["rows"])
    vector = result["rows"][0].planner_resources
    assert (vector.forecasts, vector.model_calls, vector.tokens, vector.wall_time_ms) == (4, 0, 0, 1.25)
    after = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    assert before == after == REGISTERED_MANIFEST_HASH
