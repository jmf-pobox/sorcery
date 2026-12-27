"""Derive named expeditions without modifying their ancestors."""

import json
import subprocess
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from sorcery_test.adapters import expedition
from sorcery_test.domain.config import Command
from sorcery_test.domain.variation import Effects, Placement
from sorcery_test.dsl import load_scenario

SOURCE = Path("scenarios/parties/experienced-six.json")


def test_derive(tmp_path: Path) -> None:
    original = SOURCE.read_bytes()
    base = load_scenario(SOURCE)
    less = base.derive("last-calfo", characters={"Clara": {"divine": {2: 0}}})
    assert less.changes == {"Clara.divine.2": [1, 0]}
    assert json.loads(base.roster) == json.loads(original)
    assert SOURCE.read_bytes() == original
    changed = less.derive(
        "injured",
        characters={
            "Gareth": {"hp": 3},
            "Mira": {"poison": 2},
            "Clara": {"status": "DEAD", "hp": 0},
        },
        placement=Placement(depth=-9, x=8, y=1, facing="NORTH"),
        effects=Effects(light_turns=17, maporfic=True),
    )
    assert json.loads(changed.roster)["party"][3]["divine"][1] == 0
    assert "Clara.divine.2" not in changed.changes
    resolved = tmp_path / "snapshot.json"
    resolved.write_text(changed.resolve())
    assert load_scenario(resolved).resolve() == changed.resolve()
    assert changed.derive("same", characters={"Gareth": {"hp": 3}}).changes == {}


def test_files(tmp_path: Path) -> None:
    source = tmp_path / "base.json"
    source.write_bytes(SOURCE.read_bytes())
    variant = tmp_path / "variant.json"
    variant.write_text(
        '{"extends":"base.json","characters":{"Clara":{"divine":{"2":0}}}}'
    )
    assert load_scenario(variant).changes == {"Clara.divine.2": [1, 0]}
    source.write_text('{"extends":"variant.json"}')
    with pytest.raises(ValueError, match="cycle"):
        load_scenario(variant)
    source.unlink()
    with pytest.raises(ValueError, match="Missing"):
        load_scenario(variant)


@pytest.mark.parametrize(
    "delta",
    [
        '{"Nobody":{"hp":1}}',
        '{"Clara":{"hp":true}}',
        '{"Gareth":{"hps":1}}',
        '{"Clara":{"divine":{"8":1}}}',
        '{"Mira":{"poison":-1}}',
        '{"Clara":{"hp":0}}',
        '{"Clara":{"status":"DEAD"}}',
        '{"Clara":{"hp":1,"hp":2}}',
    ],
)
def test_bad_changes(tmp_path: Path, delta: str) -> None:
    source = tmp_path / "bad.json"
    source.write_text('{"extends":"base.json","characters":' + delta + "}")
    (tmp_path / "base.json").write_bytes(SOURCE.read_bytes())
    with pytest.raises(ValueError):
        load_scenario(source)


def test_launch_and_replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SORCERY_TEST_SESSION", raising=False)
    dist = tmp_path / "dist"
    (dist / "cfg").mkdir(parents=True)
    (dist / "dat").mkdir()
    (dist / "sorcery").write_bytes(b"test executable")
    config = dist / "cfg/config.ini"
    config.write_text(
        "".join(f"quick_start_{k} = 0\n" for k in ("x", "y", "dir", "depth"))
    )
    child = MagicMock()
    process = child.return_value.__enter__.return_value
    process.wait.return_value = 0
    monkeypatch.setattr(subprocess, "Popen", child)
    expedition.play_scenario(tmp_path, Command.SCENARIO, ("return-to-town", "resolve"))
    child.assert_not_called()
    snapshot = next(tmp_path.glob("scenarios/*/resolved.json"))
    expedition.play_scenario(tmp_path, Command.SCENARIO, (str(snapshot), "resume"))
    assert child.call_args.kwargs["env"]["SORCERY_RESUME_CHECKPOINT"] == "1"
    assert not child.call_args.kwargs["cwd"].exists()
    expedition.play_scenario(tmp_path, Command.LEVEL_SEVEN, ())
    assert "SORCERY_RESUME_CHECKPOINT" not in child.call_args.kwargs["env"]
    assert "quick_start_depth = 0" in config.read_text()
    process.wait.side_effect = [
        KeyboardInterrupt,
        subprocess.TimeoutExpired("game", 5),
        -9,
    ]
    with pytest.raises(KeyboardInterrupt):
        expedition.play_scenario(tmp_path, Command.LEVEL_SEVEN, ())
    process.terminate.assert_called_once()
    process.kill.assert_called_once()
    assert not child.call_args.kwargs["cwd"].exists()
    process.wait.side_effect = [7]
    with pytest.raises(subprocess.CalledProcessError) as failed:
        expedition.play_scenario(tmp_path, Command.LEVEL_SEVEN, ())
    assert failed.value.returncode == 7
    snapshot.write_text("modified")
    with pytest.raises(ValueError, match="Conflicting"):
        expedition.play_scenario(tmp_path, Command.SCENARIO, ("return-to-town",))
    assert snapshot.read_text() == "modified"
    with pytest.raises(ValueError, match="Expected scenario"):
        expedition.play_scenario(tmp_path, Command.SCENARIO, ())


@pytest.mark.parametrize(
    "invalid",
    [
        "[]",
        "{}",
        '{"version":2,"party":[]}',
        '{"version":1,"party":[]}',
        '{"roster":{}}',
        '{"extends":"base","unknown":1}',
        '{"extends":false}',
        '{"name":""}',
        '{"extends":"base.json","placement":0}',
    ],
)
def test_bad_source(tmp_path: Path, invalid: str) -> None:
    source = tmp_path / "variant.json"
    source.write_text(invalid)
    (tmp_path / "base.json").write_bytes(SOURCE.read_bytes())
    with pytest.raises(ValueError):
        load_scenario(source)


@pytest.mark.parametrize("status", ["DEAD", "LOST"])
def test_fallen_hero_requires_zero_hp_and_no_poison(status: str) -> None:
    base = load_scenario(SOURCE)
    with pytest.raises(ValueError, match="Inconsistent HP"):
        base.derive("invalid", characters={"Mira": {"status": status, "hp": 1}})
    with pytest.raises(ValueError, match="poison"):
        base.derive(
            "invalid", characters={"Mira": {"status": status, "hp": 0, "poison": 2}}
        )


def test_inventory_and_slots() -> None:
    base = load_scenario(SOURCE)
    with pytest.raises(ValueError, match="inventory"):
        base.derive("bad", characters={"Mira": {"inventory": [], "add_items": []}})
    with pytest.raises(ValueError, match="Duplicate"):
        base.derive("bad", characters={"Clara": {"divine": {2: 0, "2": 1}}})
    approach = load_scenario(Path("scenarios/werdna-approach.json"))
    assert approach.placement.depth == -9
    assert approach.changes["Gareth.inventory.5"] == [
        None,
        {"type": "RING_OF_HEALING", "known": True, "equipped": False},
    ]
    assert "Gareth.inventory" not in approach.changes
