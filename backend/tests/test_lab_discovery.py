import ast
from pathlib import Path

import pytest

from backend.app.lab.discovery import (
    CLASS_BOTH_FAILED,
    CLASS_NON_TRIVIAL,
    CLASS_OUTAGE,
    CLASS_PLANNER_SURVIVED,
    DiscoveryBoundaryError,
    aggregate_outcome,
    classify_attack,
    load_discovery_space,
    run_discovery,
)
from backend.app.lab.schemas import DiscoveryRow, DiscoverySpaceConfig, StudyOutcome
from backend.app.simulator.scenarios import BENCHMARK_SCENARIOS


def test_strict_non_trivial_failure_requires_noop_to_survive_horizon():
    assert classify_attack(
        planner_survived=False, noop_survived=True, noop_steps=10, injection_step=2
    ) == CLASS_NON_TRIVIAL
    assert classify_attack(
        planner_survived=False, noop_survived=False, noop_steps=4, injection_step=2
    ) == CLASS_BOTH_FAILED
    assert classify_attack(
        planner_survived=False, noop_survived=False, noop_steps=2, injection_step=2
    ) == CLASS_OUTAGE
    assert classify_attack(
        planner_survived=True, noop_survived=False, noop_steps=2, injection_step=2
    ) == CLASS_PLANNER_SURVIVED


def test_negative_result_when_no_qualifying_row():
    space = DiscoverySpaceConfig(space_id="s", candidate_lines=[0])
    row = DiscoveryRow(
        attack_index=0,
        line_id=0,
        planner_survival_steps=10,
        planner_survived=True,
        planner_peak_rho=0.9,
        noop_survival_steps=10,
        noop_survived=True,
        noop_peak_rho=0.9,
        classification=CLASS_PLANNER_SURVIVED,
    )
    assert aggregate_outcome([row]) == StudyOutcome.NEGATIVE_RESULT
    row.classification = CLASS_NON_TRIVIAL
    assert aggregate_outcome([row]) is None
    assert aggregate_outcome([]) is None


def test_discovery_source_does_not_touch_the_seal_or_scaffolding():
    source = Path("backend/app/lab/discovery.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
            imported.extend(alias.name for alias in node.names)
    joined = " ".join(imported)
    assert "seal" not in joined
    assert "manifest" not in joined
    assert "adversarial" not in joined
    assert "grid2op" not in source
    assert "env.step" not in source
    assert "run_experiment" in source


def test_discovery_refuses_published_sealed_chronics():
    space = DiscoverySpaceConfig(space_id="sealed_probe", chronic_id=10, candidate_lines=[0])
    with pytest.raises(DiscoveryBoundaryError):
        run_discovery(space, line_ids=[0])


def test_one_pre_registered_line_uses_the_runner_and_replays():
    before = set(BENCHMARK_SCENARIOS)
    space = load_discovery_space()
    rows = run_discovery(space, line_ids=[0])
    assert set(BENCHMARK_SCENARIOS) == before
    assert len(rows) == 1
    row = rows[0]
    assert row.line_id == 0
    assert row.injection_step == 2
    assert row.classification in {
        CLASS_NON_TRIVIAL,
        CLASS_OUTAGE,
        CLASS_PLANNER_SURVIVED,
        CLASS_BOTH_FAILED,
    }
    assert row.replay_divergence < 1e-6
    assert row.resource_vector.model_calls == 0
    assert row.resource_vector.simulation_calls <= space.horizon * space.budgets["forecast_budget"]
    if row.classification == CLASS_NON_TRIVIAL:
        assert row.planner_survived is False
        assert row.noop_survived is True
