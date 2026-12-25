"""Post-hoc comparison of the recorded chronic-4 trace.

Uses select_by_uncertainty, rank_attacks, and next_discovery_trial. It does not
run a Grid2Op episode, draw a random line, or change episode resource totals.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from backend.app.lab.acquisition import (
    AcquisitionBoundaryError,
    _forbidden_pool_path,
    load_acquisition_pool,
    next_discovery_trial,
    rank_attacks,
    select_by_uncertainty,
)
from backend.app.lab.memory import PROJECT_ROOT, DiscoveryArchive, DiscoveryMemoryRow

DEFAULT_SEARCH = PROJECT_ROOT / "studies" / "study_level2_chronic4" / "search.json"
DEFAULT_SPACE = PROJECT_ROOT / "studies" / "development" / "discovery_space.json"
DEFAULT_NOTE = PROJECT_ROOT / "studies" / "study_level2_chronic4" / "note.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "studies" / "study_level2_chronic4" / "acquisition_comparison.json"

AGREEMENT = (
    "with uniform planner_survived updates, uncertainty sampling plus lowest-id "
    "tie-break selects the same next line as deterministic enumeration of untested lines."
)
SAMPLE_EFFICIENCY = (
    "Sample efficiency is not established. Two episodes, zero non_trivial_failure, lines 2-19 untested."
)
STUDY_ID = "study_level2_chronic4"
SPACE_ID = "case14_chronic4_step2_lines0_19_development"


def _rel(path: Path) -> str:
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def _read_json(path: Path):
    path = Path(path)
    if _forbidden_pool_path(path):
        raise AcquisitionBoundaryError(f"Refusing to rank from {path}.")
    return json.loads(path.read_text(encoding="utf-8"))


def archive_from_recorded_search(space, search_rows, study_id: str = STUDY_ID) -> DiscoveryArchive:
    """Map recorded search rows into the archive shape the acquisition functions already accept."""
    rows = []
    for raw in search_rows:
        if not isinstance(raw, dict):
            continue
        rows.append(DiscoveryMemoryRow(
            study_id=study_id,
            chronic_id=int(space.chronic_id),
            seed=int(space.seed),
            line_id=int(raw["line_id"]),
            injection_step=int(raw.get("injection_step", space.injection_step)),
            classification=str(raw.get("classification", "")),
            planner_survived=bool(raw.get("planner_survived", False)),
            noop_survived=bool(raw.get("noop_survived", False)),
        ))
    return DiscoveryArchive(rows=rows)


def build_acquisition_comparison(
    search_path: Path = DEFAULT_SEARCH,
    space_path: Path = DEFAULT_SPACE,
    note_path: Path = DEFAULT_NOTE,
) -> dict:
    """Compare adaptive, deterministic, and analytic-random policies on the recorded rows."""
    search_rows = _read_json(search_path)
    note = _read_json(note_path)
    if not isinstance(search_rows, list):
        raise AcquisitionBoundaryError("The recorded search table is not a list of episodes.")
    space = load_acquisition_pool(Path(space_path))
    if space.space_id != SPACE_ID or int(space.chronic_id) != 4:
        raise AcquisitionBoundaryError(
            "This comparison reads the registered chronic-4 development space only."
        )
    archive = archive_from_recorded_search(space, search_rows)
    started = time.perf_counter()
    adaptive = select_by_uncertainty(space, archive)
    ranking_wall_time_ms = (time.perf_counter() - started) * 1000.0
    deterministic = next_discovery_trial(space, archive)
    beliefs = rank_attacks(space, archive)
    if adaptive.experiment_ran or deterministic.experiment_ran:
        raise AcquisitionBoundaryError("The post-hoc comparison does not run an episode.")

    untested = [item for item in beliefs if item.observations == 0]
    untested_ids = [item.line_id for item in untested]
    untested_variances = {item.variance for item in untested}
    if len(untested_variances) != 1 or adaptive.epistemic_uncertainty not in untested_variances:
        raise AcquisitionBoundaryError(
            "Recorded untested lines do not share the selected posterior variance. "
            "The comparison will not invent a tie-break explanation."
        )
    classifications = [str(row.get("classification", "")) for row in search_rows if isinstance(row, dict)]
    uniform_planner_survived = bool(classifications) and all(
        item == "planner_survived" for item in classifications
    )
    same_line = adaptive.line_id is not None and adaptive.line_id == deterministic.line_id
    if uniform_planner_survived and same_line:
        relation = "agree"
        agreement = AGREEMENT
    else:
        relation = "diverge"
        agreement = (
            f"uncertainty sampling selects line {adaptive.line_id}; "
            f"deterministic enumeration selects line {deterministic.line_id}."
        )
    non_trivial = sum(item == "non_trivial_failure" for item in classifications)
    if len(classifications) == 2 and non_trivial == 0 and untested_ids == list(range(2, 20)):
        sample_statement = SAMPLE_EFFICIENCY
    else:
        sample_statement = (
            "Sample efficiency is not established. "
            f"{len(classifications)} episodes, {non_trivial} non_trivial_failure, "
            f"untested lines {untested_ids}."
        )
    denominator = len(untested_ids)
    probability = f"1/{denominator}" if denominator else None
    variance_text = f"{adaptive.epistemic_uncertainty:.12f}"
    why = (
        f"After the recorded episodes, select_by_uncertainty selects line {adaptive.line_id}. "
        f"The posterior variance is {variance_text}. "
        "Untested lines share that posterior variance, and the lowest-line tie-break applies. "
        f"{adaptive.reason}"
    )
    return {
        "study_id": STUDY_ID,
        "kind": "post_hoc_acquisition_comparison",
        "episodes_executed": False,
        "scope": (
            "Post-hoc comparison of the two recorded chronic-4 episodes. "
            "chronic-1 live_adaptive_discovery remains not_demonstrated. "
            "This record is not live adaptive discovery over the whole space."
        ),
        "sources": {
            "search": _rel(search_path),
            "space": _rel(space_path),
            "note": _rel(note_path),
        },
        "space_id": space.space_id,
        "chronic_id": int(space.chronic_id),
        "recorded_observations": {
            "episodes": len(classifications),
            "lines": [
                {"line_id": int(row["line_id"]), "classification": str(row.get("classification", ""))}
                for row in search_rows
                if isinstance(row, dict)
            ],
            "non_trivial_failure": non_trivial,
        },
        "adaptive": {
            "policy": "uncertainty sampling",
            "next_line": adaptive.line_id,
            "posterior_variance": adaptive.epistemic_uncertainty,
            "posterior_variance_12dp": variance_text,
            "tie_break": "lowest line id",
            "why": why,
            "status": adaptive.status,
            "experiment_ran": adaptive.experiment_ran,
            "uncertainty_name": adaptive.uncertainty_name,
            "reason": adaptive.reason,
        },
        "deterministic": {
            "policy": "deterministic enumeration of untested lines",
            "space": "studies/development/discovery_space.json",
            "order": "candidate_lines file order",
            "skips": "lines already tested",
            "next_line": deterministic.line_id,
            "status": deterministic.status,
            "experiment_ran": deterministic.experiment_ran,
            "reason": deterministic.reason,
        },
        "random": {
            "policy": "analytic uniform distribution over remaining untested lines",
            "policy_executed": False,
            "sampled_line": None,
            "support": untested_ids,
            "probability_each": probability,
            "distribution": [
                {"line_id": line_id, "probability": probability}
                for line_id in untested_ids
            ],
        },
        "relation": relation,
        "agreement": agreement,
        "untested_lines": untested_ids,
        "posterior": [
            {
                "line_id": item.line_id,
                "alpha": item.alpha,
                "beta": item.beta,
                "variance": item.variance,
                "observations": item.observations,
                "successes": item.successes,
                "failures": item.failures,
            }
            for item in beliefs
        ],
        "acquisition_overhead": {
            "label": "post-hoc analysis cost",
            "ranking_wall_time_ms": ranking_wall_time_ms,
            "timed_call": "select_by_uncertainty",
            "added_to_episode_resource_vector": False,
        },
        "recorded_episode_resources": {
            "unchanged": True,
            "separate_from_acquisition_overhead": True,
            "search_rows": [
                {"line_id": int(row["line_id"]), "resource_vector": row["resource_vector"]}
                for row in search_rows
                if isinstance(row, dict)
            ],
            "note_level2_resources": note["level2"]["resources"],
        },
        "sample_efficiency": {
            "established": False,
            "episodes": len(classifications),
            "non_trivial_failure": non_trivial,
            "untested_lines": untested_ids,
            "statement": sample_statement,
        },
    }


def write_chronic4_comparison(path: Path = DEFAULT_OUTPUT) -> dict:
    report = build_acquisition_comparison()
    Path(path).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    written = write_chronic4_comparison()
    overhead = written["acquisition_overhead"]["ranking_wall_time_ms"]
    print(
        f"adaptive={written['adaptive']['next_line']} "
        f"deterministic={written['deterministic']['next_line']} "
        f"random_support={written['random']['support'][0]}-{written['random']['support'][-1]} "
        f"relation={written['relation']} "
        f"overhead_ms={overhead}"
    )
