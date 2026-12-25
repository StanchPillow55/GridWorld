import ast
import hashlib
from pathlib import Path

import pytest

from backend.app.lab.acquisition import execute_level2_cycle, next_discovery_trial
from backend.app.lab.discovery import load_discovery_space
from backend.app.lab.memory import (
    DiscoveryArchive,
    DiscoveryMemoryRow,
    SealedMemoryAccessError,
    load_discovery_archive,
)
from backend.app.lab.revision import revise
from backend.app.lab.schemas import DiscoverySpaceConfig, StudyOutcome
from backend.app.lab.study import STUDY_ID


def _imports(path: Path) -> list:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            found.append(node.module or "")
            found.extend(alias.name for alias in node.names)
    return found


def _write_discovery(root: Path, study_id: str, lines, *, chronic_id=1, classification="planner_survived", outcome="negative_result", accepted=None):
    study = root / study_id
    study.mkdir(parents=True)
    (study / "space.json").write_text(
        '{"space_id":"case14_chronic1_step2_lines0_19","chronic_id":%d,"seed":42,"injection_step":2,"candidate_lines":[0,1]}' % chronic_id,
        encoding="utf-8",
    )
    rows = []
    for line_id in lines:
        rows.append(
            '{"line_id":%d,"injection_step":2,"classification":"%s","planner_survived":true,"noop_survived":true}'
            % (line_id, classification)
        )
    (study / "search.json").write_text("[" + ",".join(rows) + "]", encoding="utf-8")
    (study / "note.json").write_text(
        '{"outcome":"%s","sealed_manifest_hash":"abc","scoreboard":[]}' % outcome,
        encoding="utf-8",
    )
    if accepted is False:
        (study / "sandbox.json").write_text(
            '{"step":3,"forced_action_id":"A0","accepted":false,"rejection_reason":"regressed"}',
            encoding="utf-8",
        )


def test_level2_modules_do_not_import_the_seal():
    root = Path("backend/app/lab")
    for name in ("memory.py", "acquisition.py", "revision.py"):
        imported = " ".join(_imports(root / name))
        assert "seal" not in imported
        assert "scoreboard" not in imported


def test_opening_the_sealed_directory_fails_and_does_not_change_the_manifest():
    manifest = Path("studies/sealed/manifest.json")
    before = hashlib.sha256(manifest.read_bytes()).hexdigest()
    with pytest.raises(SealedMemoryAccessError):
        load_discovery_archive(Path("studies/sealed"))
    after = hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert before == after


def test_archive_skips_sealed_files_and_keeps_rejected_patches(tmp_path, monkeypatch):
    studies = tmp_path / "studies"
    sealed = studies / "sealed"
    sealed.mkdir(parents=True)
    (sealed / "manifest.json").write_text('{"sealed_scenarios":[{"chronic_id":10}]}', encoding="utf-8")
    leaked = studies / "study_sealed_chronics_10_11"
    leaked.mkdir()
    (leaked / "note.json").write_text(
        '{"outcome":"negative_result","sealed_table":[{"chronic_id":10,"classification":"non_trivial_failure"}]}',
        encoding="utf-8",
    )
    _write_discovery(studies, "study_negative", [0], accepted=False)
    original = Path.read_text

    def guarded(self, *args, **kwargs):
        if "sealed" in Path(self).parts:
            raise AssertionError(f"opened sealed path {self}")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", guarded)
    archive = load_discovery_archive(studies)
    assert archive.negative_studies == ["study_negative"]
    assert [row.line_id for row in archive.rows] == [0]
    assert archive.rows[0].chronic_id == 1
    assert len(archive.rejected_patches) == 1
    assert archive.rejected_patches[0].accepted is False


def test_memory_rejects_a_sealed_chronic_filed_as_discovery(tmp_path):
    studies = tmp_path / "studies"
    _write_discovery(studies, "study_bad", [0], chronic_id=10)
    with pytest.raises(SealedMemoryAccessError):
        load_discovery_archive(studies)


