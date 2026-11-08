"""Unit and integration tests for adversarial scenario discovery and DEV split quarantine."""

import pytest

from backend.app.schemas import ScenarioConfig, ScenarioSplit
from backend.app.scaffolding.adversarial.quarantine import ScenarioQuarantineEnforcer
from backend.app.scaffolding.adversarial.discovery import (
    AdversarialDiscoveryResult,
    AdversarialScenarioDiscovery,
    AdversarialSearchParameters,
)


def test_scenario_quarantine_enforcer_heldout_rejection():
    """Verify that any access to HELD_OUT scenarios or chronics raises PermissionError."""
    # Held-out scenario names
    with pytest.raises(PermissionError, match="ACCESS DENIED"):
        ScenarioQuarantineEnforcer.assert_dev_only("heldout_chronic_0000_normal")

    with pytest.raises(PermissionError, match="ACCESS DENIED"):
        ScenarioQuarantineEnforcer.assert_dev_only("heldout_chronic_0002_corridor")

    with pytest.raises(PermissionError, match="ACCESS DENIED"):
        ScenarioQuarantineEnforcer.assert_dev_only("held_out_custom_probe")

    with pytest.raises(PermissionError, match="ACCESS DENIED"):
        ScenarioQuarantineEnforcer.assert_dev_only("heldout_eval_trial")

    # Held-out chronics (0 and 2)
    with pytest.raises(PermissionError, match="ACCESS DENIED"):
        ScenarioQuarantineEnforcer.assert_dev_chronic(0)

    with pytest.raises(PermissionError, match="ACCESS DENIED"):
        ScenarioQuarantineEnforcer.assert_dev_chronic(2)

    # Boolean helpers
    assert ScenarioQuarantineEnforcer.is_dev_scenario("heldout_chronic_0000_normal") is False
    assert ScenarioQuarantineEnforcer.is_dev_chronic(0) is False
    assert ScenarioQuarantineEnforcer.is_dev_chronic(2) is False


def test_scenario_quarantine_enforcer_dev_allowed():
    """Verify that DEV scenarios and chronics pass quarantine assertions."""
    # Must pass without raising
    ScenarioQuarantineEnforcer.assert_dev_only("dev_chronic_0003_overload")
    ScenarioQuarantineEnforcer.assert_dev_only("dev_chronic_0001_congest")
    ScenarioQuarantineEnforcer.assert_dev_only("dev_adversarial_test_01")

    ScenarioQuarantineEnforcer.assert_dev_chronic(1)
    ScenarioQuarantineEnforcer.assert_dev_chronic(3)

    assert ScenarioQuarantineEnforcer.is_dev_scenario("dev_chronic_0003_overload") is True
    assert ScenarioQuarantineEnforcer.is_dev_chronic(1) is True
    assert ScenarioQuarantineEnforcer.is_dev_chronic(3) is True


def test_adversarial_discovery_rejects_held_out():
    """Verify discovery engine aborts immediately if configured with held-out chronics or scenarios."""
    discovery = AdversarialScenarioDiscovery()

    # Held-out chronic 0
    params_c0 = AdversarialSearchParameters(base_chronic_id=0)
    with pytest.raises(PermissionError, match="ACCESS DENIED"):
        discovery.discover_scenarios(params_c0)

    # Held-out chronic 2
    params_c2 = AdversarialSearchParameters(base_chronic_id=2)
    with pytest.raises(PermissionError, match="ACCESS DENIED"):
        discovery.discover_scenarios(params_c2)

    # Held-out scenario ID
    params_scen = AdversarialSearchParameters(
        base_chronic_id=1, scenario_id="heldout_chronic_0002_corridor"
    )
    with pytest.raises(PermissionError, match="ACCESS DENIED"):
        discovery.discover_scenarios(params_scen)


def test_adversarial_discovery_on_dev_chronic():
    """Verify discovery engine searches candidate line disturbances on DEV chronic 1."""
    discovery = AdversarialScenarioDiscovery()
    params = AdversarialSearchParameters(
        base_chronic_id=1,
        candidate_lines=[1, 3],
        min_step=1,
        max_step=2,
        max_disturbances_per_scenario=1,
        search_budget_episodes=2,
        target_controller="simple_heuristic",
        max_steps_per_episode=3,
    )

    results = discovery.discover_scenarios(params)
    assert len(results) >= 1
    first_res = results[0]

    assert isinstance(first_res, AdversarialDiscoveryResult)
    assert first_res.base_chronic_id == 1
    assert "dev_adversarial" in first_res.discovered_scenario_id
    assert len(first_res.disturbances) >= 1
    assert first_res.baseline_survival_steps > 0
    assert first_res.scenario_config.split == ScenarioSplit.DEV

    # Test registry export
    exported_config = discovery.export_to_scenario_registry(first_res)
    assert isinstance(exported_config, ScenarioConfig)
    assert exported_config.split == ScenarioSplit.DEV
    assert ScenarioQuarantineEnforcer.is_dev_scenario(exported_config.id) is True
