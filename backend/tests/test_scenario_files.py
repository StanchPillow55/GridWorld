import json

import pytest

from backend.app.simulator.scenarios import BENCHMARK_SCENARIOS, SCENARIOS_DIR, load_scenarios


def _write(root, folder_name, name, **fields):
    folder = root / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    body = {"id": name, "name": name, "description": "", "split": folder_name, **fields}
    (folder / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")


def test_every_benchmark_scenario_comes_from_a_file_in_its_split_folder():
    files = {path.stem: path.parent.name for path in SCENARIOS_DIR.glob("*/*.json")}
    assert files == {item.id: item.split.value for item in BENCHMARK_SCENARIOS.values()}
    assert set(files.values()) == {"dev", "held_out"}


def test_a_file_with_the_wrong_name_or_split_is_rejected(tmp_path):
    _write(tmp_path / "ok", "dev", "one")
    assert list(load_scenarios(tmp_path / "ok")) == ["one"]

    _write(tmp_path / "name", "dev", "one", id="two")
    with pytest.raises(ValueError, match="file name"):
        load_scenarios(tmp_path / "name")

    _write(tmp_path / "split", "dev", "one", split="held_out")
    with pytest.raises(ValueError, match="folder"):
        load_scenarios(tmp_path / "split")

    _write(tmp_path / "twice", "dev", "one")
    _write(tmp_path / "twice", "held_out", "one")
    with pytest.raises(ValueError, match="twice"):
        load_scenarios(tmp_path / "twice")

    with pytest.raises(FileNotFoundError):
        load_scenarios(tmp_path / "empty")
