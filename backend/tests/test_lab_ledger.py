import json
from pathlib import Path
import pytest

from backend.app.lab.ledger import StudyLedger, StudyLedgerError
from backend.app.lab.schemas import (
    BudgetVector,
    CounterfactualResult,
    DiscoveryRow,
    DiscoverySpaceConfig,
    SandboxPolicyResult,
    ScoreboardEntry,
    StudyNote,
    StudyOutcome,
    StudyStatus,
)


@pytest.fixture
def temp_ledger(tmp_path):
    return StudyLedger(studies_dir=tmp_path / "studies")


@pytest.fixture
def sample_space():
    return DiscoverySpaceConfig(
        space_id="test_space_chronic1",
        domain="grid2op.l2rpn_case14_sandbox",
        env_name="l2rpn_case14_sandbox",
        chronic_id=1,
        seed=42,
        horizon=10,
        injection_step=2,
        candidate_lines=list(range(20)),
        target_controller="simulation_planner",
        baseline_controller="noop",
    )


def test_ledger_init_study(temp_ledger, sample_space):
    study_dir = temp_ledger.init_study(
        study_id="study_001_test",
        discovery_space=sample_space,
        sealed_hash="fakehash123"
    )
    assert study_dir.exists()
    assert (study_dir / "space.json").exists()
    assert (study_dir / "meta.json").exists()

    meta = json.loads((study_dir / "meta.json").read_text())
    assert meta["study_id"] == "study_001_test"
    assert meta["sealed_manifest_hash"] == "fakehash123"
    assert meta["status"] == "initialized"


def test_ledger_search_table_roundtrip(temp_ledger, sample_space):
    study_id = "study_search_test"
    temp_ledger.init_study(study_id, sample_space, "fakehash123")

    rows = []
    for line in range(5):
        rows.append(
            DiscoveryRow(
                attack_index=line,
                line_id=line,
                injection_step=2,
                planner_survival_steps=10 if line != 2 else 3,
                planner_survived=line != 2,
                planner_peak_rho=0.85 if line != 2 else 1.05,
                noop_survival_steps=10,
                noop_survived=True,
                noop_peak_rho=0.88,
                classification="non_trivial_failure" if line == 2 else "planner_survived",
                replay_divergence=0.0,
                resource_vector=BudgetVector(
                    simulation_calls=5,
                    model_calls=0,
                    wall_time_ms=15.2
                ),
                action_summary=["A0", "A1"]
            )
        )

    saved_path = temp_ledger.save_search_table(study_id, rows)
    assert saved_path.exists()

    loaded_rows = temp_ledger.get_search_table(study_id)
    assert len(loaded_rows) == 5
    assert loaded_rows[2].classification == "non_trivial_failure"
    assert loaded_rows[2].planner_survived is False
    assert loaded_rows[2].resource_vector.simulation_calls == 5


def test_ledger_counterfactuals_and_sandbox(temp_ledger, sample_space):
    study_id = "study_cf_sb_test"
    temp_ledger.init_study(study_id, sample_space, "fakehash123")

    cf_result = CounterfactualResult(
        step=2,
        original_action_id="A0",
        substituted_action_id="A4",
        original_survival_steps=3,
        substituted_survival_steps=10,
        original_peak_rho=1.028,
        substituted_peak_rho=0.991,
        delta_rho=-0.037,
        outcome="causal_candidate",
        is_positive_control=False
    )
    temp_ledger.save_counterfactuals(study_id, [cf_result])
    assert (temp_ledger._get_study_dir(study_id) / "counterfactuals.json").exists()

    sb_result = SandboxPolicyResult(
        step=2,
        forced_action_id="A4",
        survival_steps=10,
        survived=True,
        peak_rho=0.991,
        resource_vector=BudgetVector(simulation_calls=5, wall_time_ms=25.0),
        accepted=True
    )
    temp_ledger.save_sandbox(study_id, sb_result)
    assert (temp_ledger._get_study_dir(study_id) / "sandbox.json").exists()


def test_ledger_append_only_protection(temp_ledger, sample_space):
    study_id = "study_finalize_test"
    temp_ledger.init_study(study_id, sample_space, "fakehash123")

    note = StudyNote(
        study_id=study_id,
        domain="grid2op.l2rpn_case14_sandbox",
        created_at="2026-11-08T22:30:00Z",
        git_commit="c3d406e",
        discovery_space_id=sample_space.space_id,
        sealed_manifest_hash="fakehash123",
        status=StudyStatus.COMPLETED,
        outcome=StudyOutcome.NEGATIVE_RESULT,
        limitations="Standard test grid bounds."
    )
    temp_ledger.save_study_note(study_id, note)

    # Trying to re-initialize an already finalized study must fail
    with pytest.raises(StudyLedgerError):
        temp_ledger.init_study(study_id, sample_space, "fakehash123")

    # Trying to overwrite finalized note without explicit overwrite must fail
    with pytest.raises(StudyLedgerError):
        temp_ledger.save_study_note(study_id, note, overwrite=False)

    # Retrieval works
    loaded_note = temp_ledger.get_study_note(study_id)
    assert loaded_note.study_id == study_id
    assert loaded_note.outcome == StudyOutcome.NEGATIVE_RESULT


def test_ledger_list_studies(temp_ledger, sample_space):
    temp_ledger.init_study("study_alpha", sample_space, "h1")
    temp_ledger.init_study("study_beta", sample_space, "h2")

    # Sealed directory should be ignored in study listing
    (temp_ledger.studies_dir / "sealed").mkdir()

    studies = temp_ledger.list_studies()
    assert studies == ["study_alpha", "study_beta"]
