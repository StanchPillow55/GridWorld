import hashlib
import json
from pathlib import Path

from backend.app.lab.acquisition import load_acquisition_pool, next_discovery_trial, select_by_uncertainty
from backend.app.lab.memory import DiscoveryArchive, load_discovery_archive

SECTION6 = Path("studies/study_level2_section6/note.json")
DISCOVERY_SPACE = Path("studies/discovery_space.json")
DEVELOPMENT_SPACE = Path("studies/development/discovery_space.json")
GRID_SEAL = "550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60"
TRAFFIC_SEAL = "78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89"


def test_development_run_does_not_read_seals_or_change_chronic1_records(monkeypatch):
    discovery_bytes = DISCOVERY_SPACE.read_bytes()
    section6_bytes = SECTION6.read_bytes()
    section6 = json.loads(section6_bytes)
    assert section6["outcome"] == "nothing_left_to_test"
    assert section6["level2"]["acquisition"] == "nothing_left_to_test"
    assert section6["level2"]["live_adaptive_discovery"] == "not_demonstrated"
    grid_before = hashlib.sha256(Path("studies/sealed/manifest.json").read_bytes()).hexdigest()
    traffic_before = hashlib.sha256(Path("studies/traffic/sealed/manifest.json").read_bytes()).hexdigest()
    assert grid_before == GRID_SEAL
    assert traffic_before == TRAFFIC_SEAL

    real_open = Path.open

    def guarded(self, *args, **kwargs):
        if "sealed" in Path(self).parts:
            raise AssertionError(f"development run opened sealed path {self}")
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded)
    space = load_acquisition_pool(DEVELOPMENT_SPACE)
    archive = load_discovery_archive()
    decision = select_by_uncertainty(space, archive)
    monkeypatch.undo()

    assert space.chronic_id == 4
    assert space.chronic_id not in {10, 11}
    assert list(space.candidate_lines) == list(range(20))
    assert space.budgets["forecast_budget"] == 5
    assert decision.status == "nothing_left_to_test"
    assert decision.line_id is None
    assert decision.experiment_ran is False
    assert "study_sealed_chronics_10_11" not in archive.study_outcomes
    assert "study_sealed_traffic_routes_2_3" not in archive.study_outcomes
    chronic4 = [row for row in archive.rows if row.study_id == "study_level2_chronic4"]
    assert [row.line_id for row in chronic4] == list(range(20))
    assert [row.classification for row in chronic4[:2]] == ["planner_survived", "planner_survived"]
    early = DiscoveryArchive(rows=[
        row for row in archive.rows
        if not (row.study_id == "study_level2_chronic4" and row.line_id >= 2)
    ])
    early_adaptive = select_by_uncertainty(space, early)
    early_deterministic = next_discovery_trial(space, early)
    assert early_adaptive.line_id == 2
    assert early_deterministic.line_id == 2
    assert early_adaptive.experiment_ran is False
    assert early_deterministic.experiment_ran is False

    note = json.loads(Path("studies/study_level2_chronic4/note.json").read_text(encoding="utf-8"))
    assert note["outcome"] == "negative_result"
    assert note["level2"]["forecast_cap"] == 5
    assert note["level2"]["memory"] == "empty"
    assert note["level2"]["live_adaptive_discovery"] == "not_demonstrated"
    assert note["level2"]["resources"] == {
        "forecasts": 860,
        "model_calls": 0,
        "tokens": 0,
        "wall_time_ms": 1383.99,
    }
    assert "differed from that fresh tie-break" in note["limitations"]
    assert "not a claim of sample efficiency or of autonomous discovery over the whole space" in note["limitations"]
    assert "The original chronic-1 live discovery remains not_demonstrated." in note["limitations"]
    assert "does not separate adaptive ranking from deterministic enumeration" in note["limitations"]
    assert note["sealed_table"] == []
    rows = json.loads(Path("studies/study_level2_chronic4/search.json").read_text(encoding="utf-8"))
    assert [(row["line_id"], row["classification"], row["planner_survival_steps"], row["noop_survival_steps"]) for row in rows[:2]] == [
        (0, "planner_survived", 10, 10),
        (1, "planner_survived", 10, 10),
    ]
    assert [row["line_id"] for row in rows[2:]] == list(range(2, 20))
    assert sum(row["classification"] == "non_trivial_failure" for row in rows) == 0
    assert rows[18]["classification"] == "outage_sufficient"
    assert all(row["classification"] == "planner_survived" for row in rows if row["line_id"] != 18)
    full_text = Path("studies/study_level2_chronic4/full_space.json").read_text(encoding="utf-8")
    assert "diverged" not in full_text
    assert "diverge" not in full_text
    full = json.loads(full_text)
    assert [item["line_id"] for item in full["lines"]] == list(range(20))
    assert [item["classification"] for item in full["lines"]] == [row["classification"] for row in rows]
    assert all(
        item["selection_reason"] == "equal posterior variance, lowest remaining line id"
        for item in full["lines"]
        if item["line_id"] >= 2
    )
    assert full["counts"] == {
        "non_trivial_failure": 0,
        "planner_survived": 19,
        "outage_sufficient": 1,
    }
    assert "was not observed in this registered space" in full["sample_efficiency"]["statement"]
    assert "does not separate adaptive ranking from deterministic enumeration" in full["sample_efficiency"]["statement"]
    assert full["relation"] == "agree"
    comparison = json.loads(Path("studies/study_level2_chronic4/acquisition_comparison.json").read_text(encoding="utf-8"))
    assert comparison["adaptive"]["next_line"] == 2
    assert comparison["deterministic"]["next_line"] == 2
    assert comparison["recorded_observations"]["episodes"] == 2
    assert comparison["episodes_executed"] is False
    assert comparison["relation"] == "agree"
    memory = json.loads(Path("studies/study_level2_chronic4/memory.json").read_text(encoding="utf-8"))
    assert memory["empty"] is True
    assert memory["heuristics"] == []

    assert DISCOVERY_SPACE.read_bytes() == discovery_bytes
    assert SECTION6.read_bytes() == section6_bytes
    assert hashlib.sha256(Path("studies/sealed/manifest.json").read_bytes()).hexdigest() == GRID_SEAL
    assert hashlib.sha256(Path("studies/traffic/sealed/manifest.json").read_bytes()).hexdigest() == TRAFFIC_SEAL
