"""Sealed-evaluation gate.

The default path refuses to run sealed scenarios. Hash verification is not
authorization. An authorized run requires the recorded manifest hash and the
explicit token USER_AUTHORIZED_SEALED_EVAL, and then executes only through
ExperimentRunner.

Direct LLM remains an unmatched arm. Its model calls are not a forecast budget.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.app.evaluation.runner import ExperimentRunner
from backend.app.lab.discovery import CLASS_ERROR, classify_attack
from backend.app.lab.ledger import StudyLedger, StudyLedgerError
from backend.app.lab.schemas import (
    BudgetVector,
    ResourceFourVector,
    ScoreboardEntry,
    SealedComparisonRow,
    StudyNote,
    StudyOutcome,
    StudyStatus,
)
from backend.app.lab.seal import load_sealed_manifest
from backend.app.schemas import ControllerType, ExperimentRunRequest, ResourceUsage, ScenarioConfig, ScenarioDisturbance, ScenarioSplit

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
MANIFEST_PATH = PROJECT_ROOT / "studies" / "sealed" / "manifest.json"
HASH_PATH = PROJECT_ROOT / "studies" / "sealed" / "manifest.sha256"
SEALED_STUDY_ID = "study_sealed_chronics_10_11"
DISCOVERY_STUDY_ID = "study_001_chronic1_planner"
USER_AUTHORIZED_SEALED_EVAL = "user-authorized-sealed-eval"
FORECAST_CAP = 5
CATALOG_CAP = 8

# The caller's prior description of the sealed set. The manifest file is what
# gets executed. This list is used only to record a difference, never to add
# or drop rows.
STATED_SEALED_SET = [
    {"chronic_id": 10, "line_id": 0, "step": 4, "seed": 42, "horizon": 10},
    {"chronic_id": 10, "line_id": 5, "step": 4, "seed": 42, "horizon": 10},
    {"chronic_id": 10, "line_id": 9, "step": 4, "seed": 42, "horizon": 10},
    {"chronic_id": 11, "line_id": 0, "step": 4, "seed": 42, "horizon": 10},
    {"chronic_id": 11, "line_id": 5, "step": 4, "seed": 42, "horizon": 10},
    {"chronic_id": 11, "line_id": 9, "step": 4, "seed": 42, "horizon": 10},
]

DISCOVERY_POINTER = (
    " A separate sealed study is studies/study_sealed_chronics_10_11; its rows are not copied here."
)


class SealedEvaluationUnauthorized(PermissionError):
    """Raised when a caller tries to execute or tune on the sealed manifest."""


def matched_comparison_contract() -> Dict[str, Any]:
    return {
        "matched_controllers": ["simulation_planner", "patched_policy"],
        "unmatched_controllers": ["direct_llm"],
        "triviality_control": "noop",
        "shared_forecast_budget": FORECAST_CAP,
        "shared_catalog_cap": CATALOG_CAP,
        "resource_vector": ["forecasts", "model_calls", "tokens", "wall_time_ms"],
        "forecasts_are": "simulation_calls",
        "note": (
            "direct_llm may be displayed only as an unmatched arm. Its model-call "
            "cost is not a forecast budget and must not be described as equal compute. "
            "The four resource numbers are not summed into one budget."
        ),
    }


def registered_manifest_hash() -> str:
    """Return the registered digest. Refuse if the manifest bytes have drifted."""
    if not MANIFEST_PATH.exists() or not HASH_PATH.exists():
        raise SealedEvaluationUnauthorized("Sealed manifest or its registered hash file is missing.")
    digest = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
    recorded = HASH_PATH.read_text(encoding="utf-8").strip()
    if digest != recorded:
        raise SealedEvaluationUnauthorized(
            "Sealed manifest bytes do not match the registered SHA-256. Refusing to run or rewrite it."
        )
    return recorded


def _credentials_allow_execution(authorization: str, manifest_hash: str, discovery_closed: bool) -> bool:
    if authorization != USER_AUTHORIZED_SEALED_EVAL or not manifest_hash or not discovery_closed:
        return False
    return manifest_hash == registered_manifest_hash()


def evaluate_sealed(
    *args: Any,
    authorization: str = "",
    discovery_closed: bool = False,
    manifest_hash: str = "",
    runner: Optional[ExperimentRunner] = None,
    include_direct_llm: bool = False,
    **kwargs: Any,
) -> Optional[Dict[str, Any]]:
    """Refuse sealed execution unless the caller presents the recorded hash and token.

    Default calls, including a non-empty builder token, still raise
    SealedEvaluationUnauthorized and do not parse the manifest scenarios.
    """
    del args, kwargs
    if _credentials_allow_execution(authorization, manifest_hash, discovery_closed):
        return _execute_authorized(
            manifest_hash=manifest_hash,
            runner=runner,
            include_direct_llm=include_direct_llm,
        )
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


def _four(usage: ResourceUsage, wall_time_ms: float) -> ResourceFourVector:
    tokens = int(usage.total_tokens or 0)
    if tokens == 0:
        tokens = int(usage.prompt_tokens or 0) + int(usage.completion_tokens or 0)
    return ResourceFourVector(
        forecasts=int(usage.simulation_calls or 0),
        model_calls=int(usage.model_calls or 0),
        tokens=tokens,
        wall_time_ms=float(wall_time_ms or 0.0),
    )


def _budget(usage: ResourceUsage, wall_time_ms: float) -> BudgetVector:
    return BudgetVector(
        simulation_calls=int(usage.simulation_calls or 0),
        model_calls=int(usage.model_calls or 0),
        prompt_tokens=int(usage.prompt_tokens or 0),
        completion_tokens=int(usage.completion_tokens or 0),
        wall_time_ms=float(wall_time_ms or 0.0),
    )


def _scenario_from_row(env_name: str, row: Dict[str, Any]) -> ScenarioConfig:
    disturbances = [
        ScenarioDisturbance(
            step=int(item["step"]),
            line_id=int(item["line_id"]),
            action=str(item.get("action", "disconnect")),
        )
        for item in row.get("disturbances", [])
    ]
    return ScenarioConfig(
        id=str(row["scenario_id"]),
        name=str(row["scenario_id"]),
        description="Sealed evaluation scenario loaded from the manifest after authorization.",
        split=ScenarioSplit.HELD_OUT,
        env_name=env_name,
        chronic_id=int(row["chronic_id"]),
        seed=int(row["seed"]),
        max_steps=int(row["horizon"]),
        disturbances=disturbances,
    )


def _manifest_rows(manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    actual = []
    for row in manifest.get("sealed_scenarios", []):
        disturbance = (row.get("disturbances") or [{}])[0]
        actual.append({
            "chronic_id": int(row.get("chronic_id", -1)),
            "line_id": int(disturbance.get("line_id", -1)),
            "step": int(disturbance.get("step", -1)),
            "seed": int(row.get("seed", -1)),
            "horizon": int(row.get("horizon", -1)),
        })
    return actual


def _manifest_difference(actual: List[Dict[str, Any]]) -> Optional[str]:
    if actual == STATED_SEALED_SET:
        return None
    return (
        "Manifest rows differ from the previously stated sealed set. "
        f"The file was executed as written. Stated={STATED_SEALED_SET}. Manifest={actual}."
    )


def _run_one(runner: ExperimentRunner, request: ExperimentRunRequest) -> Tuple[Optional[Any], Optional[str]]:
    try:
        record, _replay = runner.run_experiment(request)
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"
    return record, None


def _entry(controller_name: str, matched: bool, scenario: ScenarioConfig, record: Any) -> ScoreboardEntry:
    metrics = record.metrics
    return ScoreboardEntry(
        controller_name=controller_name,
        matched=matched,
        scenario_id=scenario.id,
        chronic_id=scenario.chronic_id,
        survived=bool(metrics.survived),
        survival_steps=int(metrics.survival_steps),
        max_steps=int(metrics.max_steps),
        peak_rho=float(metrics.peak_line_utilization),
        resource_vector=_budget(metrics.resource_usage, metrics.execution_time_ms),
    )


def _execute_authorized(
    manifest_hash: str,
    runner: Optional[ExperimentRunner],
    include_direct_llm: bool,
) -> Dict[str, Any]:
    before = registered_manifest_hash()
    if before != manifest_hash:
        raise SealedEvaluationUnauthorized("Caller hash does not match the registered manifest digest.")
    manifest = load_sealed_manifest(MANIFEST_PATH, HASH_PATH)
    runner = runner or ExperimentRunner()
    env_name = str(manifest.get("env_name", "l2rpn_case14_sandbox"))
    actual = _manifest_rows(manifest)
    scoreboard: List[ScoreboardEntry] = []
    prepared = []
    for raw in manifest.get("sealed_scenarios", []):
        scenario = _scenario_from_row(env_name, raw)
        disturbance = (raw.get("disturbances") or [{}])[0]
        prepared.append({
            "scenario": scenario,
            "line_id": int(disturbance.get("line_id", -1)),
            "injection_step": int(disturbance.get("step", -1)),
        })

    numerical: List[Dict[str, Any]] = []
    for item in prepared:
        scenario = item["scenario"]
        planner_request = ExperimentRunRequest(
            scenario_id=scenario.id,
            scenario_config=scenario,
            controller_type=ControllerType.SIMULATION_PLANNER,
            seed=scenario.seed,
            max_steps=scenario.max_steps,
            forecast_budget=FORECAST_CAP,
            catalog_cap=CATALOG_CAP,
        )
        noop_request = planner_request.model_copy(update={"controller_type": ControllerType.NOOP})
        planner_record, planner_error = _run_one(runner, planner_request)
        noop_record, noop_error = _run_one(runner, noop_request)
        if planner_record is not None:
            scoreboard.append(_entry("simulation_planner", True, scenario, planner_record))
        if noop_record is not None:
            scoreboard.append(_entry("noop", False, scenario, noop_record))
        numerical.append({
            **item,
            "planner_record": planner_record,
            "planner_error": planner_error,
            "noop_record": noop_record,
            "noop_error": noop_error,
        })

    llm_by_scenario: Dict[str, Dict[str, Any]] = {}
    llm_notes: List[str] = []
    if include_direct_llm:
        for item in numerical:
            scenario = item["scenario"]
            llm_request = ExperimentRunRequest(
                scenario_id=scenario.id,
                scenario_config=scenario,
                controller_type=ControllerType.DIRECT_LLM,
                seed=scenario.seed,
                max_steps=scenario.max_steps,
                forecast_budget=0,
                catalog_cap=CATALOG_CAP,
            )
            llm_record, llm_error = _run_one(runner, llm_request)
            if llm_error:
                llm_notes.append(f"{scenario.id}: {llm_error}")
            elif llm_record is not None and (
                bool(llm_record.metrics.fallback_used) or int(llm_record.metrics.resource_usage.model_calls) == 0
            ):
                llm_error = (
                    f"{scenario.id}: direct LLM did not return a model decision "
                    "(fallback or zero model calls). It is not scored as a controller result."
                )
                llm_notes.append(llm_error)
                llm_record = None
            elif llm_record is not None and int(llm_record.metrics.resource_usage.simulation_calls) != 0:
                llm_error = f"{scenario.id}: direct LLM spent forecasts; arm rejected as an unmatched-contract violation."
                llm_notes.append(llm_error)
                llm_record = None
            elif llm_record is not None:
                scoreboard.append(_entry("direct_llm", False, scenario, llm_record))
            llm_by_scenario[scenario.id] = {"record": llm_record, "error": llm_error}

    rows: List[SealedComparisonRow] = []
    for item in numerical:
        scenario = item["scenario"]
        planner_record = item["planner_record"]
        noop_record = item["noop_record"]
        planner_error = item["planner_error"]
        noop_error = item["noop_error"]
        llm = llm_by_scenario.get(scenario.id, {"record": None, "error": None})
        llm_record = llm["record"]
        llm_error = llm["error"]
        if planner_error or noop_error:
            classification = CLASS_ERROR
        else:
            classification = classify_attack(
                planner_survived=bool(planner_record.metrics.survived),
                noop_survived=bool(noop_record.metrics.survived),
                noop_steps=int(noop_record.metrics.survival_steps),
                injection_step=item["injection_step"],
            )
        rows.append(SealedComparisonRow(
            scenario_id=scenario.id,
            chronic_id=scenario.chronic_id,
            line_id=item["line_id"],
            injection_step=item["injection_step"],
            seed=scenario.seed,
            horizon=scenario.max_steps,
            planner_survived=bool(planner_record.metrics.survived) if planner_record is not None else False,
            planner_survival_steps=int(planner_record.metrics.survival_steps) if planner_record is not None else 0,
            planner_peak_rho=float(planner_record.metrics.peak_line_utilization) if planner_record is not None else 0.0,
            noop_survived=bool(noop_record.metrics.survived) if noop_record is not None else False,
            noop_survival_steps=int(noop_record.metrics.survival_steps) if noop_record is not None else 0,
            noop_peak_rho=float(noop_record.metrics.peak_line_utilization) if noop_record is not None else 0.0,
            classification=classification,
            planner_resources=_four(planner_record.metrics.resource_usage, planner_record.metrics.execution_time_ms) if planner_record is not None else ResourceFourVector(),
            noop_resources=_four(noop_record.metrics.resource_usage, noop_record.metrics.execution_time_ms) if noop_record is not None else ResourceFourVector(),
            planner_error=planner_error,
            noop_error=noop_error,
            direct_llm_included=bool(include_direct_llm and llm_record is not None and not llm_error),
            direct_llm_survived=bool(llm_record.metrics.survived) if llm_record is not None and not llm_error else None,
            direct_llm_survival_steps=int(llm_record.metrics.survival_steps) if llm_record is not None and not llm_error else None,
            direct_llm_peak_rho=float(llm_record.metrics.peak_line_utilization) if llm_record is not None and not llm_error else None,
            direct_llm_resources=_four(llm_record.metrics.resource_usage, llm_record.metrics.execution_time_ms) if llm_record is not None and not llm_error else None,
            direct_llm_fallback_used=bool(llm_record.metrics.fallback_used) if llm_record is not None and not llm_error else None,
            direct_llm_note=llm_error,
        ))

    after = registered_manifest_hash()
    if after != before:
        raise SealedEvaluationUnauthorized("The sealed manifest changed during evaluation. The result is discarded.")

    if not include_direct_llm:
        direct_llm_status = "omitted: not requested"
    elif any(row.direct_llm_included for row in rows):
        direct_llm_status = "ran as unmatched arm"
        if llm_notes:
            direct_llm_status += ". Partial omissions: " + " | ".join(llm_notes)
    else:
        direct_llm_status = "omitted: Ollama or the model call did not produce a usable decision. " + " | ".join(llm_notes)

    return {
        "manifest_id": str(manifest.get("manifest_id", "")),
        "manifest_hash": before,
        "manifest_difference": _manifest_difference(actual),
        "forecast_cap": FORECAST_CAP,
        "catalog_cap": CATALOG_CAP,
        "rows": rows,
        "scoreboard": scoreboard,
        "direct_llm_status": direct_llm_status,
    }


def _outcome(rows: List[SealedComparisonRow]) -> Tuple[StudyStatus, Optional[StudyOutcome]]:
    if any(row.classification == CLASS_ERROR for row in rows):
        return StudyStatus.FAILED, None
    if any(row.classification == "non_trivial_failure" for row in rows):
        return StudyStatus.VALIDATION_CLOSED, None
    return StudyStatus.VALIDATION_CLOSED, StudyOutcome.NEGATIVE_RESULT


def _limitations(result: Dict[str, Any], status: StudyStatus, outcome: Optional[StudyOutcome]) -> str:
    difference = result["manifest_difference"] or (
        "Manifest rows match the previously stated sealed set: chronics 10 and 11, step 4, "
        "lines 0, 5, and 9, seed 42, horizon 10."
    )
    parts = [
        "Authorized sealed evaluation ran through ExperimentRunner after the caller passed the recorded manifest hash and the user-authorized token.",
        "The default evaluate_sealed path still refuses.",
        f"Manifest hash {result['manifest_hash']}. {difference}",
        "Matched arm is the unpatched simulation planner. study_001 recorded no sandbox patch, so there is no patched-policy arm.",
        f"Planner forecast cap is {result['forecast_cap']} per decision and catalog cap is {result['catalog_cap']}. Do-nothing is the triviality control, not a matched patch.",
        f"Direct LLM: {result['direct_llm_status']}. When present it is an unmatched arm (one model call per decision, zero forecasts).",
        "Resource vector is four separate numbers: forecasts, model calls, tokens, and wall time. They are not summed into one budget.",
        "Planner survival, an outage-sufficient collapse, and a real controller failure are all recorded as observed. Nothing was retuned from these rows.",
        "Discovery study study_001_chronic1_planner stays a negative result. This note does not copy its rows, and that note does not receive these rows except a pointer.",
    ]
    if status == StudyStatus.FAILED:
        parts.append("At least one episode raised an exception. Those rows are classified as error and are not treated as controller failures.")
    elif outcome is None:
        parts.append(
            "At least one row is a non_trivial_failure under the published rule (planner fails before the horizon while do-nothing survives it). "
            "No prompt, forecast cap, or next attack was changed because of that row."
        )
    else:
        parts.append(
            "No sealed row met the strict non_trivial_failure rule. negative_result describes that aggregate only. The table still lists every row."
        )
    return " ".join(parts)


def point_discovery_note_at_sealed_study(studies_dir: Path) -> None:
    """Append a pointer to the discovery note. Do not copy sealed rows into it."""
    path = studies_dir / DISCOVERY_STUDY_ID / "note.json"
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    if SEALED_STUDY_ID in text:
        return
    needle = "negative_result is the study outcome."
    if needle not in text:
        raise StudyLedgerError("Discovery note no longer has the expected outcome sentence. Refusing to rewrite it.")
    payload = json.loads(text)
    if payload.get("scoreboard"):
        raise StudyLedgerError("Discovery note already has scoreboard rows. Refusing to attach sealed results.")
    if payload.get("outcome") != "negative_result" or payload.get("status") != "discovery_closed":
        raise StudyLedgerError("Discovery note is not the closed negative result. Refusing to rewrite it.")
    path.write_text(text.replace(needle, needle + DISCOVERY_POINTER, 1), encoding="utf-8")


def write_sealed_study(
    result: Dict[str, Any],
    git_commit: str,
    studies_dir: Optional[Path] = None,
) -> StudyNote:
    """Persist the sealed study. Leaves the manifest bytes untouched."""
    if registered_manifest_hash() != result["manifest_hash"]:
        raise SealedEvaluationUnauthorized("Refusing to record a sealed study after the manifest hash changed.")
    studies_dir = studies_dir or (PROJECT_ROOT / "studies")
    study_dir = studies_dir / SEALED_STUDY_ID
    note_path = study_dir / "note.json"
    if note_path.exists():
        raise StudyLedgerError(f"Sealed study note already exists at {note_path}.")
    study_dir.mkdir(parents=True, exist_ok=True)
    rows: List[SealedComparisonRow] = result["rows"]
    status, outcome = _outcome(rows)
    note = StudyNote(
        study_id=SEALED_STUDY_ID,
        domain="grid2op.l2rpn_case14_sandbox",
        created_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        git_commit=git_commit,
        discovery_space_id=str(result["manifest_id"]),
        sealed_manifest_hash=str(result["manifest_hash"]),
        status=status,
        outcome=outcome,
        reported_case=None,
        counterfactual=None,
        sandbox_patch=None,
        scoreboard=list(result["scoreboard"]),
        sealed_table=rows,
        limitations=_limitations(result, status, outcome),
    )
    ledger = StudyLedger(studies_dir)
    ledger.save_scoreboard(SEALED_STUDY_ID, note.scoreboard)
    ledger.save_study_note(SEALED_STUDY_ID, note)
    meta = {
        "study_id": SEALED_STUDY_ID,
        "status": status.value,
        "split": "sealed",
        "sealed_manifest_hash": note.sealed_manifest_hash,
        "manifest_id": result["manifest_id"],
        "direct_llm_status": result["direct_llm_status"],
        "git_commit": git_commit,
    }
    (study_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    if studies_dir.resolve() == (PROJECT_ROOT / "studies").resolve():
        point_discovery_note_at_sealed_study(studies_dir)
    return note
