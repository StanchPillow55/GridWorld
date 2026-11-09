"""Sealed-evaluation gate.

Hash verification does not authorize execution. This module refuses to run
sealed scenarios. Direct LLM remains an unmatched arm in the contract and is
not treated as equal compute with the planner.
"""

from __future__ import annotations

from typing import Any, Dict


class SealedEvaluationUnauthorized(PermissionError):
    """Raised when a caller tries to execute or tune on the sealed manifest."""


def matched_comparison_contract() -> Dict[str, Any]:
    return {
        "matched_controllers": ["simulation_planner", "patched_policy"],
        "unmatched_controllers": ["direct_llm"],
        "shared_forecast_budget": 5,
        "shared_catalog_cap": 8,
        "resource_vector": ["simulation_calls", "model_calls", "tokens", "wall_time_ms"],
        "note": (
            "direct_llm may be displayed only as an unmatched arm. Its model-call "
            "cost is not a forecast budget and must not be described as equal compute."
        ),
    }


def evaluate_sealed(*args: Any, authorization: str = "", discovery_closed: bool = False, **kwargs: Any) -> None:
    """Refuse sealed execution.

    A matching hash file, a closed discovery log, and a caller-supplied token
    are not sufficient authorization inside this process. An independent
    evaluator has to run that study outside the builder.
    """
    del args, kwargs
    if not discovery_closed:
        raise SealedEvaluationUnauthorized("Discovery is not closed. Sealed scenarios stay unread.")
    if not authorization:
        raise SealedEvaluationUnauthorized(
            "No sealed-evaluation authorization was provided. The manifest hash is not permission to run it."
        )
    raise SealedEvaluationUnauthorized(
        "Sealed scenario execution is not available to the builder. "
        "Authorization must be exercised by an independent evaluator after the code is frozen."
    )
