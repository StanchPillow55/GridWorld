import ast
import hashlib
import json
from pathlib import Path

import pytest

from backend.app.evaluation.runner import ExperimentRunner
from backend.app.lab.counterfactual import judge_swap
from backend.app.lab.discovery import load_discovery_space
from backend.app.lab.memory import load_discovery_archive
from backend.app.lab.revision import PRE_REGISTERED_FORECAST_CAP
from backend.app.lab.scoreboard import FORECAST_CAP, USER_AUTHORIZED_SEALED_EVAL
from backend.app.lab.traffic.discovery import (
    DISCOVERY_STUDY_ID,
    TrafficBoundaryError,
    execute_traffic_study,
    load_traffic_space,
    run_traffic_discovery,
)
from backend.app.lab.traffic.cycle import execute_traffic_cycle
from backend.app.lab.traffic.memory import TrafficMemoryError, load_traffic_archive
from backend.app.lab.traffic.physics import CorridorSpec
from backend.app.lab.traffic.revision import revise_traffic
from backend.app.lab.traffic.runner import fixed_choose, planner_choose, run_episode
from backend.app.lab.traffic.seal_gate import TrafficSealUnauthorized, evaluate_traffic_sealed
from backend.app.lab.schemas import StudyOutcome
from backend.app.lab.study import STUDY_ID

TRAFFIC_SEAL_HASH = "78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89"
GRID_SEAL_HASH = "550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60"
RESOURCE_KEYS = {"forecasts", "model_calls", "tokens", "wall_time_ms"}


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


