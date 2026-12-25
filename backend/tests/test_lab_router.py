import json
import os
from pathlib import Path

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
    chain = client.get("/api/studies/study_negative/chain")
    assert chain.status_code == 200
    stages = {stage["id"]: stage for stage in chain.json()["stages"]}
    assert [stage["id"] for stage in chain.json()["stages"]] == [
        "discovery",
        "hypothesis",
        "counterfactual",
        "policy_intervention",
        "validation",
        "record",
    ]
    assert stages["discovery"]["recorded"] is True
    assert stages["discovery"]["rows"][0]["classification"] == "outage_sufficient"
    assert stages["hypothesis"]["recorded"] is False
    assert stages["counterfactual"]["recorded"] is False
    assert stages["policy_intervention"]["recorded"] is False
    assert stages["validation"]["recorded"] is False
    assert stages["record"]["outcome"] == "negative_result"
    assert os.environ["GRIDWORLD_STUDIES_DIR"] == str(tmp_path)


def test_directories_without_notes_are_hidden_and_invalid_notes_still_list(monkeypatch, tmp_path):
    (tmp_path / "audit").mkdir()
    (tmp_path / "audit" / "readme.md").write_text("not a study", encoding="utf-8")
    invalid = tmp_path / "study_sealed_traffic_like"
    invalid.mkdir()
    (invalid / "note.json").write_text(json.dumps({
        "study_id": "study_sealed_traffic_like",
        "git_commit": "9c0c4c9",
        "sealed_manifest_hash": "78b9ccfb",
        "status": "validation_closed",
        "outcome": "negative_result",
        "scoreboard": [],
        "rows": [{"classification": "planner_survived"}],
        "limitations": "Same-author pre-registered evaluation. Not blinded.",
    }), encoding="utf-8")
    monkeypatch.setenv("GRIDWORLD_STUDIES_DIR", str(tmp_path))
    client = TestClient(app)
    listing = client.get("/api/studies")
    assert listing.status_code == 200
    body = listing.json()
    assert [row["study_id"] for row in body] == ["study_sealed_traffic_like"]
    assert body[0]["outcome"] == "negative_result"
    assert body[0]["sealed_evaluation"] == "recorded"
    detail = client.get("/api/studies/study_sealed_traffic_like")
    assert detail.status_code == 200
    assert detail.json()["outcome"] == "negative_result"
    assert "Not blinded" in detail.json()["limitations"]
    absent = client.get("/api/studies/audit")
    assert absent.status_code == 404
    chain = client.get("/api/studies/study_sealed_traffic_like/chain")
    assert chain.status_code == 200
    stages = chain.json()["stages"]
    assert [stage["id"] for stage in stages] == [
        "discovery",
        "hypothesis",
        "counterfactual",
        "policy_intervention",
        "validation",
        "record",
    ]
    assert stages[0]["recorded"] is False
    assert stages[4]["recorded"] is True
    assert stages[5]["outcome"] == "negative_result"
    source = Path("backend/app/lab/router.py").read_text(encoding="utf-8")
    assert "backend.app.lab.seal" not in source
    assert "ExperimentRunner" not in source
    assert "evaluate_sealed" not in source
    assert "evaluate_traffic_sealed" not in source
