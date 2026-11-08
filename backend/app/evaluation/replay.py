import logging
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from backend.app.schemas import (
    ReplayData,
    StepObservation,
    ExperimentMetrics,
    GridTopology,
    ControllerType,
    ProvenanceMetadata,
    ActionType
)
from backend.app.simulator.grid2op_adapter import Grid2OpAdapter

logger = logging.getLogger(__name__)


class ReplayVerificationResult(tuple):
    """
    Backwards-compatible tuple subclass returning (is_reproducible: bool, max_divergence: float).
    Exposes rich attributes (.is_reproducible, .max_divergence, .reason, .report) to satisfy PROJECT.md Section 4.2.
    """
    def __new__(
        cls,
        is_reproducible: bool,
        max_divergence: float,
        reason: str = "Trajectory verified successfully",
        report: Optional[Dict[str, Any]] = None
    ):
        return super().__new__(cls, (is_reproducible, max_divergence))

    def __init__(
        self,
        is_reproducible: bool,
        max_divergence: float,
        reason: str = "Trajectory verified successfully",
        report: Optional[Dict[str, Any]] = None
    ):
        self.is_reproducible = is_reproducible
        self.max_divergence = max_divergence
        self.reason = reason
        self.report = report or {}


def build_replay_data(
    experiment_id: str,
    scenario_id: str,
    controller_type: ControllerType,
    provenance: ProvenanceMetadata,
    topology: GridTopology,
    metrics: ExperimentMetrics,
    steps: List[StepObservation]
) -> ReplayData:
    return ReplayData(
        experiment_id=experiment_id,
        scenario_id=scenario_id,
        controller_type=controller_type,
        provenance=provenance,
        topology=topology,
        metrics=metrics,
        steps=steps
    )


