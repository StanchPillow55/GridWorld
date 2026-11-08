import logging
from typing import List, Optional, Tuple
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


def reproduce_trajectory_in_fresh_env(replay: ReplayData) -> Tuple[bool, float]:
    """
    Independently verify trajectory by re-executing recorded actions
    in a freshly instantiated Grid2Op environment without reading saved observations.
    Returns (is_reproducible, max_numerical_divergence).
    """
    fresh_adapter = Grid2OpAdapter(replay.provenance.env_name)
    env = fresh_adapter.env

    obs = fresh_adapter.reset_chronic(
        chronic_id=replay.provenance.chronic_id,
        seed=replay.provenance.seed
    )

    if not replay.steps:
        fresh_adapter.close()
        return False, float("inf")

    max_divergence = 0.0

    def _fail(divergence: float) -> Tuple[bool, float]:
        fresh_adapter.close()
        return False, divergence

    def _observe(observation, recorded, reward: Optional[float]) -> Optional[float]:
        """Return the rho-vector divergence, or None when topology, reward, or balance disagree."""
        fresh_rho = np.asarray(observation.rho, dtype=float)
        recorded_rho = np.asarray(recorded.line_rhos, dtype=float)
        if fresh_rho.shape != recorded_rho.shape:
            return None
        rho_gap = float(np.max(np.abs(fresh_rho - recorded_rho))) if fresh_rho.size else 0.0
        if not np.isfinite(rho_gap):
            return None
        if [bool(status) for status in observation.line_status] != list(recorded.line_status):
            return None
        fresh_load = float(np.sum(observation.load_p))
        fresh_gen = float(np.sum(observation.prod_p))
        if abs(fresh_load - float(recorded.total_load_mw)) > 1e-3:
            return None
        if abs(fresh_gen - float(recorded.total_gen_mw)) > 1e-3:
            return None
        if reward is not None and abs(float(reward) - float(recorded.reward)) > 1e-3:
            return None
        return rho_gap

    initial_gap = _observe(obs, replay.steps[0], reward=None)
    if initial_gap is None or initial_gap > 1e-3:
        return _fail(initial_gap if initial_gap is not None else float("inf"))
    max_divergence = initial_gap

    last_index = len(replay.steps) - 1
    for index, step in enumerate(replay.steps[1:], start=1):
        action, _is_valid = fresh_adapter.create_grid2op_action(step.action_taken)
        try:
            obs, reward, done, _info = env.step(action)
        except Exception:
            logger.exception("Fresh environment rejected a recorded action at step %s", index)
            return _fail(max_divergence)

        gap = _observe(obs, step, reward=reward)
        if gap is None:
            return _fail(max_divergence)
        if gap > max_divergence:
            max_divergence = gap
        if gap > 1e-3 or bool(done) != bool(step.done):
            return _fail(max_divergence)
        # A recorded continuation after termination was not re-executed.
        if done and index != last_index:
            return _fail(max_divergence)

    fresh_adapter.close()
    return True, max_divergence
