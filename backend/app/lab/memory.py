"""Discovery-split memory.

Loads search tables, rejected patches, and negative results from discovery
studies. A domain heuristic is stored only from a counterfactual the lab has
already judged and written down. Raw experiment dumps are not promoted. This
module does not import the seal. Opening a sealed path fails.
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


def _is_sealed_path(path: Path) -> bool:
    return path.name == "sealed" or "sealed" in path.parts or any(
        part.startswith("study_sealed") for part in path.parts
    )


def _refuse_sealed_directory(path: Path) -> None:
    if _is_sealed_path(path):
        raise SealedMemoryAccessError(
            "Discovery memory cannot open a sealed path. "
            "Level 2 reads discovery-split studies only."
        )


def _read_json(path: Path) -> object:
    if _is_sealed_path(path):
        raise SealedMemoryAccessError(f"Refusing to read a sealed path: {path}.")
    return json.loads(path.read_text(encoding="utf-8"))


def _iter_study_dirs(root: Path):
    for child in sorted(p for p in root.iterdir() if p.is_dir()):
        if child.name in {"sealed", "traffic"} or child.name.startswith("study_sealed") or child.name.startswith("."):
            continue
        yield child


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

    for child in _iter_study_dirs(root):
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


EMPTY_MEMORY_STATEMENT = (
    "Memory is empty. No verified lab counterfactual is on disk. "
    "A heuristic requires a stored counterfactual with outcome causal_candidate and survival_changed. "
    "The chronic-0003 line-7 result exists only as a raw experiment dump and was not produced as a "
    "verified lab counterfactual, so it was not promoted. "
    "Direct-LLM sealed losses were not used to change the prompt, the catalog, or the forecast cap."
)


class DomainHeuristic(BaseModel):
    """One heuristic copied from a counterfactual the lab has already judged."""

    source_study_id: str
    source_file: str
    step: int
    original_action_id: str
    substituted_action_id: str
    outcome: str
    is_positive_control: bool
    statement: str
    changes_prompt: bool = False
    changes_catalog: bool = False
    changes_forecast_cap: bool = False


class ScientificMemory(BaseModel):
    """Heuristics from verified counterfactuals. Resource numbers stay separate."""

    heuristics: List[DomainHeuristic] = Field(default_factory=list)
    empty: bool
    statement: str
    forecast_cap: int = 5
    prompt_changed: bool = False
    catalog_changed: bool = False
    direct_llm_sealed_losses_used: bool = False
    forecasts: int = 0
    model_calls: int = 0
    tokens: int = 0
    wall_time_ms: float = 0.0


def _verified_items(study_id: str, source_file: str, payload: object) -> List[DomainHeuristic]:
    items = payload if isinstance(payload, list) else [payload]
    found: List[DomainHeuristic] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("outcome") != "causal_candidate" or not bool(item.get("survival_changed")):
            continue
        original = str(item.get("original_action_id", ""))
        substituted = str(item.get("substituted_action_id", ""))
        step = int(item.get("step", 0))
        positive = bool(item.get("is_positive_control", False))
        control = " The stored record is marked as a positive control." if positive else ""
        found.append(DomainHeuristic(
            source_study_id=study_id,
            source_file=source_file,
            step=step,
            original_action_id=original,
            substituted_action_id=substituted,
            outcome="causal_candidate",
            is_positive_control=positive,
            statement=(
                f"Verified counterfactual in {study_id}: replacing {original} with {substituted} "
                f"at step {step} produced causal_candidate and changed survival.{control} "
                "The forecast cap, prompt, and catalog are unchanged."
            ),
            changes_prompt=False,
            changes_catalog=False,
            changes_forecast_cap=False,
        ))
    return found


def learn_domain_heuristics(studies_dir: Optional[Path] = None) -> ScientificMemory:
    """Learn only from judged counterfactuals already stored on the discovery split.

    Episode logs, sealed scoreboards, and direct-LLM losses are not inputs.
    Storing a heuristic does not change the prompt, the catalog, or the forecast cap.
    """
    root = Path(studies_dir) if studies_dir is not None else DEFAULT_STUDIES_DIR
    _refuse_sealed_directory(root)
    heuristics: List[DomainHeuristic] = []
    seen = set()
    if root.exists():
        for child in _iter_study_dirs(root):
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
                    "Cumulative memory will not load it."
                )
            batches = []
            counterfactual_path = child / "counterfactuals.json"
            if counterfactual_path.exists():
                batches.append(("counterfactuals.json", _read_json(counterfactual_path)))
            note_path = child / "note.json"
            if note_path.exists():
                note = _read_json(note_path)
                if isinstance(note, dict) and isinstance(note.get("counterfactual"), dict):
                    batches.append(("note.json", note["counterfactual"]))
            for source_file, payload in batches:
                for heuristic in _verified_items(child.name, source_file, payload):
                    identity = (
                        heuristic.source_study_id,
                        heuristic.source_file,
                        heuristic.step,
                        heuristic.original_action_id,
                        heuristic.substituted_action_id,
                        heuristic.outcome,
                    )
                    if identity in seen:
                        continue
                    seen.add(identity)
                    heuristics.append(heuristic)
    if not heuristics:
        return ScientificMemory(heuristics=[], empty=True, statement=EMPTY_MEMORY_STATEMENT)
    return ScientificMemory(
        heuristics=heuristics,
        empty=False,
        statement=(
            f"Stored {len(heuristics)} heuristic(s) from verified counterfactuals already on disk. "
            "The forecast cap, prompt, and catalog were not changed. "
            "Direct-LLM sealed losses were not an input."
        ),
    )
