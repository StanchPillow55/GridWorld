"""Traffic discovery memory.

Reads traffic-domain studies only. Opening either seal fails. Grid studies
are not traffic evidence, and traffic rows are not returned to the grid archive.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from backend.app.lab.ledger import DEFAULT_STUDIES_DIR
from backend.app.lab.traffic.discovery import DOMAIN


class TrafficMemoryError(PermissionError):
    """Raised when traffic memory is pointed at a seal."""


class TrafficMemoryRow(BaseModel):
    study_id: str
    route_id: int
    disturbance_id: int
    injection_step: int
    classification: str
    planner_survived: bool
    noop_survived: bool


class TrafficArchive(BaseModel):
    rows: List[TrafficMemoryRow] = Field(default_factory=list)
    study_outcomes: Dict[str, Optional[str]] = Field(default_factory=dict)
    negative_studies: List[str] = Field(default_factory=list)
    sealed_manifest_hash: Optional[str] = None


def _refuse(path: Path) -> None:
    if path.name == "sealed" or "sealed" in path.parts:
        raise TrafficMemoryError(
            "Traffic memory cannot open a sealed directory. "
            "The grid seal and the traffic seal stay unread."
        )


def _read_json(path: Path) -> object:
    _refuse(path)
    return json.loads(path.read_text(encoding="utf-8"))


def load_traffic_archive(studies_dir: Optional[Path] = None) -> TrafficArchive:
    root = Path(studies_dir) if studies_dir is not None else DEFAULT_STUDIES_DIR
    _refuse(root)
    archive = TrafficArchive()
    if not root.exists():
        return archive
    for child in sorted(p for p in root.iterdir() if p.is_dir()):
        if child.name in {"sealed", "traffic"} or child.name.startswith("study_sealed") or child.name.startswith("."):
            continue
        _refuse(child)
        space_path = child / "space.json"
        if not space_path.exists():
            continue
        space = _read_json(space_path)
        if not isinstance(space, dict) or space.get("domain") != DOMAIN:
            continue
        route_id = int(space.get("route_id", -1))
        injection_step = int(space.get("injection_step", 2))
        search_path = child / "search.json"
        if search_path.exists():
            raw_rows = _read_json(search_path)
            if isinstance(raw_rows, list):
                for raw in raw_rows:
                    if not isinstance(raw, dict):
                        continue
                    archive.rows.append(TrafficMemoryRow(
                        study_id=child.name,
                        route_id=int(raw.get("route_id", route_id)),
                        disturbance_id=int(raw.get("disturbance_id", raw.get("line_id"))),
                        injection_step=int(raw.get("injection_step", injection_step)),
                        classification=str(raw.get("classification", "")),
                        planner_survived=bool(raw.get("planner_survived", False)),
                        noop_survived=bool(raw.get("noop_survived", False)),
                    ))
        note_path = child / "note.json"
        outcome = None
        if note_path.exists():
            note = _read_json(note_path)
            if isinstance(note, dict):
                outcome = note.get("outcome")
                recorded_hash = note.get("sealed_manifest_hash")
                if archive.sealed_manifest_hash is None and isinstance(recorded_hash, str):
                    archive.sealed_manifest_hash = recorded_hash
        archive.study_outcomes[child.name] = outcome
        if outcome == "negative_result":
            archive.negative_studies.append(child.name)
    return archive