def _guard_reads(monkeypatch):
    original_text = Path.read_text
    original_bytes = Path.read_bytes

    def guarded_text(self, *args, **kwargs):
        if "sealed" in Path(self).parts:
            raise AssertionError(f"opened sealed path {self}")
        return original_text(self, *args, **kwargs)

    def guarded_bytes(self, *args, **kwargs):
        if "sealed" in Path(self).parts:
            raise AssertionError(f"opened sealed path {self}")
        return original_bytes(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", guarded_text)
    monkeypatch.setattr(Path, "read_bytes", guarded_bytes)


def test_level3_modules_do_not_import_either_seal():
    root = Path("backend/app/lab/traffic")
    for name in ("discovery.py", "memory.py", "cycle.py", "revision.py", "physics.py", "runner.py"):
        text = (root / name).read_text(encoding="utf-8")
        imported = " ".join(_imports(root / name))
        assert "seal_gate" not in imported
        assert "scoreboard" not in imported
        assert "ExperimentRunner" not in text
        assert "studies/sealed" not in text
        assert "traffic/sealed" not in text


def test_discovery_and_memory_do_not_open_seals_and_the_cycle_stops(tmp_path, monkeypatch):
    _guard_reads(monkeypatch)

    def grid_runner(self, request):
        raise AssertionError("Level 3 used the grid ExperimentRunner")

    def grid_space(*args, **kwargs):
        raise AssertionError("Level 3 walked the grid discovery space")

    monkeypatch.setattr(ExperimentRunner, "run_experiment", grid_runner)
    monkeypatch.setattr("backend.app.lab.discovery.load_discovery_space", grid_space)
    studies = tmp_path / "studies"
    note = execute_traffic_study("abc123", studies_dir=studies)
    rows = json.loads((studies / DISCOVERY_STUDY_ID / "search.json").read_text(encoding="utf-8"))
    by_id = {row["disturbance_id"]: row for row in rows}
    assert [row["disturbance_id"] for row in rows] == [0, 1, 2, 3]
    assert by_id[0]["classification"] == "planner_survived"
    assert by_id[1]["classification"] == "planner_survived"
    assert by_id[2]["classification"] == "planner_survived"
    assert by_id[3]["classification"] == "both_failed_distinct_horizons"
    assert all(row["classification"] != "non_trivial_failure" for row in rows)
    assert by_id[3]["planner_survived"] is False and by_id[3]["noop_survived"] is False
    assert by_id[1]["noop_survived"] is False and by_id[1]["planner_survived"] is True
    for row in rows:
        assert set(row["planner_resources"]) == RESOURCE_KEYS
        assert set(row["noop_resources"]) == RESOURCE_KEYS
        assert "total" not in row["planner_resources"]
        assert row["planner_resources"]["model_calls"] == 0
        assert row["planner_resources"]["tokens"] == 0
        assert row["noop_resources"]["forecasts"] == 0
        assert row["replay_divergence"] == 0.0
    assert note.domain == "traffic.single_lane_corridor"
    assert note.outcome == StudyOutcome.NEGATIVE_RESULT
    assert note.status.value == "discovery_closed"
    assert note.scoreboard == []
    assert note.sealed_table == []
    assert note.sealed_manifest_hash == TRAFFIC_SEAL_HASH
    assert "Full table:" in note.limitations
    assert "both_failed_distinct_horizons" in note.limitations
    assert load_traffic_archive(studies).negative_studies == [DISCOVERY_STUDY_ID]

    def boom(*args, **kwargs):
        raise AssertionError("cycle ran a disturbance after the traffic space was exhausted")

    monkeypatch.setattr("backend.app.lab.traffic.cycle.run_traffic_discovery", boom)
    cycle = execute_traffic_cycle("abc123", studies_dir=studies)
    assert cycle.outcome == StudyOutcome.NOTHING_LEFT_TO_TEST
    assert cycle.level2 is not None
    assert cycle.level2.acquisition == "nothing_left_to_test"
    assert cycle.level2.revision == "no_revision"
    assert cycle.level2.forecast_cap == 3
    assert cycle.scoreboard == []
    assert cycle.sealed_table == []
    assert "No extra disturbance was run." in cycle.limitations
    assert "grid planner forecast cap of 5" in cycle.limitations


def test_opening_either_seal_from_traffic_memory_fails(tmp_path):
    grid_manifest = Path("studies/sealed/manifest.json")
    traffic_manifest = Path("studies/traffic/sealed/manifest.json")
    before_grid = hashlib.sha256(grid_manifest.read_bytes()).hexdigest()
    before_traffic = hashlib.sha256(traffic_manifest.read_bytes()).hexdigest()
    with pytest.raises(TrafficMemoryError):
        load_traffic_archive(Path("studies/sealed"))
    with pytest.raises(TrafficMemoryError):
        load_traffic_archive(Path("studies/traffic/sealed"))
    planted = tmp_path / "studies"
    sealed = planted / "sealed"
    sealed.mkdir(parents=True)
    (sealed / "manifest.json").write_text('{"sealed_scenarios":[]}', encoding="utf-8")
    own = planted / "traffic" / "sealed"
    own.mkdir(parents=True)
    (own / "manifest.json").write_text('{"sealed_scenarios":[]}', encoding="utf-8")
    archive = load_traffic_archive(planted)
    assert archive.rows == []
    assert hashlib.sha256(grid_manifest.read_bytes()).hexdigest() == before_grid == GRID_SEAL_HASH
    assert hashlib.sha256(traffic_manifest.read_bytes()).hexdigest() == before_traffic == TRAFFIC_SEAL_HASH


def test_default_traffic_seal_refuses_without_reading_or_running(monkeypatch):
    def boom(self, *args, **kwargs):
        raise AssertionError(f"sealed file was read: {self}")

    monkeypatch.setattr(Path, "read_text", boom)
    monkeypatch.setattr(Path, "read_bytes", boom)

    def ran():
        raise AssertionError("traffic seal executed")

    with pytest.raises(TrafficSealUnauthorized):
        evaluate_traffic_sealed(runner=ran)
    with pytest.raises(TrafficSealUnauthorized):
        evaluate_traffic_sealed(authorization="", discovery_closed=True, manifest_hash=TRAFFIC_SEAL_HASH, runner=ran)
    with pytest.raises(TrafficSealUnauthorized):
        evaluate_traffic_sealed(
            authorization=USER_AUTHORIZED_SEALED_EVAL,
            discovery_closed=True,
            manifest_hash=TRAFFIC_SEAL_HASH,
            runner=ran,
        )
    with pytest.raises(TrafficSealUnauthorized):
        evaluate_traffic_sealed(authorization="user-authorized-traffic-sealed-eval", discovery_closed=False, runner=ran)


def test_traffic_seal_is_disjoint_from_discovery_and_was_not_executed():
    manifest = json.loads(Path("studies/traffic/sealed/manifest.json").read_text(encoding="utf-8"))
    space = json.loads(Path("studies/traffic/discovery_space.json").read_text(encoding="utf-8"))
    recorded = Path("studies/traffic/sealed/manifest.sha256").read_text(encoding="utf-8").strip()
    digest = hashlib.sha256(Path("studies/traffic/sealed/manifest.json").read_bytes()).hexdigest()
    assert digest == recorded == space["sealed_manifest_hash"] == TRAFFIC_SEAL_HASH
    discovery_ids = {item["disturbance_id"] for item in space["disturbances"]}
    sealed_ids = {row["disturbance_id"] for row in manifest["sealed_scenarios"]}
    sealed_routes = {row["route_id"] for row in manifest["sealed_scenarios"]}
    assert space["route_id"] == 1
    assert space["injection_step"] == 2
    assert discovery_ids == {0, 1, 2, 3}
    assert sealed_ids == {4, 5}
    assert sealed_routes == {2, 3}
    assert {row["injection_step"] for row in manifest["sealed_scenarios"]} == {4}
    assert discovery_ids.isdisjoint(sealed_ids)
    assert space["domain"] == "traffic.single_lane_corridor"
    assert space["budgets"]["forecast_budget"] == 3
    assert manifest["physics"]["catalog"] == space["catalog"] == ["noop", "meter"]
    loaded = load_traffic_space()
    with pytest.raises(TrafficBoundaryError):
        run_traffic_discovery(loaded.model_copy(update={"route_id": 2}))
    poisoned = loaded.model_copy(deep=True)
    poisoned.disturbances[0].disturbance_id = 4
    with pytest.raises(TrafficBoundaryError):
        run_traffic_discovery(poisoned)


def test_grid_forecast_cap_and_study_001_stay_unchanged():
    grid_space = json.loads(Path("studies/discovery_space.json").read_text(encoding="utf-8"))
    study = json.loads(Path("studies/study_001_chronic1_planner/note.json").read_text(encoding="utf-8"))
    level2 = json.loads(Path("studies/study_level2_cycle/note.json").read_text(encoding="utf-8"))
    assert grid_space["budgets"]["forecast_budget"] == 5
    assert PRE_REGISTERED_FORECAST_CAP == 5
    assert FORECAST_CAP == 5
    assert USER_AUTHORIZED_SEALED_EVAL == "user-authorized-sealed-eval"
    assert study["outcome"] == "negative_result"
    assert study["status"] == "discovery_closed"
    assert study["scoreboard"] == []
    assert study["git_commit"] == "7607f911a6b8ecd57d472ae86364eede87eb76ef"
    assert study["sealed_manifest_hash"] == GRID_SEAL_HASH
    assert level2["outcome"] == "nothing_left_to_test"
    assert level2["level2"]["revision"] == "no_revision"
    assert level2["level2"]["forecast_cap"] == 5
    assert level2["git_commit"] == "24fa3145ae4fe155ac8a9e35c8990794ecc61f25"
    archive = load_discovery_archive()
    assert STUDY_ID in archive.negative_studies
    assert {row.chronic_id for row in archive.rows if row.study_id != "study_level2_chronic4"} == {1}
    assert {row.line_id for row in archive.rows if row.study_id == "study_level2_chronic4"} == set(range(20))
    assert "study_level3_traffic_discovery" not in archive.study_outcomes
    assert load_discovery_space().budgets["forecast_budget"] == 5


def test_grid_memory_does_not_ingest_a_traffic_failure(tmp_path):
    studies = tmp_path / "studies"
    traffic = studies / "study_level3_traffic_discovery"
    traffic.mkdir(parents=True)
    (traffic / "space.json").write_text(
        json.dumps({"domain": "traffic.single_lane_corridor", "route_id": 1, "injection_step": 2}),
        encoding="utf-8",
    )
    (traffic / "search.json").write_text(
        json.dumps([{
            "line_id": 0,
            "disturbance_id": 0,
            "injection_step": 2,
            "classification": "non_trivial_failure",
            "planner_survived": False,
            "noop_survived": True,
        }]),
        encoding="utf-8",
    )
    (traffic / "note.json").write_text('{"outcome":"negative_result","sealed_manifest_hash":"traffic"}', encoding="utf-8")
    grid = studies / "study_grid"
    grid.mkdir()
    (grid / "space.json").write_text(
        '{"space_id":"case14","domain":"grid2op.l2rpn_case14_sandbox","chronic_id":1,"seed":42,"injection_step":2}',
        encoding="utf-8",
    )
    (grid / "search.json").write_text(
        '[{"line_id":0,"injection_step":2,"classification":"planner_survived","planner_survived":true,"noop_survived":true}]',
        encoding="utf-8",
    )
    archive = load_discovery_archive(studies)
    assert [row.study_id for row in archive.rows] == ["study_grid"]
    assert all(row.classification != "non_trivial_failure" for row in archive.rows)
    traffic_archive = load_traffic_archive(studies)
    assert [row.disturbance_id for row in traffic_archive.rows] == [0]
    assert "study_grid" not in traffic_archive.study_outcomes


def test_malformed_corridor_action_stays_invalid():
    spec = CorridorSpec(
        route_id=1,
        disturbance_id=0,
        residual_capacity=3,
        seed=42,
        horizon=2,
        injection_step=2,
        jam_limit=5,
        base_capacity=4,
        base_inflow=3,
        meter_inflow=1,
        initial_queue=0,
        forecast_cap=3,
        catalog=("noop", "meter"),
    )

    def choose(queue, step):
        del queue, step
        return "fly", 0, False

    episode = run_episode(spec, choose)
    assert episode.actions == ["step 1:INVALID", "step 2:INVALID"]
    assert episode.invalid_actions == 2
    assert episode.model_calls == 0
    assert episode.tokens == 0
    assert "noop" not in " ".join(episode.actions)


def test_null_swap_is_unexplained_and_a_real_change_is_not_exogenous():
    space = load_traffic_space()
    mild = next(item for item in space.disturbances if item.disturbance_id == 0)
    tight = next(item for item in space.disturbances if item.disturbance_id == 1)
    mild_spec = CorridorSpec(
        route_id=space.route_id,
        disturbance_id=mild.disturbance_id,
        residual_capacity=mild.residual_capacity,
        seed=space.seed,
        horizon=space.horizon,
        injection_step=space.injection_step,
        jam_limit=space.jam_limit,
        base_capacity=space.base_capacity,
        base_inflow=space.base_inflow,
        meter_inflow=space.meter_inflow,
        initial_queue=space.initial_queue,
        forecast_cap=3,
        catalog=tuple(space.catalog),
    )
    original = run_episode(mild_spec, planner_choose(mild_spec))
    labels = [item.split(":", 1)[1] for item in original.actions]
    swapped_labels = list(labels)
    swapped_labels[1] = "meter"
    swapped = run_episode(mild_spec, fixed_choose(swapped_labels))
    outcome, _delta, survival_changed = judge_swap(
        original_steps=original.survival_steps,
        substituted_steps=swapped.survival_steps,
        original_survived=original.survived,
        substituted_survived=swapped.survived,
        original_peak=original.peak_queue / space.jam_limit,
        substituted_peak=swapped.peak_queue / space.jam_limit,
    )
    assert outcome == "unexplained_by_single_action"
    assert outcome != "exogenous_collapse"
    assert survival_changed is False

    tight_spec = CorridorSpec(
        route_id=space.route_id,
        disturbance_id=tight.disturbance_id,
        residual_capacity=tight.residual_capacity,
        seed=space.seed,
        horizon=space.horizon,
        injection_step=space.injection_step,
        jam_limit=space.jam_limit,
        base_capacity=space.base_capacity,
        base_inflow=space.base_inflow,
        meter_inflow=space.meter_inflow,
        initial_queue=space.initial_queue,
        forecast_cap=3,
        catalog=tuple(space.catalog),
    )
    planned = run_episode(tight_spec, planner_choose(tight_spec))
    planned_labels = [item.split(":", 1)[1] for item in planned.actions]
    changed = list(planned_labels)
    changed[1] = "noop"
    altered = run_episode(tight_spec, fixed_choose(changed))
    changed_outcome, _delta, _survival = judge_swap(
        original_steps=planned.survival_steps,
        substituted_steps=altered.survival_steps,
        original_survived=planned.survived,
        substituted_survived=altered.survived,
        original_peak=planned.peak_queue / space.jam_limit,
        substituted_peak=altered.peak_queue / space.jam_limit,
    )
    assert changed_outcome == "causal_candidate"
    assert changed_outcome != "exogenous_collapse"


def test_traffic_revision_does_not_raise_its_cap():
    archive = load_traffic_archive(Path("studies"))
    decision = revise_traffic(archive, forecast_cap=3)
    assert decision.forecast_cap == decision.prior_forecast_cap == 3
    with pytest.raises(ValueError):
        revise_traffic(archive, forecast_cap=4)
    with pytest.raises(ValueError):
        from backend.app.lab.revision import revise
        revise(load_discovery_archive(), forecast_cap=6)


def test_recorded_level3_notes_match_the_observed_run():
    discovery = json.loads(Path("studies/study_level3_traffic_discovery/note.json").read_text(encoding="utf-8"))
    cycle = json.loads(Path("studies/study_level3_traffic_cycle/note.json").read_text(encoding="utf-8"))
    rows = json.loads(Path("studies/study_level3_traffic_discovery/search.json").read_text(encoding="utf-8"))
    assert discovery["git_commit"] == "33bbebf21db858bfa18696a0a2d537a92d886c87"
    assert discovery["domain"] == "traffic.single_lane_corridor"
    assert discovery["status"] == "discovery_closed"
    assert discovery["outcome"] == "negative_result"
    assert discovery["scoreboard"] == []
    assert discovery["sealed_table"] == []
    assert discovery["sealed_manifest_hash"] == TRAFFIC_SEAL_HASH
    assert [row["classification"] for row in rows] == [
        "planner_survived",
        "planner_survived",
        "planner_survived",
        "both_failed_distinct_horizons",
    ]
    assert cycle["git_commit"] == discovery["git_commit"]
    assert cycle["outcome"] == "nothing_left_to_test"
    assert cycle["status"] == "completed"
    assert cycle["level2"]["revision"] == "no_revision"
    assert cycle["level2"]["forecast_cap"] == 3
    assert cycle["scoreboard"] == []
    assert cycle["sealed_table"] == []


def test_authorized_traffic_seal_stays_out_of_policy_memory(tmp_path):
    manifest = Path("studies/traffic/sealed/manifest.json")
    before = hashlib.sha256(manifest.read_bytes()).hexdigest()
    payload = evaluate_traffic_sealed(
        authorization="user-authorized-traffic-sealed-eval",
        discovery_closed=True,
        manifest_hash=TRAFFIC_SEAL_HASH,
    )
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == before == TRAFFIC_SEAL_HASH
    assert payload["administration"] == "same_author_preregistered"
    assert payload["blinded"] is False
    assert payload["independently_administered"] is False
    assert payload["feeds_policy_selection"] is False
    assert len(payload["rows"]) == 4
    assert {row["route_id"] for row in payload["rows"]} == {2, 3}
    assert {row["disturbance_id"] for row in payload["rows"]} == {4, 5}
    for row in payload["rows"]:
        assert set(row["planner_resources"]) == RESOURCE_KEYS
        assert set(row["noop_resources"]) == RESOURCE_KEYS
        assert row["classification"] in {
            "non_trivial_failure",
            "planner_survived",
            "outage_sufficient",
            "both_failed_distinct_horizons",
        }

    studies = tmp_path / "studies"
    planted = studies / "study_sealed_traffic_routes_2_3"
    planted.mkdir(parents=True)
    (planted / "space.json").write_text(
        json.dumps({"domain": "traffic.single_lane_corridor", "route_id": 2, "injection_step": 4, "chronic_id": 1}),
        encoding="utf-8",
    )
    (planted / "search.json").write_text(
        json.dumps([{
            "line_id": 4,
            "disturbance_id": 4,
            "route_id": 2,
            "injection_step": 4,
            "classification": "non_trivial_failure",
            "planner_survived": False,
            "noop_survived": True,
        }]),
        encoding="utf-8",
    )
    assert load_traffic_archive(studies).rows == []
    assert load_discovery_archive(studies).rows == []

