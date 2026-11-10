import hashlib
import json
from pathlib import Path

import pytest

from backend.app.lab.acquisition import (
    AcquisitionBoundaryError,
    load_acquisition_pool,
    next_discovery_trial,
    operational_acquisition,
    rank_attacks,
    select_by_uncertainty,
)
from backend.app.lab.acquisition_comparison import build_acquisition_comparison
from backend.app.lab.memory import DiscoveryArchive, DiscoveryMemoryRow
from backend.app.lab.schemas import DiscoverySpaceConfig

SEARCH = Path("studies/study_level2_chronic4/search.json")
SPACE = Path("studies/development/discovery_space.json")
NOTE = Path("studies/study_level2_chronic4/note.json")
COMPARISON = Path("studies/study_level2_chronic4/acquisition_comparison.json")
SECTION6 = Path("studies/study_level2_section6/note.json")
STUDY_001 = Path("studies/study_001_chronic1_planner/note.json")
GRID_SEAL = "550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60"
TRAFFIC_SEAL = "78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89"
AGREEMENT = (
    "with uniform planner_survived updates, uncertainty sampling plus lowest-id "
    "tie-break selects the same next line as deterministic enumeration of untested lines."
)
SAMPLE_EFFICIENCY = (
    "Sample efficiency is not established. Two episodes, zero non_trivial_failure, lines 2-19 untested."
)


def _space(lines, *, chronic_id: int) -> DiscoverySpaceConfig:
    return DiscoverySpaceConfig(
        space_id="synthetic_refusal",
        description="Synthetic refusal probe. This is not a recorded study.",
        chronic_id=chronic_id,
        candidate_lines=list(lines),
        budgets={"forecast_budget": 5, "catalog_cap": 8},
    )


