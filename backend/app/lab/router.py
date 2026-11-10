"""Read-only study API. This router does not run experiments or open the sealed manifest."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from backend.app.lab.ledger import DEFAULT_STUDIES_DIR, StudyLedger

router = APIRouter(prefix="/api/studies", tags=["studies"])


def _ledger() -> StudyLedger:
    override = os.environ.get("GRIDWORLD_STUDIES_DIR")
    if override:
        return StudyLedger(override)
    return StudyLedger(DEFAULT_STUDIES_DIR)


def _safe_study_id(study_id: str) -> str:
    if not study_id or "/" in study_id or "\\" in study_id or ".." in study_id or study_id.startswith("."):
        raise HTTPException(status_code=400, detail="Invalid study id.")
    return study_id


def _note_path(ledger: StudyLedger, study_id: str):
    return ledger.studies_dir / study_id / "note.json"


def _raw_note(ledger: StudyLedger, study_id: str) -> Optional[Dict[str, Any]]:
    path = _note_path(ledger, study_id)
    if not path.exists():
        return None
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        return None
    return loaded


def _summary(ledger: StudyLedger, study_id: str) -> Dict[str, Any]:
    try:
        note = ledger.get_study_note(study_id)
    except FileNotFoundError:
        return {
            "study_id": study_id,
            "status": "unfinalized",
            "outcome": None,
            "sealed_evaluation": "not_run",
        }
    except ValidationError:
        raw = _raw_note(ledger, study_id) or {}
        sealed_rows = raw.get("sealed_table") or raw.get("rows") or []
        scoreboard = raw.get("scoreboard") or []
        return {
            "study_id": raw.get("study_id", study_id),
            "status": raw.get("status") or "recorded",
            "outcome": raw.get("outcome"),
            "discovery_space_id": raw.get("discovery_space_id"),
            "git_commit": raw.get("git_commit"),
            "sealed_manifest_hash": raw.get("sealed_manifest_hash"),
            "sealed_evaluation": "recorded" if sealed_rows or scoreboard else "not_run",
            "scoreboard_rows": len(scoreboard) if isinstance(scoreboard, list) else 0,
            "limitations": raw.get("limitations"),
        }
    sealed_rows = list(note.sealed_table)
    return {
        "study_id": note.study_id,
        "status": note.status.value,
        "outcome": note.outcome.value if note.outcome else None,
        "discovery_space_id": note.discovery_space_id,
        "git_commit": note.git_commit,
        "sealed_manifest_hash": note.sealed_manifest_hash,
        "sealed_evaluation": "recorded" if sealed_rows or note.scoreboard else "not_run",
        "scoreboard_rows": len(note.scoreboard),
        "limitations": note.limitations,
    }


def _stage(stage_id: str, recorded: bool, **payload: Any) -> Dict[str, Any]:
    body = {"id": stage_id, "recorded": recorded}
    body.update(payload)
    return body


def _chain(ledger: StudyLedger, study_id: str) -> Dict[str, Any]:
    directory = ledger.studies_dir / study_id
    note = _raw_note(ledger, study_id) or {}
    search_path = directory / "search.json"
    search = json.loads(search_path.read_text(encoding="utf-8")) if search_path.exists() else []
    if not isinstance(search, list):
        search = []
    hypothesis_path = directory / "hypotheses.json"
    hypotheses = json.loads(hypothesis_path.read_text(encoding="utf-8")) if hypothesis_path.exists() else []
    if not isinstance(hypotheses, list):
        hypotheses = []
    counterfactual = note.get("counterfactual")
    policy = note.get("sandbox_patch")
    sealed = note.get("sealed_table") or note.get("rows") or []
    scoreboard = note.get("scoreboard") or []
    if not isinstance(sealed, list):
        sealed = []
    if not isinstance(scoreboard, list):
        scoreboard = []
    return {
        "study_id": study_id,
        "stages": [
            _stage("discovery", bool(search), rows=search),
            _stage("hypothesis", bool(hypotheses), records=hypotheses),
            _stage("counterfactual", counterfactual is not None, value=counterfactual),
            _stage("policy_intervention", policy is not None, value=policy),
            _stage("validation", bool(sealed) or bool(scoreboard), sealed_table=sealed, scoreboard=scoreboard),
            _stage(
                "record",
                bool(note),
                git_commit=note.get("git_commit"),
                status=note.get("status"),
                outcome=note.get("outcome"),
                limitations=note.get("limitations"),
            ),
        ],
    }


@router.get("")
def list_studies() -> List[Dict[str, Any]]:
    ledger = _ledger()
    recorded = [
        study_id for study_id in ledger.list_studies()
        if _note_path(ledger, study_id).exists()
    ]
    return [_summary(ledger, study_id) for study_id in recorded]


@router.get("/{study_id}")
def get_study(study_id: str) -> Dict[str, Any]:
    study_id = _safe_study_id(study_id)
    ledger = _ledger()
    if study_id not in ledger.list_studies() or not _note_path(ledger, study_id).exists():
        raise HTTPException(status_code=404, detail="Study not found.")
    payload = _summary(ledger, study_id)
    try:
        note = ledger.get_study_note(study_id)
        payload["note"] = note.model_dump()
    except FileNotFoundError:
        payload["note"] = None
    except ValidationError:
        payload["note"] = _raw_note(ledger, study_id)
    return payload


@router.get("/{study_id}/chain")
def get_chain(study_id: str) -> Dict[str, Any]:
    study_id = _safe_study_id(study_id)
    ledger = _ledger()
    if study_id not in ledger.list_studies() or not _note_path(ledger, study_id).exists():
        raise HTTPException(status_code=404, detail="Study not found.")
    return _chain(ledger, study_id)


@router.get("/{study_id}/discovery")
def get_discovery(study_id: str) -> Dict[str, Any]:
    study_id = _safe_study_id(study_id)
    ledger = _ledger()
    if study_id not in ledger.list_studies():
        raise HTTPException(status_code=404, detail="Study not found.")
    try:
        rows = ledger.get_search_table(study_id)
    except FileNotFoundError:
        rows = []
    return {
        "study_id": study_id,
        "rows": [row.model_dump() for row in rows],
        "includes_negative_and_inconclusive": True,
    }
