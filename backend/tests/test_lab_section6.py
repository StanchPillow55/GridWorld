import hashlib
import json
from pathlib import Path

import pytest

from backend.app.lab.acquisition import (
    PRIOR_ALPHA,
    PRIOR_BETA,
    AcquisitionBoundaryError,
    execute_section6_cycle,
    load_acquisition_pool,
    operational_acquisition,
    select_by_uncertainty,
)
from backend.app.lab.discovery import load_discovery_space
from backend.app.lab.memory import (
    DiscoveryArchive,
    DiscoveryMemoryRow,
    learn_domain_heuristics,
    load_discovery_archive,
)
from backend.app.lab.revision import (
    HypothesisRecordError,
    append_hypothesis_record,
    generate_hypothesis,
    refine_hypotheses,
    revise,
)
from backend.app.lab.schemas import DiscoverySpaceConfig, StudyOutcome


def _row(line_id: int, classification: str, *, study_id: str = "study_synth", chronic_id: int = 1) -> DiscoveryMemoryRow:
    return DiscoveryMemoryRow(
        study_id=study_id,
        chronic_id=chronic_id,
        seed=42,
        line_id=line_id,
        injection_step=2,
        classification=classification,
        planner_survived=classification == "planner_survived",
        noop_survived=classification != "non_trivial_failure",
    )


def _space(lines, *, chronic_id: int = 1) -> DiscoverySpaceConfig:
    return DiscoverySpaceConfig(
        space_id="synthetic_section6",
        description="Labeled synthetic archive. This is not the live discovery space.",
        chronic_id=chronic_id,
        candidate_lines=list(lines),
        budgets={"forecast_budget": 5, "catalog_cap": 8},
    )


def test_synthetic_archive_picks_the_highest_variance_untested_attack():
    space = _space([0, 5])
    archive = DiscoveryArchive(rows=[_row(0, "non_trivial_failure")])
    decision = select_by_uncertainty(space, archive)
    assert decision.status == "next_trial"
    assert decision.line_id == 5
    assert decision.chronic_id == 1
    assert decision.experiment_ran is False
    assert decision.uncertainty_name == "beta_posterior_variance"
    assert decision.prior_alpha == PRIOR_ALPHA == 1.0
    assert decision.prior_beta == PRIOR_BETA == 1.0
    assert decision.epistemic_uncertainty == pytest.approx(1.0 / 12.0)

    tied = select_by_uncertainty(_space([4, 1, 3]), DiscoveryArchive(rows=[_row(3, "planner_survived")]))
    assert tied.line_id == 1


def test_selector_refuses_sealed_paths_and_sealed_chronics():
    manifest = Path("studies/sealed/manifest.json")
    before = hashlib.sha256(manifest.read_bytes()).hexdigest()
    with pytest.raises(AcquisitionBoundaryError):
        load_acquisition_pool(manifest)
    with pytest.raises(AcquisitionBoundaryError):
        load_acquisition_pool(Path("studies/proposals/development_space_expansion.md"))
    with pytest.raises(AcquisitionBoundaryError):
        operational_acquisition(Path("studies/sealed"))
    with pytest.raises(AcquisitionBoundaryError):
        select_by_uncertainty(_space([0, 5, 9], chronic_id=10), DiscoveryArchive())
    with pytest.raises(AcquisitionBoundaryError):
        select_by_uncertainty(_space([0], chronic_id=11), DiscoveryArchive())
    traffic = DiscoveryArchive(rows=[_row(1, "planner_survived", study_id="study_level3_traffic_discovery")])
    decision = select_by_uncertainty(_space([1]), traffic)
    assert decision.line_id == 1
    assert decision.reason
    assert "traffic" not in decision.reason
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == before


def test_real_discovery_space_is_exhausted_and_runs_nothing():
    manifest = Path("studies/sealed/manifest.json")
    before = hashlib.sha256(manifest.read_bytes()).hexdigest()
    decision = operational_acquisition()
    archive = load_discovery_archive()
    revision = revise(archive, forecast_cap=5)
    assert decision.status == "nothing_left_to_test"
    assert decision.line_id is None
    assert decision.experiment_ran is False
    assert "study_sealed_chronics_10_11" not in archive.study_outcomes
    assert revision.status == "no_revision"
    assert revision.forecast_cap == revision.prior_forecast_cap == 5
    with pytest.raises(ValueError):
        revise(archive, forecast_cap=6)
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == before


