import hashlib
from pathlib import Path

import pytest

from backend.app.lab.scoreboard import SealedEvaluationUnauthorized, evaluate_sealed, matched_comparison_contract


def test_matched_contract_keeps_direct_llm_unmatched():
    contract = matched_comparison_contract()
    assert "simulation_planner" in contract["matched_controllers"]
    assert "direct_llm" in contract["unmatched_controllers"]
    assert "direct_llm" not in contract["matched_controllers"]
    assert "tokens" in contract["resource_vector"]
    assert "simulation_calls" in contract["resource_vector"]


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
