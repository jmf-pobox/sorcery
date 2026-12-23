"""Observe exploration effects through the party panel on private Xvfb."""

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import launch
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.tools import run
from sorcery_test.dsl import Scenario, load_scenario, start

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(sys.platform != "linux", reason="Requires private Xvfb"),
]


def test_carried_rings_stack() -> None:
    """All six start at 10 HP and share the same regeneration tick."""
    expected = {"Gareth": 12, "Mira": 4, "Pip": 9, "Clara": 8, "Ansel": 6, "Rowan": 7}
    with start("ring-stacking", seed=1) as game:
        assert [hero["hp"] for hero in game.initial["party"]] == [10] * 6
        game.walk_forward()
        game.expect_position(11, 7)
        for slot, (name, hp) in enumerate(expected.items(), 1):
            game.inspect_member(slot)
            game.expect_member(name, hp=hp, status="OK")
            game.close_inspection()


def test_regeneration_across_item_types() -> None:
    """The amulet (+5), garb (+1) and ring (+1) all apply while carried."""
    items = [
        {"type": kind, "known": True, "equipped": False}
        for kind in ("AMULET_OF_WERDNA", "GARB_OF_LORDS", "RING_OF_HEALING")
    ]
    case = load_scenario("ring-stacking").derive(
        "mixed-healing", characters={"Gareth": {"inventory": items}}
    )
    with start(case, seed=1) as game:
        assert game.initial["party"][0]["hp"] == 10
        game.walk_forward()
        game.inspect_member(1)
        game.expect_member("Gareth", hp=17)
        game.close_inspection()


def test_ring_drain_and_poison() -> None:
    expected = (
        ("Gareth", 4, "OK"),
        ("Mira", 3, "OK"),
        ("Pip", 1, "OK"),
        ("Clara", 0, "DEAD"),
        ("Ansel", 1, "OK"),
        ("Rowan", 0, "DEAD"),
    )
    with start("ring-drain", seed=1) as game:
        game.walk_forward()
        game.expect_position(11, 7)
        for slot, (name, hp, status) in enumerate(expected, 1):
            game.inspect_member(slot)
            game.expect_member(name, hp=hp, status=status)
            game.close_inspection()


@pytest.mark.parametrize(("status", "remaining"), [("HELD", 6), ("DEAD", 6), ("OK", 5)])
def test_field_spell(tmp_path: Path, status: str, remaining: int) -> None:
    scenario = load_scenario("held-priest").derive(
        "cast-milwa",
        characters={"Clara": {"status": status, "hp": 0 if status == "DEAD" else 42}},
    )
    with _cast(tmp_path, scenario, 12345, status, "MILWA") as controls:
        _close(controls)
        assert controls.inspect(4)["divine"][0] == remaining


def test_dios_skips_dead_target(tmp_path: Path) -> None:
    scenario = load_scenario("temple-patient")
    with _cast(tmp_path, scenario, 42, "OK", "DIOS") as controls:
        controls.key("try_gareth", "Return")
        controls.screen("INSPECT:dialog")
        controls.key("next_patient", "Down")
        controls.key("heal_mira", "Return")
        _close(controls)
        gareth = controls.inspect(1)
        assert gareth["hp"] == 0
        assert gareth["status"] == "DEAD"
        _close(controls)
        assert 2 <= controls.inspect(2)["hp"] <= 9
        _close(controls)
        assert controls.inspect(4)["divine"][0] == 5


def _close(controls: Controls) -> None:
    controls.key("close_inspection", "Escape")
    controls.screen("ENGINE")


@contextmanager
def _cast(
    tmp_path: Path, scenario: Scenario, seed: int, status: str, spell: str
) -> Iterator[Controls]:
    out = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    reports = Observations(tmp_path, scenario.name, seed)
    (tmp_path / "resolved.json").write_text(scenario.resolve())
    with ScenarioSession(out, scenario).prepare(automated=True) as prepared:
        env = prepared.environment | dict(
            SORCERY_HANDOFF="1",
            SORCERY_TEST_SEED=str(seed),
            SORCERY_EXPEDITION=str(prepared.root),
        )
        with launch(
            prepared.root, reports.log, env, "--start-engine", "--go-to"
        ) as child:
            initial = reports.read(child, "HANDOFF")["party"]
            if spell == "DIOS":
                assert initial[0]["hp"] == 0
                assert initial[1]["hp"] == 1
            controls = Controls.connect(child, env, reports)
            priest = controls.inspect(4)
            assert priest["status"] == status
            assert priest["divine"][0] == 6
            row = {"DIOS": "250", "MILWA": "271"}[spell]
            for label, x, y in (("spell", "643", "450"), (spell, "510", row)):
                reports.begin(label, "click", x, y)
                run(
                    [
                        "xdotool",
                        "getwindowfocus",
                        "mousemove",
                        "--window",
                        "%1",
                        x,
                        y,
                        "sleep",
                        "0.3",
                        "click",
                        "1",
                        "mousemove",
                        "0",
                        "0",
                        "sleep",
                        "0.3",
                    ],
                    env=env,
                    timeout=5,
                )
                controls.screen("INSPECT:dialog")
            yield controls
            controls.finish()
