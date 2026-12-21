"""Verify resolved expeditions at the first controllable frame and on return."""

import json
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from sorcery_test.adapters.process import launch
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.tools import run
from sorcery_test.adapters.variations import load_scenario
from sorcery_test.application.session import Session

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(sys.platform != "linux", reason="Needs private Xvfb"),
]
BUILD = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))


@pytest.mark.parametrize(
    "name", ["injured-party", "last-calfo", "werdna-approach", "return-to-town"]
)
def test_play_variation(name: str, tmp_path: Path) -> None:
    source = Path("scenarios") / f"{name}.json"
    original = source.read_bytes()
    variation = load_scenario(source)
    snapshot = tmp_path / "resolved.json"
    snapshot.write_text(variation.resolve())
    log = tmp_path / "game.log"
    session = ScenarioSession(BUILD, load_scenario(snapshot))
    with session.prepare(automated=True) as prepared:
        root, env = prepared.root, prepared.environment
        env.update(
            SORCERY_HANDOFF="1", SORCERY_TEST_SEED="12345", SORCERY_EXPEDITION=str(root)
        )
        with launch(root, log, env, "--start-engine", "--go-to") as game:
            ui = Session(game)
            ui.expect("ENGINE")
            report = json.loads(
                next(
                    s[8:]
                    for s in log.read_text().splitlines()
                    if s.startswith("HANDOFF ")
                )
            )
            for field, value in variation.placement.model_dump().items():
                assert report[field] == value
            assert report["effects"] == variation.effects.model_dump()
            expected = json.loads(variation.roster)["party"]
            for hero, actual in zip(expected, report["party"], strict=True):
                for field in ("name", "hp", "status", "gold", "divine", "arcane"):
                    assert actual[field] == hero[field]
                assert actual.get("poison", 0) == hero.get("poison", 0)
                assert [i["type"] for i in actual["inventory"]] == [
                    i["type"] for i in hero["inventory"]
                ]
            run(
                [
                    "xdotool",
                    "search",
                    "--onlyvisible",
                    "--name",
                    "^Sorcery$",
                    "windowfocus",
                ],
                env=env,
            )
            if name == "return-to-town":
                run(["xdotool", "key", "Up"], env=env)
                ui.expect("ENGINE:dialog")
                run(["xdotool", "key", "Return"], env=env)
                ui.expect("CASTLE")
                state = ET.fromstring(
                    json.loads((root / "sav/game.json").read_bytes())["game"]["data"]
                )
                assert [state.findtext(f".//data/value{i}") for i in (9, 10, 11)] == [
                    "0",
                    "false",
                    "false",
                ]
            else:
                run(["xdotool", "key", "Right"], env=env)
                ui.expect("ENGINE")
                assert '"turn":1' in log.read_text()
                run(["xdotool", "key", "Escape"], env=env)
                ui.expect("ENGINE:dialog")
                run(
                    [
                        "xdotool",
                        "key",
                        "--delay",
                        "160",
                        "Down",
                        "Down",
                        "Down",
                        "Return",
                    ],
                    env=env,
                )
                ui.expect("CASTLE")
            for key, screen in (
                ("Escape", "CASTLE:dialog"),
                ("Return", "MAINMENU"),
                ("Escape", "MAINMENU:dialog"),
            ):
                run(["xdotool", "key", key], env=env)
                ui.expect(screen)
            run(["xdotool", "key", "Return"], env=env)
            game.finish()
    assert source.read_bytes() == original
