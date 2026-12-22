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
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.variations import load_scenario
from sorcery_test.domain.variation import Placement


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_temple_patients_leave_party(tmp_path: Path) -> None:
    scenario = load_scenario("return-to-town").derive(
        "temple-return",
        characters={
            "Gareth": {"gold": 5000, "poison": 1},
            "Mira": {"status": "HELD"},
            "Pip": {"status": "DEAD", "hp": 0},
        },
    )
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
            assert [hero["status"] for hero in party[:3]] == ["OK", "HELD", "DEAD"]
            controls = Controls.connect(child, env, reports)
            controls.key("walk_forward", "Up")
            controls.screen("ENGINE:dialog")
            controls.key("climb_stairs", "Return")
            controls.screen("CASTLE")
            controls.capture("castle")
            saved = json.loads((root / "sav/game.json").read_bytes())
            state = ET.fromstring(saved["game"]["data"])
            active = state.findall("./value0/ptr_wrapper/data/value1/*")
            assert [node.text for node in active] == ["1", "4", "5", "6"]
            locations = {}
            for path in (root / "sav/characters").glob("*.json"):
                hero = json.loads(path.read_bytes())["character"]
                record = ET.fromstring(hero["data"])
                locations[hero["name"]] = record.findtext("./value0/value0")
            # Persisted Location values: PARTY = 0, TEMPLE = 2.
            assert locations["Gareth"] == "0"
            assert locations["Mira"] == "2"
            assert locations["Pip"] == "2"
            controls.finish()


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_last_hero_dies_on_castle_teleporter(tmp_path: Path) -> None:
    scenario = load_scenario(Path("tests/fixtures/experienced-six.json")).derive(
        "last-hero",
        characters={
            "Gareth": {"hp": 1, "poison": 2},
            **{
                name: {"status": "DEAD", "hp": 0}
                for name in ("Mira", "Pip", "Clara", "Ansel", "Rowan")
            },
        },
        placement=Placement(depth=-10, x=0, y=0, facing="EAST"),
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
            assert reports.read(child, "HANDOFF")["party"][0]["hp"] == 1
            controls = Controls.connect(child, env, reports)
            controls.move("walk_forward", "Up", "forward")
            controls.screen("GRAVEYARD")
            controls.key("continue", "Escape")
            controls.screen("CASTLE")
            controls.finish()