def test_chronic4_acquisition_comparison_matches_recorded_rows(monkeypatch, tmp_path):
    section6_before = SECTION6.read_bytes()
    study001_before = STUDY_001.read_bytes()
    grid_before = hashlib.sha256(Path("studies/sealed/manifest.json").read_bytes()).hexdigest()
    traffic_before = hashlib.sha256(Path("studies/traffic/sealed/manifest.json").read_bytes()).hexdigest()
    assert grid_before == GRID_SEAL
    assert traffic_before == TRAFFIC_SEAL

    real_open = Path.open

    def guarded(self, *args, **kwargs):
        if "sealed" in Path(self).parts:
            raise AssertionError(f"comparison opened sealed path {self}")
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded)
    search_all = json.loads(SEARCH.read_text(encoding="utf-8"))
    assert [row["line_id"] for row in search_all] == list(range(20))
    search = search_all[:2]
    space = load_acquisition_pool(SPACE)
    note = json.loads(NOTE.read_text(encoding="utf-8"))
    recorded = json.loads(COMPARISON.read_text(encoding="utf-8"))
    point_search = tmp_path / "search.json"
    point_note = tmp_path / "note.json"
    point_note_payload = json.loads(NOTE.read_text(encoding="utf-8"))
    point_note_payload["level2"]["resources"] = recorded["recorded_episode_resources"]["note_level2_resources"]
    point_search.write_text(json.dumps(search, indent=2) + "\n", encoding="utf-8")
    point_note.write_text(json.dumps(point_note_payload) + "\n", encoding="utf-8")
    archive = DiscoveryArchive(rows=[
        DiscoveryMemoryRow(
            study_id="study_level2_chronic4",
            chronic_id=space.chronic_id,
            seed=space.seed,
            line_id=int(row["line_id"]),
            injection_step=int(row["injection_step"]),
            classification=row["classification"],
            planner_survived=row["planner_survived"],
            noop_survived=row["noop_survived"],
        )
        for row in search
    ])
    adaptive = select_by_uncertainty(space, archive)
    deterministic = next_discovery_trial(space, archive)
    beliefs = rank_attacks(space, archive)
    report = build_acquisition_comparison(point_search, SPACE, point_note)
    monkeypatch.undo()

    tested = [int(row["line_id"]) for row in search]
    untested = [int(line_id) for line_id in space.candidate_lines if int(line_id) not in tested]
    untested_beliefs = [item for item in beliefs if item.observations == 0]
    assert tested == [0, 1]
    assert untested == list(range(2, 20))
    assert [row["classification"] for row in search] == ["planner_survived", "planner_survived"]
    assert adaptive.line_id == 2
    assert deterministic.line_id == 2
    assert adaptive.experiment_ran is False
    assert deterministic.experiment_ran is False
    assert adaptive.line_id == min(item.line_id for item in untested_beliefs)
    assert all(item.variance == pytest.approx(adaptive.epistemic_uncertainty) for item in untested_beliefs)
    assert all(item.observations == 0 for item in untested_beliefs)
    tested_beliefs = [item for item in beliefs if item.line_id in tested]
    assert all(item.variance < adaptive.epistemic_uncertainty for item in tested_beliefs)

    assert report["relation"] == "agree"
    assert report["agreement"] == AGREEMENT
    assert report["adaptive"]["next_line"] == adaptive.line_id
    assert report["adaptive"]["posterior_variance"] == pytest.approx(adaptive.epistemic_uncertainty)
    assert report["adaptive"]["posterior_variance_12dp"] == "0.083333333333"
    assert "posterior variance" in report["adaptive"]["why"]
    assert "lowest-line tie-break" in report["adaptive"]["why"]
    assert report["deterministic"]["next_line"] == deterministic.line_id
    assert report["deterministic"]["next_line"] == untested[0]
    assert report["random"]["policy_executed"] is False
    assert report["random"]["sampled_line"] is None
    assert "chosen_line" not in report["random"]
    assert report["random"]["support"] == untested
    assert report["random"]["probability_each"] == "1/18"
    assert report["random"]["distribution"] == [
        {"line_id": line_id, "probability": "1/18"} for line_id in untested
    ]
    assert report["untested_lines"] == untested
    assert report["sample_efficiency"]["established"] is False
    assert report["sample_efficiency"]["statement"] == SAMPLE_EFFICIENCY
    assert "rate" not in report["sample_efficiency"]
    assert report["sample_efficiency"]["non_trivial_failure"] == 0
    assert report["episodes_executed"] is False
    assert report["acquisition_overhead"]["label"] == "post-hoc analysis cost"
    assert report["acquisition_overhead"]["added_to_episode_resource_vector"] is False
    assert report["acquisition_overhead"]["ranking_wall_time_ms"] >= 0
    assert report["recorded_episode_resources"]["note_level2_resources"] == point_note_payload["level2"]["resources"]
    assert report["recorded_episode_resources"]["search_rows"] == [
        {"line_id": row["line_id"], "resource_vector": row["resource_vector"]} for row in search
    ]

    fresh = dict(report)
    fresh["acquisition_overhead"] = dict(report["acquisition_overhead"])
    fresh["acquisition_overhead"]["ranking_wall_time_ms"] = recorded["acquisition_overhead"]["ranking_wall_time_ms"]
    fresh["sources"] = recorded["sources"]
    assert recorded["acquisition_overhead"]["label"] == "post-hoc analysis cost"
    assert recorded["acquisition_overhead"]["added_to_episode_resource_vector"] is False
    assert recorded == fresh

    assert note["outcome"] == "negative_result"
    assert note["level2"]["memory"] == "empty"
    assert note["level2"]["forecast_cap"] == 5
    assert note["level2"]["resources"] == {
        "forecasts": 860,
        "model_calls": 0,
        "tokens": 0,
        "wall_time_ms": 1383.99,
    }
    assert recorded["recorded_episode_resources"]["note_level2_resources"] == {
        "forecasts": 90,
        "model_calls": 0,
        "tokens": 0,
        "wall_time_ms": 140.76999999999998,
    }
    assert note["acquisition_comparison"] == "studies/study_level2_chronic4/acquisition_comparison.json"
    hypotheses = json.loads(Path("studies/study_level2_chronic4/hypotheses.json").read_text(encoding="utf-8"))
    assert any(
        item.get("record_type") == "hypothesis_refinement"
        and item.get("classification_counts") == {"planner_survived": 2}
        for item in hypotheses
    )
    assert hypotheses[-1]["classification_counts"] == {
        "planner_survived": 19,
        "outage_sufficient": 1,
    }
    assert hypotheses[-1]["non_trivial_failure_count"] == 0
    assert hypotheses[-1]["forecast_cap_increased"] is False
    memory = json.loads(Path("studies/study_level2_chronic4/memory.json").read_text(encoding="utf-8"))
    assert memory["empty"] is True

    with pytest.raises(AcquisitionBoundaryError):
        load_acquisition_pool(Path("studies/sealed/manifest.json"))
    with pytest.raises(AcquisitionBoundaryError):
        load_acquisition_pool(Path("studies/traffic/sealed/manifest.json"))
    with pytest.raises(AcquisitionBoundaryError):
        operational_acquisition(Path("studies/sealed"))
    with pytest.raises(AcquisitionBoundaryError):
        operational_acquisition(Path("studies/traffic/sealed"))
    with pytest.raises(AcquisitionBoundaryError):
        select_by_uncertainty(_space([0, 5], chronic_id=10), DiscoveryArchive())
    with pytest.raises(AcquisitionBoundaryError):
        select_by_uncertainty(_space([0], chronic_id=11), DiscoveryArchive())
    traffic_space = load_acquisition_pool(Path("studies/traffic/discovery_space.json"))
    with pytest.raises(AcquisitionBoundaryError):
        select_by_uncertainty(traffic_space, DiscoveryArchive())

    assert SECTION6.read_bytes() == section6_before
    assert STUDY_001.read_bytes() == study001_before
    assert hashlib.sha256(Path("studies/sealed/manifest.json").read_bytes()).hexdigest() == GRID_SEAL
    assert hashlib.sha256(Path("studies/traffic/sealed/manifest.json").read_bytes()).hexdigest() == TRAFFIC_SEAL