def test_acquisition_walks_preregistered_order_and_ignores_sealed_failures():
    space = DiscoverySpaceConfig(
        space_id="s",
        chronic_id=1,
        injection_step=2,
        candidate_lines=[0, 1, 2],
        seed=42,
        horizon=10,
    )
    archive = DiscoveryArchive(rows=[
        DiscoveryMemoryRow(
            study_id=STUDY_ID, chronic_id=1, seed=42, line_id=0, injection_step=2,
            classification="planner_survived", planner_survived=True, noop_survived=True,
        ),
        DiscoveryMemoryRow(
            study_id=STUDY_ID, chronic_id=1, seed=42, line_id=2, injection_step=2,
            classification="non_trivial_failure", planner_survived=False, noop_survived=True,
        ),
        DiscoveryMemoryRow(
            study_id="study_sealed_chronics_10_11", chronic_id=10, seed=42, line_id=0, injection_step=4,
            classification="non_trivial_failure", planner_survived=False, noop_survived=True,
        ),
    ])
    decision = next_discovery_trial(space, archive)
    assert decision.status == "next_trial"
    assert decision.line_id == 1
    assert decision.chronic_id == 1
    assert decision.line_id != 10


def test_acquisition_stops_when_the_discovery_space_is_exhausted():
    space = DiscoverySpaceConfig(space_id="s", chronic_id=1, injection_step=2, candidate_lines=[0, 1])
    archive = DiscoveryArchive(rows=[
        DiscoveryMemoryRow(
            study_id=STUDY_ID, chronic_id=1, seed=42, line_id=line, injection_step=2,
            classification="planner_survived", planner_survived=True, noop_survived=True,
        )
        for line in (0, 1)
    ])
    archive.rows.append(DiscoveryMemoryRow(
        study_id="sealed", chronic_id=11, seed=42, line_id=9, injection_step=4,
        classification="non_trivial_failure", planner_survived=False, noop_survived=True,
    ))
    decision = next_discovery_trial(space, archive)
    assert decision.status == "nothing_left_to_test"
    assert decision.line_id is None


def test_no_revision_when_the_only_discovery_study_is_negative(tmp_path):
    studies = tmp_path / "studies"
    _write_discovery(studies, STUDY_ID, [0, 1], classification="planner_survived", outcome="negative_result")
    archive = load_discovery_archive(studies)
    decision = revise(archive, forecast_cap=5)
    assert archive.negative_studies == [STUDY_ID]
    assert all(row.classification != "non_trivial_failure" for row in archive.rows)
    assert decision.status == "no_revision"
    assert decision.forecast_cap == decision.prior_forecast_cap == 5
    assert decision.prompt_hash == decision.prior_prompt_hash
    assert decision.applies_to_study_id is None
    with pytest.raises(ValueError):
        revise(archive, forecast_cap=6)


def test_real_discovery_archive_is_exhausted_and_unrevised():
    manifest = Path("studies/sealed/manifest.json")
    before = hashlib.sha256(manifest.read_bytes()).hexdigest()
    archive = load_discovery_archive()
    space = load_discovery_space()
    decision = next_discovery_trial(space, archive)
    revision = revise(archive, forecast_cap=int(space.budgets["forecast_budget"]))
    after = hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert before == after
    assert STUDY_ID in archive.negative_studies
    assert "study_sealed_chronics_10_11" not in archive.study_outcomes
    assert {row.chronic_id for row in archive.rows if row.study_id != "study_level2_chronic4"} == {1}
    assert {row.line_id for row in archive.rows if row.study_id == "study_level2_chronic4"} == set(range(20))
    assert decision.status == "nothing_left_to_test"
    assert revision.status == "no_revision"
    assert revision.forecast_cap == 5


def test_cycle_records_nothing_left_without_running_an_attack(tmp_path):
    studies = tmp_path / "studies"
    _write_discovery(studies, STUDY_ID, [0, 1])
    space = DiscoverySpaceConfig(
        space_id="case14_chronic1_step2_lines0_19",
        chronic_id=1,
        injection_step=2,
        candidate_lines=[0, 1],
        seed=42,
        horizon=10,
        budgets={"forecast_budget": 5, "catalog_cap": 8},
    )

    class Boom:
        def run_experiment(self, request):
            raise AssertionError("Level 2 ran an attack after the discovery space was exhausted")

    note = execute_level2_cycle("abc123", studies_dir=studies, space=space, runner=Boom())
    assert note.outcome == StudyOutcome.NOTHING_LEFT_TO_TEST
    assert note.level2 is not None
    assert note.level2.acquisition == "nothing_left_to_test"
    assert note.level2.revision == "no_revision"
    assert note.level2.forecast_cap == 5
    assert note.scoreboard == []
    assert note.sealed_table == []
    assert "No extra attack was run." in note.limitations
