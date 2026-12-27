"""Check the party saved when the B1 stairs lead back to the castle."""

import json
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import launch
from sorcery_test.adapters.saves import character
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.application.session import Session
from sorcery_test.dsl import load_scenario


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_temple_patients_leave_party(tmp_path: Path) -> None:
    scenario = load_scenario("castle-return-lost")
    out = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    reports = Observations(tmp_path, scenario.name, 1)
    (tmp_path / "resolved.json").write_text(scenario.resolve())
    with ScenarioSession(out, scenario).prepare(automated=True) as prepared:
        root = prepared.root
        env = prepared.environment | dict(
            SORCERY_HANDOFF="1", SORCERY_TEST_SEED="1", SORCERY_EXPEDITION=str(root)
        )
        with launch(root, reports.log, env, "--start-engine", "--go-to") as child:
            party = reports.read(child, "HANDOFF")["party"]
            assert [hero["status"] for hero in party] == [
                "OK",
                "HELD",
                "DEAD",
                "AFRAID",
                "ASLEEP",
                "LOST",
            ]
            assert party[5]["name"] == "Rowan"
            assert party[5]["status"] == "LOST"
            controls = Controls.connect(child, env, reports)
            controls.key("walk_forward", "Up")
            controls.screen("ENGINE:dialog")
            controls.key("climb_stairs", "Return")
            controls.screen("CASTLE")
            controls.capture("castle")
            saved = json.loads((root / "sav/game.json").read_bytes())
            state = ET.fromstring(saved["game"]["data"])
            active = state.findall("./value0/ptr_wrapper/data/value1/*")
            assert [node.text for node in active] == ["1", "4", "5"]
            locations = {}
            for path in (root / "sav/characters").glob("*.json"):
                hero = json.loads(path.read_bytes())["character"]
                record = ET.fromstring(hero["data"])
                locations[hero["name"]] = record.findtext("./value0/value0")
            # Persisted Location values: PARTY = 0, TEMPLE = 2.
            assert locations["Gareth"] == "0"
            assert locations["Mira"] == "2"
            assert locations["Pip"] == "2"
            assert locations["Rowan"] == "-1"
            assert [character(root, n).findtext("value17") for n in (4, 5)] == [
                "0",
                "0",
            ]
            controls.finish()
        with launch(root, tmp_path / "reload.log", env, "--load") as child:
            Session(child).expect("CASTLE")
            assert character(root, 6).findtext("value17") == "8"  # LOST


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
@pytest.mark.parametrize("hp", [1, 3])
def test_last_hero_on_castle_teleporter(tmp_path: Path, hp: int) -> None:
    scenario = load_scenario("last-hero").derive(
        "teleporter", characters={"Gareth": {"hp": hp}}
    )
    out = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    reports = Observations(tmp_path, scenario.name, 13)
    (tmp_path / "resolved.json").write_text(scenario.resolve())
    with ScenarioSession(out, scenario).prepare(automated=True) as prepared:
        root = prepared.root
        env = prepared.environment | dict(
            SORCERY_HANDOFF="1", SORCERY_TEST_SEED="13", SORCERY_EXPEDITION=str(root)
        )
        with launch(root, reports.log, env, "--start-engine", "--go-to") as child:
            assert reports.read(child, "HANDOFF")["party"][0]["hp"] == hp
            controls = Controls.connect(child, env, reports)
            controls.move("walk_forward", "Up", "forward")
            if hp == 1:
                controls.screen("GRAVEYARD")
                controls.key("continue", "Escape")
            controls.screen("CASTLE")
            saved = json.loads((root / "sav/game.json").read_bytes())
            state = ET.fromstring(saved["game"]["data"])
            active = state.findall("./value0/ptr_wrapper/data/value1/*")
            assert [node.text for node in active] == ([] if hp == 1 else ["1"])
            if hp == 1:
                heroes = list((root / "sav/characters").glob("*.json"))
                assert len(heroes) == 6
                for path in heroes:
                    hero = json.loads(path.read_bytes())["character"]
                    record = ET.fromstring(hero["data"])
                    # The whole party is dead in the maze, available for rescue.
                    assert record.findtext("./value0/value0") == "3"
                    assert record.findtext("./value0/value17") == "6"
            controls.finish()
