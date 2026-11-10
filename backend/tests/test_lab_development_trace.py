import hashlib
import json
from pathlib import Path

from backend.app.lab.acquisition import load_acquisition_pool, select_by_uncertainty
from backend.app.lab.memory import load_discovery_archive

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
    assert decision.status == "next_trial"
    assert decision.line_id == 2
    assert decision.experiment_ran is False
    assert "study_sealed_chronics_10_11" not in archive.study_outcomes
    assert "study_sealed_traffic_routes_2_3" not in archive.study_outcomes
    chronic4 = [row for row in archive.rows if row.study_id == "study_level2_chronic4"]
    assert [row.line_id for row in chronic4] == [0, 1]
    assert {row.classification for row in chronic4} == {"planner_survived"}

    note = json.loads(Path("studies/study_level2_chronic4/note.json").read_text(encoding="utf-8"))
    assert note["outcome"] == "negative_result"
    assert note["level2"]["forecast_cap"] == 5
    assert note["level2"]["memory"] == "empty"
    assert "differed from that fresh tie-break" in note["limitations"]
    assert "not a claim of sample efficiency or of autonomous discovery over the whole space" in note["limitations"]
    assert "The original chronic-1 live discovery remains not_demonstrated." in note["limitations"]
    assert note["sealed_table"] == []
    rows = json.loads(Path("studies/study_level2_chronic4/search.json").read_text(encoding="utf-8"))
    assert [(row["line_id"], row["classification"], row["planner_survival_steps"], row["noop_survival_steps"]) for row in rows] == [
        (0, "planner_survived", 10, 10),
        (1, "planner_survived", 10, 10),
    ]

    assert DISCOVERY_SPACE.read_bytes() == discovery_bytes
    assert SECTION6.read_bytes() == section6_bytes
    assert hashlib.sha256(Path("studies/sealed/manifest.json").read_bytes()).hexdigest() == GRID_SEAL
    assert hashlib.sha256(Path("studies/traffic/sealed/manifest.json").read_bytes()).hexdigest() == TRAFFIC_SEAL
