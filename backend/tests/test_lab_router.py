import os

from fastapi.testclient import TestClient

from backend.app.lab.ledger import StudyLedger
from backend.app.lab.schemas import (
    DiscoveryRow,
    DiscoverySpaceConfig,
    StudyNote,
    StudyOutcome,
    StudyStatus,
)
from backend.app.main import app


def _seed(directory):
    ledger = StudyLedger(directory)
    space = DiscoverySpaceConfig(space_id="case14_chronic1_step2_lines0_19", candidate_lines=[0])
    ledger.init_study("study_negative", space, "abc")
    ledger.save_search_table("study_negative", [
        DiscoveryRow(
            attack_index=0,
            line_id=0,
            planner_survival_steps=10,
            planner_survived=True,
            planner_peak_rho=0.8,
            noop_survival_steps=2,
            noop_survived=False,
            noop_peak_rho=1.2,
            classification="outage_sufficient",
        )
    ])
    ledger.save_study_note("study_negative", StudyNote(
        study_id="study_negative",
        created_at="2026-11-09T00:00:00+00:00",
        git_commit="abc123",
        discovery_space_id=space.space_id,
        sealed_manifest_hash="abc",
        status=StudyStatus.DISCOVERY_CLOSED,
        outcome=StudyOutcome.NEGATIVE_RESULT,
        scoreboard=[],
        limitations="Sealed evaluation was not run.",
    ))


def test_study_api_lists_negative_results_and_does_not_hide_rows(monkeypatch, tmp_path):
    _seed(tmp_path)
    monkeypatch.setenv("GRIDWORLD_STUDIES_DIR", str(tmp_path))
    client = TestClient(app)
    listing = client.get("/api/studies")
    assert listing.status_code == 200
    body = listing.json()
    assert body[0]["outcome"] == "negative_result"
    assert body[0]["sealed_evaluation"] == "not_run"
    detail = client.get("/api/studies/study_negative")
    assert detail.status_code == 200
    assert "Sealed evaluation was not run" in detail.json()["limitations"]
    rows = client.get("/api/studies/study_negative/discovery")
    assert rows.status_code == 200
    assert rows.json()["rows"][0]["classification"] == "outage_sufficient"
    missing = client.get("/api/studies/does_not_exist")
    assert missing.status_code == 404
    assert os.environ["GRIDWORLD_STUDIES_DIR"] == str(tmp_path)
