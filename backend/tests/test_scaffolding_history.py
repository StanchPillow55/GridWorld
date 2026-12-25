"""Unit and integration tests for cross-experiment history repository and strategy revision."""

import pytest
from pathlib import Path

from backend.app.schemas import (
    ActionProposal,
    ActionType,
    ControllerType,
    ExperimentMetrics,
    ExperimentRecord,
    GridTopology,
    ProvenanceMetadata,
    ReplayData,
    ResourceUsage,
    StepObservation,
)
from backend.app.scaffolding.history.repository import (
    ExperimentHistoryRepository,
    FailureDiagnosis,
    HistoryFilter,
)
from backend.app.scaffolding.history.revision import (
    StrategyRevisionEngine,
    StrategyRevisionPlan,
)


def _make_dummy_record(
    exp_id: str,
    scenario_id: str,
    controller_type: ControllerType,
    survived: bool = False,
    hard_failure: bool = True,
    survival_steps: int = 5,
    overload_severity: float = 1.5,
) -> ExperimentRecord:
    return ExperimentRecord(
        id=exp_id,
        scenario_id=scenario_id,
        controller_type=controller_type,
        timestamp="2026-11-08T12:00:00Z",
        provenance=ProvenanceMetadata(
            timestamp_utc="2026-11-08T12:00:00Z",
            python_version="3.12.7",
            grid2op_version="1.12.6",
            backend_class="PandaPowerBackend",
            platform="Darwin",
            env_name="l2rpn_case14_sandbox",
            chronic_subpath="1",
            chronic_id=1,
            start_step=0,
            seed=42,
            max_steps=30,
            disturbances=[],
        ),
        metrics=ExperimentMetrics(
            survival_steps=survival_steps,
            max_steps=30,
            survived=survived,
            hard_failure=hard_failure,
            peak_line_utilization=1.15,
            mean_line_utilization=0.75,
            overload_violations=3,
            overload_severity=overload_severity,
            actions_taken=2,
            invalid_actions=0,
            execution_time_ms=500.0,
            resource_usage=ResourceUsage(simulation_calls=5),
            fallback_used=False,
        ),
    )


def test_experiment_history_repository_query_and_quarantine(tmp_path: Path):
    """Verify repository querying respects quarantine filters and criteria."""
    # Write 1 dev failure, 1 dev success, and 1 held-out failure
    dev_fail = _make_dummy_record("exp_dev_fail", "dev_chronic_0003_overload", ControllerType.NOOP, survived=False, hard_failure=True)
    dev_ok = _make_dummy_record("exp_dev_ok", "dev_chronic_0001_congest", ControllerType.SIMPLE_HEURISTIC, survived=True, hard_failure=False)
    held_fail = _make_dummy_record("exp_held_fail", "heldout_chronic_0002_corridor", ControllerType.NOOP, survived=False, hard_failure=True)

    for rec in (dev_fail, dev_ok, held_fail):
        path = tmp_path / f"{rec.id}_summary.json"
        path.write_text(rec.model_dump_json(indent=2))

    repo = ExperimentHistoryRepository(experiments_dir=tmp_path)

    # 1. Query with exclude_held_out=True (default)
    records = repo.query_experiments(HistoryFilter(exclude_held_out=True))
    scenario_ids = [r.scenario_id for r in records]
    assert "dev_chronic_0003_overload" in scenario_ids
    assert "dev_chronic_0001_congest" in scenario_ids
    assert "heldout_chronic_0002_corridor" not in scenario_ids

    # 2. Query only failures
    fail_records = repo.query_experiments(HistoryFilter(only_failures=True, exclude_held_out=True))
    assert len(fail_records) == 1
    assert fail_records[0].id == "exp_dev_fail"


def test_experiment_history_diagnosis(tmp_path: Path):
    """Verify automated diagnosis extracts critical failure parameters."""
    rec = _make_dummy_record("exp_diag_test", "dev_chronic_0003_overload", ControllerType.NOOP, survived=False, hard_failure=True)
    (tmp_path / f"{rec.id}_summary.json").write_text(rec.model_dump_json(indent=2))

    # Create accompanying replay data
    replay = ReplayData(
        experiment_id=rec.id,
        scenario_id=rec.scenario_id,
        controller_type=rec.controller_type,
        provenance=rec.provenance,
        metrics=rec.metrics,
        topology=GridTopology(
            name="case14",
            n_sub=14,
            n_line=20,
            n_gen=6,
            n_load=11,
            substations=[],
            lines=[],
            generators=[],
            loads=[],
        ),
        steps=[
            StepObservation(
                step=0,
                max_rho=0.8,
                mean_rho=0.5,
                line_rhos=[0.5] * 20,
                line_status=[True] * 20,
                total_load_mw=100.0,
                total_gen_mw=100.0,
                action_taken=ActionProposal(action_type=ActionType.NOOP),
                reward=0.0,
                done=False,
            ),
            StepObservation(
                step=1,
                max_rho=1.12,
                mean_rho=0.7,
                line_rhos=[0.6] * 17 + [1.12] + [0.6] * 2,
                line_status=[True] * 20,
                total_load_mw=100.0,
                total_gen_mw=100.0,
                action_taken=ActionProposal(action_type=ActionType.NOOP),
                reward=0.0,
                done=True,
                done_reason="Thermal cascade collapse",
            ),
        ],
    )
    (tmp_path / f"{rec.id}_replay.json").write_text(replay.model_dump_json(indent=2))

    repo = ExperimentHistoryRepository(experiments_dir=tmp_path)
    diagnosis = repo.diagnose_failures("exp_diag_test")
    assert isinstance(diagnosis, FailureDiagnosis)
    assert diagnosis.critical_line == 17
    assert diagnosis.critical_line_rho == 1.12
    assert diagnosis.diagnosis_category == "thermal_cascade"
    assert diagnosis.quarantine_verified is True


def test_strategy_revision_engine_held_out_quarantine():
    """Verify StrategyRevisionEngine raises PermissionError if held-out records are supplied."""
    engine = StrategyRevisionEngine()
    held_rec = _make_dummy_record("exp_held", "heldout_chronic_0000_normal", ControllerType.SIMULATION_PLANNER)

    with pytest.raises(PermissionError, match="ACCESS DENIED"):
        engine.propose_revision(ControllerType.SIMULATION_PLANNER, history=[held_rec])


def test_strategy_revision_engine_dev_adaptation():
    """Verify StrategyRevisionEngine generates actionable parameter revisions for DEV failures."""
    engine = StrategyRevisionEngine()

    dev_fails = [
        _make_dummy_record("exp_p1", "dev_chronic_0003_overload", ControllerType.SIMULATION_PLANNER, survival_steps=4),
        _make_dummy_record("exp_p2", "dev_chronic_0001_congest", ControllerType.SIMULATION_PLANNER, survival_steps=6),
    ]

    plan = engine.propose_revision(ControllerType.SIMULATION_PLANNER, history=dev_fails)
    assert isinstance(plan, StrategyRevisionPlan)
    assert plan.controller_type == ControllerType.SIMULATION_PLANNER
    assert plan.quarantined_held_out is True
    assert plan.recommended_parameters["forecast_budget"] > plan.current_parameters["forecast_budget"]
    assert "forecast_budget" in plan.rationale
    assert set(plan.evidence_experiment_ids) == {"exp_p1", "exp_p2"}
