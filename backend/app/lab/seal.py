import hashlib
import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Union


class SealIntegrityError(Exception):
    """Raised when the sealed manifest hash does not match the committed SHA-256 digest."""
    pass


class SealedDataQuarantineError(PermissionError):
    """Raised when discovery or tuning code attempts to access a cryptographically sealed scenario or chronic."""
    pass


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_MANIFEST_PATH = PROJECT_ROOT / "studies" / "sealed" / "manifest.json"
DEFAULT_HASH_PATH = PROJECT_ROOT / "studies" / "sealed" / "manifest.sha256"


def compute_manifest_hash(manifest_path: Union[str, Path] = DEFAULT_MANIFEST_PATH) -> str:
    """Compute the SHA-256 hexadecimal digest of the sealed manifest file."""
    p = Path(manifest_path)
    if not p.exists():
        raise FileNotFoundError(f"Sealed manifest file not found: {p}")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify_seal_manifest(
    manifest_path: Union[str, Path] = DEFAULT_MANIFEST_PATH,
    hash_path: Union[str, Path] = DEFAULT_HASH_PATH
) -> bool:
    """Verify that the manifest's current SHA-256 matches the pre-registered digest."""
    p_manifest = Path(manifest_path)
    p_hash = Path(hash_path)

    if not p_manifest.exists():
        raise FileNotFoundError(f"Sealed manifest file not found: {p_manifest}")
    if not p_hash.exists():
        raise FileNotFoundError(f"Sealed hash file not found: {p_hash}")

    computed_hash = compute_manifest_hash(p_manifest)
    expected_hash = p_hash.read_text(encoding="utf-8").strip()

    if computed_hash != expected_hash:
        raise SealIntegrityError(
            f"Sealed manifest integrity violation! Computed SHA-256 ({computed_hash}) "
            f"does not match pre-registered digest ({expected_hash})."
        )
    return True


def load_sealed_manifest(
    manifest_path: Union[str, Path] = DEFAULT_MANIFEST_PATH,
    hash_path: Union[str, Path] = DEFAULT_HASH_PATH
) -> Dict:
    """Verify integrity and load the sealed manifest content."""
    verify_seal_manifest(manifest_path, hash_path)
    p = Path(manifest_path)
    return json.loads(p.read_text(encoding="utf-8"))


def get_sealed_scenario_ids(manifest_path: Union[str, Path] = DEFAULT_MANIFEST_PATH) -> Set[str]:
    """Retrieve all scenario IDs registered in the sealed manifest."""
    data = load_sealed_manifest(manifest_path)
    scenarios = data.get("sealed_scenarios", [])
    return {s["scenario_id"] for s in scenarios if "scenario_id" in s}


def get_sealed_chronic_ids(manifest_path: Union[str, Path] = DEFAULT_MANIFEST_PATH) -> Set[int]:
    """Retrieve all chronic IDs registered in the sealed manifest."""
    data = load_sealed_manifest(manifest_path)
    scenarios = data.get("sealed_scenarios", [])
    return {int(s["chronic_id"]) for s in scenarios if "chronic_id" in s}


def assert_not_sealed(
    scenario_id_or_chronic: Union[str, int],
    manifest_path: Union[str, Path] = DEFAULT_MANIFEST_PATH
) -> None:
    """
    Enforce evaluation quarantine.
    Raises SealedDataQuarantineError if a discovery or search process attempts
    to access a scenario or chronic reserved for sealed evaluation.
    """
    # 1. Check numeric chronic ID
    if isinstance(scenario_id_or_chronic, int) or str(scenario_id_or_chronic).isdigit():
        c_id = int(scenario_id_or_chronic)
        sealed_chronics = get_sealed_chronic_ids(manifest_path)
        if c_id in sealed_chronics:
            raise SealedDataQuarantineError(
                f"Evaluation Quarantine Violation: Chronic {c_id} is in the cryptographically sealed manifest. "
                "Discovery algorithms and policy tuning are forbidden from querying sealed evaluation data."
            )

    # 2. Check scenario ID string
    s_id = str(scenario_id_or_chronic)
    sealed_scenarios = get_sealed_scenario_ids(manifest_path)
    if s_id in sealed_scenarios or s_id.startswith("sealed_"):
        raise SealedDataQuarantineError(
            f"Evaluation Quarantine Violation: Scenario '{s_id}' is in the cryptographically sealed manifest. "
            "Discovery algorithms and policy tuning are forbidden from querying sealed evaluation data."
        )
