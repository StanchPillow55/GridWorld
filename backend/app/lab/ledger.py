import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from backend.app.lab.schemas import (
    CounterfactualResult,
    DiscoveryRow,
    DiscoverySpaceConfig,
    SandboxPolicyResult,
    ScoreboardEntry,
    StudyNote,
    StudyStatus,
)

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_STUDIES_DIR = PROJECT_ROOT / "studies"


class StudyLedgerError(Exception):
    """Raised on ledger integrity or write conflicts."""
    pass


class StudyLedger:
    """
    Append-only repository manager for laboratory studies under studies/<study_id>/.
    Ensures that historical studies are never silently overwritten or mutated,
    and guarantees that records contain plain serializable data (no live Grid2Op objects).
    """

    def __init__(self, studies_dir: Union[str, Path] = DEFAULT_STUDIES_DIR):
        self.studies_dir = Path(studies_dir)
        self.studies_dir.mkdir(parents=True, exist_ok=True)

    def _get_study_dir(self, study_id: str) -> Path:
        return self.studies_dir / study_id

    def init_study(
        self,
        study_id: str,
        discovery_space: DiscoverySpaceConfig,
        sealed_hash: str
    ) -> Path:
        """Initialize an append-only study directory with its discovery space configuration."""
        study_dir = self._get_study_dir(study_id)
        if study_dir.exists() and (study_dir / "note.json").exists():
            raise StudyLedgerError(
                f"Study '{study_id}' is already finalized with a committed note.json. "
                "Append-only ledger forbids rewriting completed studies."
            )

        study_dir.mkdir(parents=True, exist_ok=True)

        space_file = study_dir / "space.json"
        space_file.write_text(
            json.dumps(discovery_space.model_dump(), indent=2),
            encoding="utf-8"
        )

        # Initialize minimal study metadata
        meta_file = study_dir / "meta.json"
        meta_data = {
            "study_id": study_id,
            "status": StudyStatus.INITIALIZED.value,
            "sealed_manifest_hash": sealed_hash,
            "space_id": discovery_space.space_id,
        }
        meta_file.write_text(json.dumps(meta_data, indent=2), encoding="utf-8")
        return study_dir

    def _reject_if_final(self, study_id: str) -> None:
        note_file = self._get_study_dir(study_id) / "note.json"
        if note_file.exists():
            raise StudyLedgerError(
                f"Study '{study_id}' already has note.json. Refusing to rewrite discovery records."
            )

    def set_status(self, study_id: str, status: StudyStatus) -> None:
        """Update status metadata. The finalized note.json is a separate append-only record."""
        study_dir = self._get_study_dir(study_id)
        meta_file = study_dir / "meta.json"
        if not meta_file.exists():
            raise FileNotFoundError(f"Study metadata not found: {meta_file}")
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        meta["status"] = status.value
        meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    def save_search_table(self, study_id: str, rows: List[DiscoveryRow]) -> Path:
        """Persist the complete discovery search table across all evaluated disturbance attacks."""
        self._reject_if_final(study_id)
        study_dir = self._get_study_dir(study_id)
        if not study_dir.exists():
            raise FileNotFoundError(f"Study directory not found: {study_dir}")

        search_file = study_dir / "search.json"
        payload = [r.model_dump() for r in rows]
        search_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return search_file

    def get_search_table(self, study_id: str) -> List[DiscoveryRow]:
        """Load the discovery search table for a study."""
        study_dir = self._get_study_dir(study_id)
        search_file = study_dir / "search.json"
        if not search_file.exists():
            raise FileNotFoundError(f"Search table not found for study: {study_id}")
        raw = json.loads(search_file.read_text(encoding="utf-8"))
        return [DiscoveryRow.model_validate(r) for r in raw]

    def save_counterfactuals(self, study_id: str, results: List[CounterfactualResult]) -> Path:
        """Persist trajectory intervention counterfactual diagnoses."""
        self._reject_if_final(study_id)
        study_dir = self._get_study_dir(study_id)
        if not study_dir.exists():
            raise FileNotFoundError(f"Study directory not found: {study_dir}")

        cf_file = study_dir / "counterfactuals.json"
        payload = [c.model_dump() for c in results]
        cf_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return cf_file

    def save_sandbox(self, study_id: str, result: SandboxPolicyResult) -> Path:
        """Persist policy intervention sandbox results."""
        self._reject_if_final(study_id)
        study_dir = self._get_study_dir(study_id)
        if not study_dir.exists():
            raise FileNotFoundError(f"Study directory not found: {study_dir}")

        sb_file = study_dir / "sandbox.json"
        sb_file.write_text(json.dumps(result.model_dump(), indent=2), encoding="utf-8")
        return sb_file

    def save_scoreboard(self, study_id: str, entries: List[ScoreboardEntry]) -> Path:
        """Persist matched evaluation scoreboard results across sealed scenarios."""
        self._reject_if_final(study_id)
        study_dir = self._get_study_dir(study_id)
        if not study_dir.exists():
            raise FileNotFoundError(f"Study directory not found: {study_dir}")

        sc_file = study_dir / "scoreboard.json"
        payload = [e.model_dump() for e in entries]
        sc_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return sc_file

    def save_study_note(self, study_id: str, note: StudyNote, overwrite: bool = False) -> Path:
        """
        Persist the final auditable StudyNote.
        Guards against accidental overwriting of completed studies.
        """
        study_dir = self._get_study_dir(study_id)
        if not study_dir.exists():
            study_dir.mkdir(parents=True, exist_ok=True)

        note_file = study_dir / "note.json"
        if note_file.exists() and not overwrite:
            raise StudyLedgerError(
                f"Study note already exists at {note_file}. "
                "Append-only protection forbids overwriting finalized notes."
            )

        note_file.write_text(json.dumps(note.model_dump(), indent=2), encoding="utf-8")
        return note_file

    def get_study_note(self, study_id: str) -> StudyNote:
        """Load and parse the final StudyNote for an audited study."""
        study_dir = self._get_study_dir(study_id)
        note_file = study_dir / "note.json"
        if not note_file.exists():
            raise FileNotFoundError(f"Study note not found: {note_file}")
        raw = json.loads(note_file.read_text(encoding="utf-8"))
        return StudyNote.model_validate(raw)

    def list_studies(self) -> List[str]:
        """List all study identifiers registered in the studies directory."""
        if not self.studies_dir.exists():
            return []
        studies = []
        for p in self.studies_dir.iterdir():
            if p.is_dir() and p.name not in ("sealed", ".git"):
                studies.append(p.name)
        return sorted(studies)
