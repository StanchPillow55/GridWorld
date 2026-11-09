"""Discovery-split memory.

Loads search tables, rejected patches, and negative results from discovery
studies. It does not import the seal. Opening the sealed directory fails.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from backend.app.lab.discovery import PUBLISHED_SEALED_CHRONICS
from backend.app.lab.ledger import DEFAULT_STUDIES_DIR

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent


class SealedMemoryAccessError(PermissionError):
    """Raised when discovery memory is pointed at the sealed split."""


class DiscoveryMemoryRow(BaseModel):
    study_id: str
    chronic_id: int
    seed: int
    line_id: int
    injection_step: int
    classification: str
    planner_survived: bool
    noop_survived: bool


class RejectedPatchRecord(BaseModel):
    study_id: str
    step: int
    forced_action_id: str
    accepted: bool
    rejection_reason: Optional[str] = None


class DiscoveryArchive(BaseModel):
    rows: List[DiscoveryMemoryRow] = Field(default_factory=list)
    rejected_patches: List[RejectedPatchRecord] = Field(default_factory=list)
    negative_studies: List[str] = Field(default_factory=list)
    study_outcomes: Dict[str, Optional[str]] = Field(default_factory=dict)
    sealed_manifest_hash: Optional[str] = None


def _refuse_sealed_directory(path: Path) -> None:
    if path.name == "sealed":
        raise SealedMemoryAccessError(
            "Discovery memory cannot open the sealed directory. "
            "Level 2 reads discovery-split studies only."
        )


def _read_json(path: Path) -> object:
    if path.name == "sealed" or "sealed" in path.parts:
        raise SealedMemoryAccessError(f"Refusing to read a sealed path: {path.name}.")
    return json.loads(path.read_text(encoding="utf-8"))


def load_discovery_archive(studies_dir: Optional[Path] = None) -> DiscoveryArchive:
    """Load grid discovery rows.

    A sealed directory, or a sealed chronic filed as discovery, is refused.
    Other domains, including the traffic pre-registration directory, are not
    grid evidence and cannot revise the grid forecast cap.
    """
    root = Path(studies_dir) if studies_dir is not None else DEFAULT_STUDIES_DIR
    _refuse_sealed_directory(root)
    archive = DiscoveryArchive()
    if not root.exists():
        return archive

    for child in sorted(p for p in root.iterdir() if p.is_dir()):
        if child.name in {"sealed", "traffic"} or child.name.startswith("study_sealed") or child.name.startswith("."):
            continue
        space_path = child / "space.json"
        if not space_path.exists():
            continue
        space = _read_json(space_path)
        if not isinstance(space, dict):
            continue
        domain = space.get("domain")
        if isinstance(domain, str) and domain != "grid2op.l2rpn_case14_sandbox":
            continue
        chronic_id = int(space.get("chronic_id", -1))
        if chronic_id in PUBLISHED_SEALED_CHRONICS:
            raise SealedMemoryAccessError(
                f"Study {child.name} is filed on sealed chronic {chronic_id}. "
                "Discovery memory will not load it."
            )
        seed = int(space.get("seed", 42))
        search_path = child / "search.json"
        if search_path.exists():
            raw_rows = _read_json(search_path)
            if isinstance(raw_rows, list):
                for raw in raw_rows:
                    if not isinstance(raw, dict):
                        continue
                    archive.rows.append(DiscoveryMemoryRow(
                        study_id=child.name,
                        chronic_id=chronic_id,
                        seed=seed,
                        line_id=int(raw["line_id"]),
                        injection_step=int(raw.get("injection_step", space.get("injection_step", 2))),
                        classification=str(raw.get("classification", "")),
                        planner_survived=bool(raw.get("planner_survived", False)),
                        noop_survived=bool(raw.get("noop_survived", False)),
                    ))
        sandbox_path = child / "sandbox.json"
        if sandbox_path.exists():
            sandbox = _read_json(sandbox_path)
            if isinstance(sandbox, dict) and sandbox.get("accepted") is False:
                archive.rejected_patches.append(RejectedPatchRecord(
                    study_id=child.name,
                    step=int(sandbox.get("step", 0)),
                    forced_action_id=str(sandbox.get("forced_action_id", "")),
                    accepted=False,
                    rejection_reason=sandbox.get("rejection_reason"),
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
