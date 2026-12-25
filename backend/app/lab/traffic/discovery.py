"""Traffic discovery.

Loads the traffic discovery-space file only. It does not import the seal gate
and it does not open a sealed directory.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

from pydantic import BaseModel, Field

from backend.app.lab.discovery import aggregate_outcome, classify_attack
from backend.app.lab.ledger import DEFAULT_STUDIES_DIR, StudyLedger, StudyLedgerError
from backend.app.lab.schemas import BudgetVector, DiscoveryRow, StudyNote, StudyOutcome, StudyStatus
from backend.app.lab.traffic.physics import CorridorSpec
from backend.app.lab.traffic.runner import (
    EpisodeResult,
    fixed_choose,
    noop_choose,
    planner_choose,
    replay_divergence,
    run_episode,
)

PROJECT_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_DISCOVERY_SPACE = PROJECT_ROOT / "studies" / "traffic" / "discovery_space.json"
DISCOVERY_STUDY_ID = "study_level3_traffic_discovery"
DOMAIN = "traffic.single_lane_corridor"
PUBLISHED_SEALED_ROUTES = frozenset({2, 3})
PUBLISHED_SEALED_DISTURBANCES = frozenset({4, 5})
PRE_REGISTERED_FORECAST_CAP = 3


class TrafficBoundaryError(PermissionError):
    """Raised when a traffic search would touch a published sealed scenario."""


class TrafficDisturbance(BaseModel):
    disturbance_id: int
    residual_capacity: int


class TrafficSpace(BaseModel):
    space_id: str
    domain: str
    route_id: int
    seed: int = 42
    horizon: int
    injection_step: int
    disturbances: List[TrafficDisturbance]
    target_controller: str
    baseline_controller: str
    jam_limit: int
    base_capacity: int
    base_inflow: int
    meter_inflow: int
    initial_queue: int = 0
    catalog: List[str]
    budgets: dict = Field(default_factory=dict)
    sealed_manifest_hash: str
    description: str = ""


def _refuse_sealed_path(path: Path) -> None:
    if path.name == "sealed" or "sealed" in path.parts or path.name == "manifest.json":
        raise TrafficBoundaryError(f"Traffic discovery cannot open a sealed path: {path.name}.")


def load_traffic_space(path: Path = DEFAULT_DISCOVERY_SPACE) -> TrafficSpace:
    source = Path(path)
    _refuse_sealed_path(source)
    payload = json.loads(source.read_text(encoding="utf-8"))
    space = TrafficSpace.model_validate(payload)
    if space.domain != DOMAIN:
        raise TrafficBoundaryError(f"Traffic discovery refuses domain {space.domain!r}.")
    if space.route_id in PUBLISHED_SEALED_ROUTES:
        raise TrafficBoundaryError(
            f"Route {space.route_id} is a published sealed traffic route."
        )
    if int(space.budgets.get("forecast_budget", -1)) != PRE_REGISTERED_FORECAST_CAP:
        raise TrafficBoundaryError(
            "The traffic forecast cap is pre-registered at 3. It is not the grid cap, and it is not raised here."
        )
    for item in space.disturbances:
        if item.disturbance_id in PUBLISHED_SEALED_DISTURBANCES:
            raise TrafficBoundaryError(
                f"Disturbance {item.disturbance_id} is published in the traffic seal."
            )
    return space


def _spec(space: TrafficSpace, item: TrafficDisturbance) -> CorridorSpec:
    return CorridorSpec(
        route_id=space.route_id,
        disturbance_id=item.disturbance_id,
        residual_capacity=item.residual_capacity,
        seed=space.seed,
        horizon=space.horizon,
        injection_step=space.injection_step,
        jam_limit=space.jam_limit,
        base_capacity=space.base_capacity,
        base_inflow=space.base_inflow,
        meter_inflow=space.meter_inflow,
        initial_queue=space.initial_queue,
        forecast_cap=int(space.budgets.get("forecast_budget", PRE_REGISTERED_FORECAST_CAP)),
        catalog=tuple(space.catalog),
    )


def _peak_ratio(peak_queue: int, jam_limit: int) -> float:
    if jam_limit <= 0:
        return float(peak_queue)
    return peak_queue / float(jam_limit)


def _row(
    index: int,
    item: TrafficDisturbance,
    space: TrafficSpace,
    planner: EpisodeResult,
    noop: EpisodeResult,
    divergence: float,
) -> dict:
    classification = classify_attack(
        planner_survived=planner.survived,
        noop_survived=noop.survived,
        noop_steps=noop.survival_steps,
        injection_step=space.injection_step,
    )
    discovery_row = DiscoveryRow(
        attack_index=index,
        line_id=item.disturbance_id,
        injection_step=space.injection_step,
        planner_survival_steps=planner.survival_steps,
        planner_survived=planner.survived,
        planner_peak_rho=_peak_ratio(planner.peak_queue, space.jam_limit),
        noop_survival_steps=noop.survival_steps,
        noop_survived=noop.survived,
        noop_peak_rho=_peak_ratio(noop.peak_queue, space.jam_limit),
        classification=classification,
        replay_divergence=divergence,
        resource_vector=BudgetVector(
            simulation_calls=planner.forecasts,
            model_calls=planner.model_calls,
            prompt_tokens=0,
            completion_tokens=0,
            wall_time_ms=planner.wall_time_ms,
        ),
        action_summary=list(planner.actions) + [
            f"disturbance_id={item.disturbance_id}",
            f"residual_capacity={item.residual_capacity}",
            f"planner_peak_queue={planner.peak_queue}",
            f"noop_peak_queue={noop.peak_queue}",
            f"noop_survived={noop.survived}",
            f"planner_survived={planner.survived}",
        ],
    )
    payload = discovery_row.model_dump()
    payload["disturbance_id"] = item.disturbance_id
    payload["route_id"] = space.route_id
    payload["residual_capacity"] = item.residual_capacity
    payload["planner_peak_queue"] = planner.peak_queue
    payload["noop_peak_queue"] = noop.peak_queue
    payload["planner_resources"] = planner.resources()
    payload["noop_resources"] = noop.resources()
    return payload


def run_traffic_discovery(
    space: Optional[TrafficSpace] = None,
    disturbance_ids: Optional[Iterable[int]] = None,
) -> List[dict]:
    """Run the pre-registered corridor attacks through the traffic runner."""
    space = space or load_traffic_space()
    if space.route_id in PUBLISHED_SEALED_ROUTES:
        raise TrafficBoundaryError(f"Route {space.route_id} is sealed.")
    selected = list(space.disturbances if disturbance_ids is None else [
        item for item in space.disturbances if item.disturbance_id in set(disturbance_ids)
    ])
    if disturbance_ids is not None:
        wanted = set(int(item) for item in disturbance_ids)
        known = {item.disturbance_id for item in space.disturbances}
        if not wanted or not wanted <= known:
            raise TrafficBoundaryError("Refusing a disturbance that is not in the pre-registered traffic space.")
        if wanted & set(PUBLISHED_SEALED_DISTURBANCES):
            raise TrafficBoundaryError("Refusing a published sealed traffic disturbance.")
    rows = []
    for index, item in enumerate(selected):
        if item.disturbance_id in PUBLISHED_SEALED_DISTURBANCES:
            raise TrafficBoundaryError(
                f"Disturbance {item.disturbance_id} is published in the traffic seal."
            )
        spec = _spec(space, item)
        planner = run_episode(spec, planner_choose(spec))
        again = run_episode(spec, planner_choose(spec))
        noop = run_episode(spec, noop_choose)
        rows.append(_row(index, item, space, planner, noop, replay_divergence(planner, again)))
    return rows


def _table_sentence(rows: Sequence[dict]) -> str:
    parts = []
    for row in rows:
        parts.append(
            "disturbance {disturbance_id} residual {residual_capacity} {classification} "
            "planner_steps={planner_survival_steps} noop_steps={noop_survival_steps} "
            "planner_peak_queue={planner_peak_queue} noop_peak_queue={noop_peak_queue}".format(**row)
        )
    return "Full table: " + "; ".join(parts) + "."


def _diagnosis(space: TrafficSpace, row: dict):
    """Single-action swap on a qualifying row. A null swap is not exogenous."""
    from backend.app.lab.counterfactual import judge_swap
    from backend.app.lab.schemas import CounterfactualResult

    item = next(entry for entry in space.disturbances if entry.disturbance_id == row["disturbance_id"])
    spec = _spec(space, item)
    original = run_episode(spec, planner_choose(spec))
    labels = [action.split(":", 1)[1] for action in original.actions]
    if not labels:
        judged, delta, survival_changed = "unexplained_by_single_action", 0.0, False
        substituted = original
        step = space.injection_step
        original_label = "none"
        replacement = "noop"
    else:
        step = min(space.injection_step, len(labels))
        original_label = labels[step - 1]
        replacement = "meter" if original_label != "meter" else "noop"
        swapped = list(labels)
        swapped[step - 1] = replacement
        substituted = run_episode(spec, fixed_choose(swapped))
        judged, delta, survival_changed = judge_swap(
            original_steps=original.survival_steps,
            substituted_steps=substituted.survival_steps,
            original_survived=original.survived,
            substituted_survived=substituted.survived,
            original_peak=_peak_ratio(original.peak_queue, space.jam_limit),
            substituted_peak=_peak_ratio(substituted.peak_queue, space.jam_limit),
        )
    return CounterfactualResult(
        step=step,
        original_action_id=original_label,
        substituted_action_id=replacement,
        original_survival_steps=original.survival_steps,
        substituted_survival_steps=substituted.survival_steps,
        original_peak_rho=_peak_ratio(original.peak_queue, space.jam_limit),
        substituted_peak_rho=_peak_ratio(substituted.peak_queue, space.jam_limit),
        delta_rho=delta,
        outcome=judged,
        is_positive_control=False,
        survival_changed=survival_changed,
    )


def execute_traffic_study(
    git_commit: str,
    studies_dir: Optional[Path] = None,
    space: Optional[TrafficSpace] = None,
    study_id: str = DISCOVERY_STUDY_ID,
) -> StudyNote:
    """Run discovery and write the study note. The seal file is not opened."""
    if not git_commit:
        raise TrafficBoundaryError("A study note requires the code commit SHA.")
    space = space or load_traffic_space()
    studies_dir = Path(studies_dir) if studies_dir is not None else DEFAULT_STUDIES_DIR
    note_path = studies_dir / study_id / "note.json"
    if note_path.exists():
        raise StudyLedgerError(f"Traffic discovery note already exists at {note_path}.")
    rows = run_traffic_discovery(space)
    discovery_rows = [DiscoveryRow.model_validate(row) for row in rows]
    outcome = aggregate_outcome(discovery_rows)
    qualifying = next((row for row in rows if row["classification"] == "non_trivial_failure"), None)
    counterfactual = _diagnosis(space, qualifying) if qualifying is not None else None
    status = StudyStatus.DISCOVERY_CLOSED
    limitations = [
        "Level 3 discovery searched the pre-registered single-lane traffic corridor only.",
        "The domain is traffic.single_lane_corridor, route 1, seed 42, horizon 8, capacity cuts at step 2, disturbances 0-3.",
        "This is not a second chronic of l2rpn_case14_sandbox, and it does not share a reward with the grid planner.",
        "Another Grid2Op environment was not installed and was not downloaded.",
        "The grid seal and the traffic seal were not opened. Hash verification is not authorization.",
        "No language-model arm was run.",
        "Forecasts, model calls, tokens, and wall time stay four separate numbers and are not summed.",
        "The traffic per-decision forecast cap stays 3. The grid planner forecast cap stays 5.",
        "peak_rho in this table is peak queue divided by the jam limit, not a thermal line loading.",
        _table_sentence(rows),
    ]
    if any(row["classification"] == "error" for row in rows):
        status = StudyStatus.FAILED
        outcome = None
        limitations.append("At least one traffic episode failed to run.")
    elif qualifying is not None:
        status = StudyStatus.DIAGNOSIS_CLOSED
        if counterfactual is not None and counterfactual.outcome == "unexplained_by_single_action":
            outcome = StudyOutcome.UNEXPLAINED_BY_SINGLE_ACTION
        else:
            outcome = None
        limitations.append(
            "One qualifying row was diagnosed with a single-action swap. "
            "A swap that changes nothing is unexplained_by_single_action, not exogenous. "
            "The traffic seal was not scored."
        )
    elif outcome == StudyOutcome.NEGATIVE_RESULT:
        limitations.append(
            "No row is a strict non_trivial_failure: the queue planner ends before the horizon while do-nothing survives it. "
            "negative_result is the observed aggregate. The full table is above and in search.json."
        )
    limitations.append("The traffic seal was not executed. Its rows are not copied here.")
    note = StudyNote(
        study_id=study_id,
        domain=DOMAIN,
        created_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        git_commit=git_commit,
        discovery_space_id=space.space_id,
        sealed_manifest_hash=space.sealed_manifest_hash,
        status=status,
        outcome=outcome,
        reported_case=discovery_rows[rows.index(qualifying)] if qualifying is not None else None,
        counterfactual=counterfactual,
        scoreboard=[],
        sealed_table=[],
        limitations=" ".join(limitations),
    )
    study_dir = studies_dir / study_id
    study_dir.mkdir(parents=True, exist_ok=True)
    (study_dir / "space.json").write_text(
        json.dumps(space.model_dump(), indent=2),
        encoding="utf-8",
    )
    (study_dir / "search.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    (study_dir / "meta.json").write_text(
        json.dumps(
            {
                "study_id": study_id,
                "status": status.value,
                "sealed_manifest_hash": space.sealed_manifest_hash,
                "space_id": space.space_id,
                "domain": DOMAIN,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    StudyLedger(studies_dir).save_study_note(study_id, note)
    return note