def test_hypothesis_refinement_appends_and_leaves_study_001_unchanged(tmp_path):
    search = Path("studies/study_001_chronic1_planner/search.json")
    before = search.read_bytes()
    archive = load_discovery_archive()
    generated = generate_hypothesis(archive)
    refined = refine_hypotheses(archive).model_dump()
    record = tmp_path / "hypotheses.json"
    append_hypothesis_record(record, generated)
    append_hypothesis_record(record, refined)
    stored = json.loads(record.read_text(encoding="utf-8"))
    assert len(stored) == 2
    assert stored[0]["rewrites_historical_classifications"] is False
    assert stored[1]["non_trivial_failure_count"] == 0
    assert search.read_bytes() == before
    with pytest.raises(HypothesisRecordError):
        append_hypothesis_record(search, generated)


def test_live_memory_stays_empty_and_a_verified_counterfactual_can_be_stored(tmp_path):
    live = learn_domain_heuristics()
    assert live.empty is True
    assert live.forecast_cap == 5
    assert live.prompt_changed is False
    assert live.catalog_changed is False
    assert live.direct_llm_sealed_losses_used is False
    assert "was not promoted" in live.statement

    studies = tmp_path / "studies"
    study = studies / "study_verified"
    study.mkdir(parents=True)
    (study / "space.json").write_text(
        json.dumps({
            "domain": "grid2op.l2rpn_case14_sandbox",
            "chronic_id": 1,
            "seed": 42,
            "injection_step": 2,
        }),
        encoding="utf-8",
    )
    (study / "counterfactuals.json").write_text(
        json.dumps([{
            "outcome": "unexplained_by_single_action",
            "survival_changed": False,
            "step": 1,
            "original_action_id": "A0",
            "substituted_action_id": "NOOP",
        }, {
            "outcome": "causal_candidate",
            "survival_changed": True,
            "step": 1,
            "original_action_id": "A4",
            "substituted_action_id": "NOOP",
            "is_positive_control": True,
        }]),
        encoding="utf-8",
    )
    stored = learn_domain_heuristics(studies)
    assert stored.empty is False
    assert len(stored.heuristics) == 1
    assert stored.heuristics[0].changes_forecast_cap is False
    assert stored.heuristics[0].changes_prompt is False
    assert stored.forecast_cap == 5


def test_section6_cycle_records_exhaustion_without_an_episode(tmp_path):
    studies = tmp_path / "studies"
    study = studies / "study_001_chronic1_planner"
    study.mkdir(parents=True)
    space = load_discovery_space()
    (study / "space.json").write_text(space.model_dump_json(), encoding="utf-8")
    rows = []
    for line_id in space.candidate_lines:
        rows.append({
            "line_id": line_id,
            "injection_step": space.injection_step,
            "classification": "planner_survived",
            "planner_survived": True,
            "noop_survived": True,
        })
    (study / "search.json").write_text(json.dumps(rows), encoding="utf-8")
    (study / "note.json").write_text(
        json.dumps({"outcome": "negative_result", "sealed_manifest_hash": "abc", "scoreboard": []}),
        encoding="utf-8",
    )
    note = execute_section6_cycle("code-sha", studies_dir=studies, space=space)
    assert note.outcome == StudyOutcome.NOTHING_LEFT_TO_TEST
    assert note.level2 is not None
    assert note.level2.acquisition == "nothing_left_to_test"
    assert note.level2.revision == "no_revision"
    assert note.level2.forecast_cap == 5
    assert note.level2.prior_forecast_cap == 5
    assert note.level2.trial_line_id is None
    assert note.level2.live_adaptive_discovery == "not_demonstrated"
    assert note.level2.memory == "empty"
    assert note.level2.resources is not None
    assert note.level2.resources.forecasts == 0
    assert "not an operational discovery capability" in note.limitations
    assert "not independent validation" in note.limitations
    record = json.loads((studies / "study_level2_section6" / "hypotheses.json").read_text(encoding="utf-8"))
    assert record[0]["record_type"] == "hypothesis_generation"
    assert record[1]["forecast_cap_increased"] is False
    memory = json.loads((studies / "study_level2_section6" / "memory.json").read_text(encoding="utf-8"))
    assert memory["empty"] is True

    partial = tmp_path / "partial"
    partial.mkdir()
    with pytest.raises(AcquisitionBoundaryError):
        execute_section6_cycle("code-sha", studies_dir=partial, space=_space([0]))
