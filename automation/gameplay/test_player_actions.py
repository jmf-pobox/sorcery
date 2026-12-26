"""Play the same expedition through ordinary controls on a private display."""

import json
import sys
from pathlib import Path

import pytest

from sorcery_test.dsl import load_scenario, start

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(sys.platform != "linux", reason="Requires Xvfb"),
]


def test_step_and_wall() -> None:
    with start("injured-party") as game:
        game.expect_party_size(6)
        game.expect_level(7)
        game.expect_position(10, 7)
        game.expect_facing("EAST")
        game.turn_right()
        game.expect_facing("SOUTH")
        game.walk_forward()
        game.expect_moved(False)
        game.expect_position(10, 7)
        game.turn_left()
        game.walk_forward()
        game.expect_moved(True)
        game.expect_position(11, 7)
        game.inspect_member(1)
        game.expect_member("Gareth", hp=3)
        game.expect_inventory(
            "PLATE_MAIL", "LONG_SWORD_PLUS_1", "LARGE_SHIELD", "POTION_OF_DIOS"
        )
        game.close_inspection()
        game.walk_backward()
        game.expect_position(10, 7)
        game.turn_around()
        game.expect_facing("WEST")


def test_inspect_empty_pack() -> None:
    """A hero who sold the last item can still open and leave the Info tab."""
    party = load_scenario("injured-party").derive(
        "empty-pack", characters={"Gareth": {"inventory": []}}
    )
    with start(party) as game:
        game.inspect_member(1)
        game.expect_member("Gareth", hp=3)
        game.expect_inventory()
        game.close_inspection()
        game.expect_screen("ENGINE")


def test_party_and_raw_navigation() -> None:
    with start("injured-party") as game:
        game.press_key("m")
        game.expect_screen("AUTOMAP")
        game.press_key("Escape")
        game.expect_screen("ENGINE")
        game.inspect_member(2)
        game.expect_member("Mira", poison=2)
        game.close_inspection()
        game.inspect_member(4)
        game.expect_member("Clara", hp=0, status="DEAD")
        game.close_inspection()


def test_raw_and_named_turns() -> None:
    with start("injured-party") as game:
        game.press_key("Right")
        game.expect_facing("SOUTH")
        game.turn_right()
        game.expect_facing("WEST")
        game.press_key("m")
        game.expect_screen("AUTOMAP")


def test_inspect_all_six() -> None:
    scenario = load_scenario(Path("scenarios/parties/experienced-six.json"))
    party = json.loads(scenario.roster)["party"]
    with start(scenario) as game:
        for slot, hero in enumerate(party, 1):
            game.inspect_member(slot)
            fields = {
                k: v
                for k, v in hero.items()
                if k not in ("inventory", "name", "known_spells")
            }
            game.expect_member(hero["name"], **fields)
            game.expect_inventory(*(item["type"] for item in hero["inventory"]))
            game.close_inspection()


def test_failure_evidence() -> None:
    with (
        pytest.raises(AssertionError, match=r"turn_right.*facing.*WEST.*SOUTH"),
        start("injured-party", seed=2468) as game,
    ):
        game.turn_right()
        game.expect_facing("WEST")
    failure = json.loads((game.evidence / "failure.json").read_text())
    assert failure["scenario"] == "injured-party"
    assert failure["action"] == "turn_right"
    assert failure["index"] == 1
    assert failure["field"] == "facing"
    assert failure["expected"] == "WEST"
    assert failure["observed"] == "SOUTH"
    assert failure["seed"] == 2468
    assert failure["revision"] == game.initial["revision"]
    assert "SORCERY_TEST_SEED=2468 nix run .#scenario" in failure["launch"]
    for name in ("game.log", "actions.jsonl", "resolved.json", "failure.png"):
        assert (game.evidence / name).stat().st_size > 0
