import json
from pathlib import Path
import pytest

from backend.app.lab.seal import (
    DEFAULT_HASH_PATH,
    DEFAULT_MANIFEST_PATH,
    SealIntegrityError,
    SealedDataQuarantineError,
    assert_not_sealed,
    compute_manifest_hash,
    get_sealed_chronic_ids,
    get_sealed_scenario_ids,
    load_sealed_manifest,
    verify_seal_manifest,
)


def test_sealed_manifest_hash_matches_sha256():
    """Verify that the committed sealed manifest matches its SHA-256 digest."""
    assert DEFAULT_MANIFEST_PATH.exists(), "Manifest file must exist"
    assert DEFAULT_HASH_PATH.exists(), "SHA-256 file must exist"

    computed = compute_manifest_hash(DEFAULT_MANIFEST_PATH)
    expected = DEFAULT_HASH_PATH.read_text(encoding="utf-8").strip()

    assert computed == expected, f"Hash mismatch: {computed} != {expected}"
    assert verify_seal_manifest(DEFAULT_MANIFEST_PATH, DEFAULT_HASH_PATH) is True


def test_sealed_manifest_tamper_detection(tmp_path):
    """Verify that modifying the manifest file triggers SealIntegrityError."""
    # Create a temporary copy and tamper with it
    tampered_manifest = tmp_path / "manifest.json"
    tampered_hash = tmp_path / "manifest.sha256"

    content = DEFAULT_MANIFEST_PATH.read_text(encoding="utf-8")
    tampered_hash.write_text(compute_manifest_hash(DEFAULT_MANIFEST_PATH))

    # Tamper with content
    tampered_data = json.loads(content)
    tampered_data["description"] = "TAMPERED CONTENT"
    tampered_manifest.write_text(json.dumps(tampered_data))

    with pytest.raises(SealIntegrityError) as exc_info:
        verify_seal_manifest(tampered_manifest, tampered_hash)
    assert "Sealed manifest integrity violation" in str(exc_info.value)


def test_sealed_manifest_structure():
    """Verify exact pre-registered attack structure in sealed manifest."""
    manifest = load_sealed_manifest(DEFAULT_MANIFEST_PATH, DEFAULT_HASH_PATH)
    scenarios = manifest.get("sealed_scenarios", [])

    assert len(scenarios) == 6, "Expected 6 sealed scenario attacks (2 chronics x 3 lines)"

    chronic_ids = {s["chronic_id"] for s in scenarios}
    assert chronic_ids == {10, 11}, "Expected chronics 10 and 11"

    lines_attacked = {s["disturbances"][0]["line_id"] for s in scenarios}
    assert lines_attacked == {0, 5, 9}, "Expected lines 0, 5, and 9"

    for s in scenarios:
        assert s["seed"] == 42
        assert s["horizon"] == 10
        assert s["disturbances"][0]["step"] == 4
        assert s["disturbances"][0]["action"] == "disconnect"


def test_assert_not_sealed_enforces_quarantine():
    """Verify that assert_not_sealed rejects sealed chronics and scenario IDs."""
    # Must reject chronics 10 and 11
    with pytest.raises(SealedDataQuarantineError):
        assert_not_sealed(10)

    with pytest.raises(SealedDataQuarantineError):
        assert_not_sealed("11")

    # Must reject sealed scenario IDs
    with pytest.raises(SealedDataQuarantineError):
        assert_not_sealed("sealed_chronic10_line0_step4")

    with pytest.raises(SealedDataQuarantineError):
        assert_not_sealed("sealed_any_unknown_id")


def test_assert_not_sealed_permits_discovery_scenarios():
    """Verify that discovery chronics and scenarios pass quarantine check cleanly."""
    # Permitted discovery chronics
    assert_not_sealed(1)
    assert_not_sealed("1")
    assert_not_sealed(3)
    assert_not_sealed("dev_chronic_0001_congest")
    assert_not_sealed("dev_chronic_0003_overload")
