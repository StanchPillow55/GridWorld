"""Read-only study API. This router does not run experiments or open the sealed manifest."""

from __future__ import annotations

import os
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException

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
    return {
        "study_id": note.study_id,
        "status": note.status.value,
        "outcome": note.outcome.value if note.outcome else None,
        "discovery_space_id": note.discovery_space_id,
        "git_commit": note.git_commit,
        "sealed_manifest_hash": note.sealed_manifest_hash,
        "sealed_evaluation": "not_run" if not note.scoreboard else "recorded",
        "scoreboard_rows": len(note.scoreboard),
        "limitations": note.limitations,
    }


@router.get("")
def list_studies() -> List[Dict[str, Any]]:
    ledger = _ledger()
    return [_summary(ledger, study_id) for study_id in ledger.list_studies()]


@router.get("/{study_id}")
def get_study(study_id: str) -> Dict[str, Any]:
    study_id = _safe_study_id(study_id)
    ledger = _ledger()
    if study_id not in ledger.list_studies():
        raise HTTPException(status_code=404, detail="Study not found.")
    payload = _summary(ledger, study_id)
    try:
        note = ledger.get_study_note(study_id)
        payload["note"] = note.model_dump()
    except FileNotFoundError:
        payload["note"] = None
    return payload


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
