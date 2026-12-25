"""Traffic sealed-evaluation gate.

The default path refuses. Hash verification is not authorization. An authorized
run requires the traffic token, the recorded manifest hash, and closed discovery.
This module is not imported by traffic discovery or traffic memory.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional

from backend.app.lab.discovery import classify_attack
from backend.app.lab.traffic.discovery import DOMAIN, PUBLISHED_SEALED_DISTURBANCES, PUBLISHED_SEALED_ROUTES
from backend.app.lab.traffic.physics import CorridorSpec
from backend.app.lab.traffic.runner import noop_choose, planner_choose, run_episode

PROJECT_ROOT = Path(__file__).resolve().parents[4]
MANIFEST_PATH = PROJECT_ROOT / "studies" / "traffic" / "sealed" / "manifest.json"
HASH_PATH = PROJECT_ROOT / "studies" / "traffic" / "sealed" / "manifest.sha256"
TRAFFIC_SEAL_TOKEN = "user-authorized-traffic-sealed-eval"


class TrafficSealUnauthorized(PermissionError):
    """Raised when a caller tries to execute the traffic seal without authorization."""


def registered_traffic_seal_hash() -> str:
    if not MANIFEST_PATH.exists() or not HASH_PATH.exists():
        raise TrafficSealUnauthorized("Traffic seal or its registered hash file is missing.")
    digest = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
    recorded = HASH_PATH.read_text(encoding="utf-8").strip()
    if digest != recorded:
        raise TrafficSealUnauthorized(
            "Traffic seal bytes do not match the recorded SHA-256. Refusing to run or rewrite it."
        )
    return recorded


def evaluate_traffic_sealed(
    authorization: str = "",
    discovery_closed: bool = False,
    manifest_hash: str = "",
    runner=None,
) -> Optional[Dict[str, Any]]:
    """Refuse unless the traffic token, the recorded hash, and closed discovery are all present.

    The grid token does not authorize this seal. The default call does not read the manifest.
    """
    if authorization != TRAFFIC_SEAL_TOKEN:
        raise TrafficSealUnauthorized(
            "No traffic sealed-evaluation authorization was provided. "
            "The manifest hash is not permission to run it."
        )
    if not discovery_closed:
        raise TrafficSealUnauthorized("Traffic discovery is not closed. Sealed scenarios stay unread.")
    if not manifest_hash:
        raise TrafficSealUnauthorized(
            "The recorded traffic manifest hash is required. Hash verification is not authorization by itself."
        )
    recorded = registered_traffic_seal_hash()
    if manifest_hash != recorded:
        raise TrafficSealUnauthorized("Provided hash does not match the recorded traffic seal.")
    if runner is not None:
        return runner()
    return _execute_authorized()


def _execute_authorized() -> Dict[str, Any]:
    """Run the sealed scenarios after the gate has already accepted the credentials."""
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    physics = manifest.get("physics") or {}
    catalog = tuple(physics.get("catalog") or ["noop", "meter"])
    rows = []
    for scenario in manifest.get("sealed_scenarios", []):
        route_id = int(scenario["route_id"])
        disturbance_id = int(scenario["disturbance_id"])
        if route_id not in PUBLISHED_SEALED_ROUTES or disturbance_id not in PUBLISHED_SEALED_DISTURBANCES:
            raise TrafficSealUnauthorized("Sealed manifest contains a scenario outside the published traffic seal.")
        spec = CorridorSpec(
            route_id=route_id,
            disturbance_id=disturbance_id,
            residual_capacity=int(scenario["residual_capacity"]),
            seed=int(scenario.get("seed", 42)),
            horizon=int(scenario.get("horizon", 8)),
            injection_step=int(scenario.get("injection_step", 4)),
            jam_limit=int(physics.get("jam_limit", 5)),
            base_capacity=int(physics.get("base_capacity", 4)),
            base_inflow=int(physics.get("base_inflow", 3)),
            meter_inflow=int(physics.get("meter_inflow", 1)),
            initial_queue=int(physics.get("initial_queue", 0)),
            forecast_cap=int(physics.get("forecast_budget", 3)),
            catalog=catalog,
        )
        planner = run_episode(spec, planner_choose(spec))
        noop = run_episode(spec, noop_choose)
        injection_step = int(scenario.get("injection_step", 4))
        rows.append({
            "scenario_id": scenario["scenario_id"],
            "route_id": route_id,
            "disturbance_id": disturbance_id,
            "residual_capacity": int(scenario["residual_capacity"]),
            "seed": int(scenario.get("seed", 42)),
            "horizon": int(scenario.get("horizon", 8)),
            "injection_step": injection_step,
            "planner_survived": planner.survived,
            "planner_survival_steps": planner.survival_steps,
            "planner_peak_queue": planner.peak_queue,
            "noop_survived": noop.survived,
            "noop_survival_steps": noop.survival_steps,
            "noop_peak_queue": noop.peak_queue,
            "classification": classify_attack(
                planner_survived=planner.survived,
                noop_survived=noop.survived,
                noop_steps=noop.survival_steps,
                injection_step=injection_step,
            ),
            "planner_resources": planner.resources(),
            "noop_resources": noop.resources(),
        })
    return {
        "domain": DOMAIN,
        "executed": True,
        "administration": "same_author_preregistered",
        "blinded": False,
        "independently_administered": False,
        "feeds_policy_selection": False,
        "rows": rows,
    }
