"""Scenario quarantine enforcement preventing data leakage into held-out evaluation splits."""

from typing import Set, Tuple
from backend.app.schemas import ScenarioSplit
from backend.app.simulator.scenarios import BENCHMARK_SCENARIOS, get_scenario

HELD_OUT_CHRONIC_IDS: Set[int] = {0, 2}
HELD_OUT_PREFIXES: Tuple = ("heldout_", "held_out_")


class ScenarioQuarantineEnforcer:
    """Enforces strict scientific quarantine between DEV and HELD_OUT scenarios.

    Any attempt to execute adversarial search, parameter tuning, or strategy revision
    on a held-out scenario or chronic MUST be rejected immediately with PermissionError.
    """

    @staticmethod
    def assert_dev_only(scenario_id: str) -> None:
        """Verify that scenario_id belongs strictly to the DEV split.

        Raises:
            PermissionError: If scenario_id belongs to HELD_OUT or contains held-out patterns.
        """
        s_id = scenario_id.lower().strip()
        for prefix in ("heldout", "held_out"):
            if prefix in s_id:
                raise PermissionError(
                    f"ACCESS DENIED: Scenario '{scenario_id}' belongs to HELD_OUT evaluation split. "
                    "Adversarial discovery, hyperparameter tuning, and strategy revision are strictly restricted to DEV split."
                )

        if scenario_id in BENCHMARK_SCENARIOS:
            cfg = BENCHMARK_SCENARIOS[scenario_id]
            if cfg.split == ScenarioSplit.HELD_OUT or cfg.chronic_id in HELD_OUT_CHRONIC_IDS:
                raise PermissionError(
                    f"ACCESS DENIED: Scenario '{scenario_id}' is marked as HELD_OUT. "
                    "Evaluation data must remain unobserved during exploration and tuning."
                )

    @staticmethod
    def assert_dev_chronic(chronic_id: int) -> None:
        """Verify that chronic_id belongs strictly to DEV chronics (not 0 or 2).

        Raises:
            PermissionError: If chronic_id is 0 or 2 (reserved for held-out evaluation).
        """
        if chronic_id in HELD_OUT_CHRONIC_IDS:
            raise PermissionError(
                f"ACCESS DENIED: Chronic ID {chronic_id} is reserved for HELD_OUT evaluation. "
                f"Adversarial discovery is restricted to DEV chronics (e.g. 1, 3)."
            )

    @staticmethod
    def is_dev_scenario(scenario_id: str) -> bool:
        """Return True if scenario is in DEV split, False if in HELD_OUT."""
        try:
            ScenarioQuarantineEnforcer.assert_dev_only(scenario_id)
            return True
        except PermissionError:
            return False

    @staticmethod
    def is_dev_chronic(chronic_id: int) -> bool:
        """Return True if chronic is in DEV split, False if in HELD_OUT."""
        return chronic_id not in HELD_OUT_CHRONIC_IDS