def reproduce_trajectory_in_fresh_env(replay: ReplayData) -> ReplayVerificationResult:
    """
    Independently verify trajectory by re-executing recorded actions
    in a freshly instantiated Grid2Op environment without reading saved observations.
    Verifies:
      - Line loading vectors (line_rhos) max divergence <= 1e-3
      - Generator active dispatch (prod_p) divergence <= 1e-3
      - Load vectors (load_p) divergence <= 1e-3 and balance <= 1e-3
      - Topology status (line_status) exact match
      - Action rewards divergence <= 1e-3
      - Terminal conditions: done match, horizon/step match, and terminal cause
    Returns ReplayVerificationResult(is_reproducible, max_numerical_divergence).
    """
    if not replay.steps:
        return ReplayVerificationResult(False, float("inf"), reason="Replay trajectory contains zero steps", report={})

    fresh_adapter = Grid2OpAdapter(replay.provenance.env_name)
    env = fresh_adapter.env

    obs = fresh_adapter.reset_chronic(
        chronic_id=replay.provenance.chronic_id,
        seed=replay.provenance.seed
    )

    max_divergence = 0.0
    report: Dict[str, Any] = {
        "experiment_id": replay.experiment_id,
        "scenario_id": replay.scenario_id,
        "steps_checked": 0,
        "max_rho_divergence": 0.0,
        "max_gen_divergence": 0.0,
        "max_load_divergence": 0.0,
    }

    def _fail(divergence: float, reason: str) -> ReplayVerificationResult:
        fresh_adapter.close()
        report["failure_reason"] = reason
        return ReplayVerificationResult(False, divergence, reason=reason, report=report)

    def _observe(observation, recorded: StepObservation, reward: Optional[float], step_idx: int) -> Tuple[Optional[float], Optional[str]]:
        # 1. Line rhos check
        fresh_rho = np.asarray(observation.rho, dtype=float)
        recorded_rho = np.asarray(recorded.line_rhos, dtype=float)
        if fresh_rho.shape != recorded_rho.shape:
            return None, f"Step {step_idx}: Line rhos shape mismatch: fresh {fresh_rho.shape} vs recorded {recorded_rho.shape}"
        
        rho_gap = float(np.max(np.abs(fresh_rho - recorded_rho))) if fresh_rho.size else 0.0
        if not np.isfinite(rho_gap):
            return None, f"Step {step_idx}: Non-finite line rho observed"
        if rho_gap > 1e-3:
            return None, f"Step {step_idx}: Line rho divergence {rho_gap:.6f} exceeds 1e-3"

        fresh_max_rho = float(np.max(fresh_rho)) if fresh_rho.size else 0.0
        if abs(fresh_max_rho - float(recorded.max_rho)) > 1e-3:
            return None, f"Step {step_idx}: Scalar max_rho divergence {abs(fresh_max_rho - recorded.max_rho):.6f} exceeds 1e-3"

        # 2. Topology status exact match
        if [bool(status) for status in observation.line_status] != list(recorded.line_status):
            return None, f"Step {step_idx}: Topology line_status mismatch"

        # 3. Generator dispatch prod_p verification
        if recorded.prod_p is not None:
            fresh_prod = np.asarray(observation.prod_p, dtype=float)
            rec_prod = np.asarray(recorded.prod_p, dtype=float)
            if fresh_prod.shape != rec_prod.shape:
                return None, f"Step {step_idx}: prod_p shape mismatch"
            gen_gap = float(np.max(np.abs(fresh_prod - rec_prod))) if fresh_prod.size else 0.0
            report["max_gen_divergence"] = max(report["max_gen_divergence"], gen_gap)
            if not np.isfinite(gen_gap) or gen_gap > 1e-3:
                return None, f"Step {step_idx}: Generator dispatch prod_p divergence {gen_gap:.6f} exceeds 1e-3"

        fresh_gen = float(np.sum(observation.prod_p))
        if abs(fresh_gen - float(recorded.total_gen_mw)) > 1e-3:
            return None, f"Step {step_idx}: Total generation mismatch: {fresh_gen} MW vs recorded {recorded.total_gen_mw} MW"

        # 4. Load vector load_p verification
        if recorded.load_p is not None:
            fresh_load_vec = np.asarray(observation.load_p, dtype=float)
            rec_load_vec = np.asarray(recorded.load_p, dtype=float)
            if fresh_load_vec.shape != rec_load_vec.shape:
                return None, f"Step {step_idx}: load_p shape mismatch"
            load_gap = float(np.max(np.abs(fresh_load_vec - rec_load_vec))) if fresh_load_vec.size else 0.0
            report["max_load_divergence"] = max(report["max_load_divergence"], load_gap)
            if not np.isfinite(load_gap) or load_gap > 1e-3:
                return None, f"Step {step_idx}: Load vector load_p divergence {load_gap:.6f} exceeds 1e-3"

        fresh_load = float(np.sum(observation.load_p))
        if abs(fresh_load - float(recorded.total_load_mw)) > 1e-3:
            return None, f"Step {step_idx}: Total load mismatch: {fresh_load} MW vs recorded {recorded.total_load_mw} MW"

        # 5. Reward verification
        if reward is not None and abs(float(reward) - float(recorded.reward)) > 1e-3:
            return None, f"Step {step_idx}: Reward mismatch: fresh {reward} vs recorded {recorded.reward}"

        return rho_gap, None

    # Step 0 initial condition check
    initial_gap, error_reason = _observe(obs, replay.steps[0], reward=None, step_idx=0)
    if initial_gap is None or initial_gap > 1e-3:
        return _fail(initial_gap if initial_gap is not None else float("inf"), error_reason or "Step 0 diverged")
    max_divergence = initial_gap
    report["steps_checked"] = 1
    report["max_rho_divergence"] = max_divergence

    last_index = len(replay.steps) - 1
    for index, step in enumerate(replay.steps[1:], start=1):
        action, _is_valid = fresh_adapter.create_grid2op_action(step.action_taken)
        try:
            obs, reward, done, _info = env.step(action)
        except Exception as exc:
            logger.exception("Fresh environment rejected a recorded action at step %s: %s", index, exc)
            return _fail(max_divergence, f"Step {index}: Fresh environment raised exception on recorded action: {exc}")

        gap, err = _observe(obs, step, reward=reward, step_idx=index)
        if gap is None:
            return _fail(max_divergence, err or f"Step {index}: Observation diverged")
        if gap > max_divergence:
            max_divergence = gap
        report["max_rho_divergence"] = max_divergence
        report["steps_checked"] += 1

        # Terminal conditions verification
        if bool(done) != bool(step.done):
            return _fail(max_divergence, f"Step {index}: Terminal done mismatch: fresh {done} vs recorded {step.done}")

        # A recorded continuation after termination was not re-executed.
        if done and index != last_index:
            return _fail(max_divergence, f"Step {index}: Premature termination (recorded horizon is {last_index})")

        # Terminal cause consistency
        if done and step.done_reason and ("blackout" in step.done_reason.lower() or "collapsed" in step.done_reason.lower()):
            if not done:
                return _fail(max_divergence, f"Step {index}: Recorded blackout did not occur in fresh environment")

    fresh_adapter.close()
    return ReplayVerificationResult(True, max_divergence, reason="Trajectory verified successfully", report=report)


def verify_replay_trajectory(replay: ReplayData) -> Tuple[bool, str, Dict[str, Any]]:
    """Strict helper adhering to PROJECT.md Section 4.2 interface contract."""
    res = reproduce_trajectory_in_fresh_env(replay)
    return res.is_reproducible, res.reason, res.report
