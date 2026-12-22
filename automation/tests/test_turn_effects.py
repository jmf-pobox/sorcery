"""Observe exploration effects through the party panel on private Xvfb."""

import os
import sys
from pathlib import Path

import pytest

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.play import start
from sorcery_test.adapters.process import launch
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.tools import run
from sorcery_test.adapters.variations import load_scenario

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(sys.platform != "linux", reason="Requires private Xvfb"),
]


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
    out = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    reports = Observations(tmp_path, scenario.name, 12345)
    (tmp_path / "resolved.json").write_text(scenario.resolve())
    with ScenarioSession(out, scenario).prepare(automated=True) as prepared:
        env = prepared.environment | dict(
            SORCERY_HANDOFF="1",
            SORCERY_TEST_SEED="12345",
            SORCERY_EXPEDITION=str(prepared.root),
        )
        with launch(
            prepared.root, reports.log, env, "--start-engine", "--go-to"
        ) as child:
            reports.read(child, "HANDOFF")
            controls = Controls.connect(child, env, reports)
            priest = controls.inspect(4)
            assert priest["status"] == status
            assert priest["divine"][0] == 6
            for label, x, y in (("spell", "643", "450"), ("MILWA", "510", "271")):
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
            controls.key("close_inspection", "Escape")
            controls.screen("ENGINE")
            assert controls.inspect(4)["divine"][0] == remaining
            controls.finish()
