"""Benchmark scenarios, loaded from ``scenarios/dev`` and ``scenarios/held_out``.

One JSON file per scenario. The file name is the scenario id and the folder is
the split, so a held-out scenario cannot be relabeled as development by editing
one field. A file that breaks either rule stops the import.
"""

from pathlib import Path
from typing import Dict, List, Optional

from backend.app.schemas import ScenarioConfig, ScenarioSplit

SCENARIOS_DIR = Path(__file__).resolve().parents[3] / "scenarios"


def load_scenarios(root: Path = SCENARIOS_DIR) -> Dict[str, ScenarioConfig]:
    scenarios: Dict[str, ScenarioConfig] = {}
    for split in ScenarioSplit:
        for path in sorted((root / split.value).glob("*.json")):
            scenario = ScenarioConfig.model_validate_json(path.read_text(encoding="utf-8"))
            if scenario.id != path.stem:
                raise ValueError(f"{path}: scenario id {scenario.id!r} does not match the file name.")
            if scenario.split != split:
                raise ValueError(f"{path}: split {scenario.split.value!r} does not match the folder.")
            if scenario.id in scenarios:
                raise ValueError(f"{path}: scenario id {scenario.id!r} is used twice.")
            scenarios[scenario.id] = scenario
    if not scenarios:
        raise FileNotFoundError(f"No scenario files found under {root}.")
    return scenarios


BENCHMARK_SCENARIOS: Dict[str, ScenarioConfig] = load_scenarios()


def get_scenario(scenario_id: str) -> ScenarioConfig:
    if scenario_id in BENCHMARK_SCENARIOS:
        return BENCHMARK_SCENARIOS[scenario_id]
    raise ValueError(f"Unknown scenario ID: {scenario_id}")


def list_scenarios(split: Optional[str] = None) -> List[ScenarioConfig]:
    scenarios = list(BENCHMARK_SCENARIOS.values())
    if split:
        return [s for s in scenarios if s.split.value == split]
    return scenarios
