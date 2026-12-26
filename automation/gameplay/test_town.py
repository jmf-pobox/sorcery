"""Return from B1, visit the castle services and verify a fresh load."""

from __future__ import annotations

import json
import os
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path

import pytest

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import launch
from sorcery_test.adapters.saves import character, inventory
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.tools import run
from sorcery_test.application.session import Session
from sorcery_test.dsl import load_scenario


def _party(root: Path) -> list[int]:
    save = json.loads((root / "sav/game.json").read_bytes())
    state = ET.fromstring(save["game"]["data"])
    return [
        int(n.text or "") for n in state.findall("./value0/ptr_wrapper/data/value1/*")
    ]


def _gold(root: Path) -> int:
    return int(character(root, 1).findtext("value12/*[key='7']/value", ""))


def _key(c: Controls, action: str, key: str, screen: str) -> None:
    c.key(action, key)
    c.screen(screen)


def _visit(c: Controls, service: str) -> None:
    row = {"TAVERN": 198, "INN": 219, "SHOP": 240, "TEMPLE": 261, "EDGEOFTOWN": 282}
    c.screen("CASTLE")
    c.click(service, 510, row[service])
    c.screen(service)
    c.capture(service)


def _treat_and_recruit(c: Controls, root: Path, pause: Callable[[float], None]) -> None:
    _visit(c, "TEMPLE")
    _key(c, "select_mira", "Return", "PAY")
    # Clara has 101 gold. The temple requires 1,000 to treat Mira.
    c.click("clara_cannot_pay", 510, 254)
    c.screen("PAY")
    c.capture("insufficient-gold")
    _key(c, "cancel_payment", "Escape", "TEMPLE")
    assert _gold(root) == 5000
    _key(c, "select_mira", "Return", "PAY")
    _key(c, "gareth_pays", "Return", "HEAL")
    # The temple performs four two-second stages before applying the cure.
    pause(8.5)
    c.capture("treatment")
    _key(c, "leave_treatment", "Escape", "TEMPLE")
    _key(c, "leave_temple", "Escape", "CASTLE")
    _visit(c, "TAVERN")
    c.click("add_member", 510, 198)
    c.screen("ADD")
    _key(c, "recruit_mira", "Return", "ADD")
    assert _party(root) == [1, 4, 5, 6, 2]
    assert _gold(root) == 4000
    assert character(root, 2).findtext("value17") == "0"
    _key(c, "leave_add", "Escape", "TAVERN")
    _key(c, "leave_tavern", "Escape", "CASTLE")


def _rest_and_trade(c: Controls, root: Path) -> None:
    _visit(c, "INN")
    _key(c, "select_gareth", "Return", "STAY")
    _key(c, "ten_gold_room", "Down", "STAY")
    _key(c, "rest", "Return", "NOLEVELUP")
    _key(c, "leave_rest", "Escape", "INN")
    _key(c, "leave_inn", "Escape", "CASTLE")
    _visit(c, "SHOP")
    _key(c, "select_gareth", "Return", "STORE")
    _key(c, "buy", "Return", "BUY")
    _key(c, "buy_long_sword", "Return", "BUY")
    assert inventory(character(root, 1)) == [1]
    assert _gold(root) == 3965  # One week at the inn and a 25 gold sword.
    _key(c, "leave_buy", "Escape", "STORE")
    c.click("sell", 510, 220)
    c.screen("SELL")
    _key(c, "sell_long_sword", "Return", "SELL")
    assert inventory(character(root, 1)) == []
    assert _gold(root) == 3977
    for screen in ("STORE", "SHOP", "CASTLE"):
        _key(c, "return_to_" + screen, "Escape", screen)


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Requires private Xvfb")
def test_town_services(tmp_path: Path) -> None:
    """Cure a patient, rejoin the party, rest, trade and inspect the roster."""
    scenario = load_scenario("town-services")
    reports = Observations(tmp_path, scenario.name, 1)
    (tmp_path / "resolved.json").write_text(scenario.resolve())
    out = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    with ScenarioSession(out, scenario).prepare(automated=True) as prepared:
        root = prepared.root
        env = prepared.environment | dict(
            SORCERY_HANDOFF="1", SORCERY_TEST_SEED="1", SORCERY_EXPEDITION=str(root)
        )
        with launch(root, reports.log, env, "--start-engine", "--go-to") as child:
            initial = {
                hero["id"]: hero for hero in reports.read(child, "HANDOFF")["party"]
            }
            assert initial[4]["gold"] == 101
            c = Controls.connect(child, env, reports)
            _key(c, "stairs", "Up", "ENGINE:dialog")
            _key(c, "climb", "Return", "CASTLE")
            assert _party(root) == [1, 4, 5, 6]
            _treat_and_recruit(c, root, child.pause)
            _rest_and_trade(c, root)
            c.finish()
        reload_dir = tmp_path / "reload"
        reload_dir.mkdir()
        loaded = Observations(reload_dir, scenario.name, 1)
        with launch(root, loaded.log, env, "--load") as child:
            Session(child).expect("CASTLE")
            window = (
                run(
                    ["xdotool", "search", "--onlyvisible", "--pid", str(child.pid)],
                    env=env,
                    capture=True,
                    timeout=5,
                )
                .decode()
                .strip()
            )
            assert window.isdigit()
            run(["xdotool", "windowfocus", window], env=env, timeout=5)
            c = Controls(child, env, window, loaded)
            assert _party(root) == [1, 4, 5, 6, 2]
            assert character(root, 3).findtext("value0") == "2"
            for slot, member in enumerate((1, 4, 5, 6, 2), 1):
                hero = c.inspect(slot)
                old = initial[member]
                assert hero["name"] == old["name"]
                assert hero["inventory"] == old["inventory"]
                assert hero["status"] == "OK"
                assert hero["hp"] == (72 if member == 1 else old["hp"])
                assert hero["gold"] == (3977 if member == 1 else old["gold"])
                _key(c, "leave_inspection", "Escape", "CASTLE")
            _visit(c, "EDGEOFTOWN")
            _key(c, "training", "Return", "TRAINING")
            c.click("roster", 510, 315)
            c.screen("ROSTER")
            offset = c.key("inspect_roster", "Return")
            c.screen("INSPECT")
            selected = loaded.read(child, "INSPECTION", offset)
            assert (selected["name"], selected["id"]) == ("Ansel", 5)
            c.capture("training-inspection")
            for screen in ("ROSTER", "TRAINING", "EDGEOFTOWN", "CASTLE"):
                _key(c, "return_to_" + screen, "Escape", screen)
            assert _party(root) == []
            # Training sends all active members to the tavern. Pip stays at the temple.
            assert [character(root, n).findtext("value0") for n in range(1, 7)] == [
                "1",
                "1",
                "2",
                "1",
                "1",
                "1",
            ]
            c.finish()
