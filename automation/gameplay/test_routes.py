"""Replay named map transitions from the settled square before each input."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

import pytest

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import GameProcess, launch
from sorcery_test.adapters.recording import digest
from sorcery_test.adapters.saves import character
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.visual import region
from sorcery_test.domain.session import JourneyError
from sorcery_test.dsl import Effects, Placement, load_scenario

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb"),
]

# Start immediately before the feature. On B3 the wrapped square is a spinner.
_STARTS = {
    "wall": Placement(depth=-7, x=10, y=7, facing="SOUTH"),
    "stairs": Placement(depth=-7, x=11, y=7, facing="NORTH"),
    "cancel-stairs": Placement(depth=-7, x=11, y=7, facing="NORTH"),
    "wrap-spinner": Placement(depth=-3, x=19, y=3, facing="EAST"),
    "darkness": Placement(depth=-1, x=9, y=12, facing="NORTH"),
    "teleport": Placement(depth=-1, x=4, y=9, facing="EAST"),
    "sign": Placement(depth=-1, x=9, y=11, facing="NORTH"),
    "lift": Placement(depth=-1, x=10, y=7, facing="NORTH"),
    "chute": Placement(depth=-9, x=8, y=1, facing="NORTH"),
}


def _capture(c: Controls, game: GameProcess) -> dict[str, Any]:
    c.screen("ENGINE")
    offset = c.key("checkpoint", "F6")
    return c.reports.read(game, "CAPTURE", offset)


def _step(name: str, c: Controls, game: GameProcess) -> None:
    offset = c.key("walk_forward", "Up")
    move = c.reports.read(game, "MOVEMENT", offset)
    c.reports.expect("moved", name != "wall", move["moved"])
    if name in {"stairs", "cancel-stairs", "sign", "lift", "chute"}:
        c.screen("ENGINE:dialog")
        c.capture(name)
        if name == "sign":
            (c.reports.directory / "visual").mkdir()
            region(c.reports.directory, "sign", "435x18+280+282")
        if name == "stairs":
            c.click("descend", 435, 318)
        else:
            if name == "lift":
                c.click("floor_b", 490, 300)
                # The elevator takes one second and reopens on the new floor.
                game.pause(2)
                c.screen("ENGINE:dialog")
            c.key("dismiss", "Escape")
    if name == "wall":
        game.pause(2.2)  # Wait for the collision message to expire.
    c.screen("ENGINE")
    if name == "wrap-spinner":
        c.key("automap", "m")
        c.screen("AUTOMAP")
        c.capture("automap")
        c.key("close_map", "Escape")
        c.screen("ENGINE")
        c.key("show_controls", "F1")
        game.pause(0.5)
        c.capture("maze-help")
        (c.reports.directory / "visual").mkdir()
        region(c.reports.directory, "maze-help", "258x20+394+399")
        c.key("hide_controls", "F1")


@contextmanager
def _evidence(controls: Controls) -> Iterator[None]:
    try:
        yield
    except Exception as error:
        controls.reports.failure("route", "complete", str(error))
        with suppress(OSError, subprocess.SubprocessError, JourneyError):
            controls.capture("failure")
        raise


def _wipe(c: Controls, root: Path) -> dict[str, Any]:
    c.key("castle_teleporter", "Up")
    c.screen("GRAVEYARD")
    c.capture("wipe")
    c.key("return", "Escape")
    c.screen("CASTLE")
    data = json.loads((root / "sav/game.json").read_text())["game"]["data"]
    party = ET.fromstring(data).find("./value0/ptr_wrapper/data/value1")
    c.reports.expect("active heroes", 0, len(party) if party is not None else None)
    # The six dead heroes must remain available for rescue on B10 at (1, 0).
    fields = (
        "value0",
        "value17",
        "value2/data",
        "value1/data/value0",
        "value1/data/value1",
    )
    heroes = []
    for number in range(1, 7):
        saved = character(root, number)
        hero = tuple(saved.findtext(key) for key in fields)
        c.reports.expect(
            f"hero {number}: location, status, floor, x, y",
            ("3", "6", "-10", "1", "0"),
            hero,
        )
        heroes.append(hero)
    return {"rescue": heroes}


@pytest.mark.parametrize(
    ("name", "destination"),
    [
        ("wall", (-7, 10, 7, "SOUTH")),
        ("stairs", (-8, 0, 0, "NORTH")),
        ("cancel-stairs", (-7, 11, 8, "NORTH")),
        ("wrap-spinner", (-3, 0, 3, "NORTH")),
        ("darkness", (-1, 9, 13, "NORTH")),
        ("teleport", (-1, 15, 4, "EAST")),
        ("sign", (-1, 9, 12, "NORTH")),
        ("lift", (-2, 10, 8, "NORTH")),
        ("chute", (-10, 0, 0, "NORTH")),
        ("wipe", None),
    ],
)
def test_route(
    tmp_path: Path, name: str, destination: tuple[int, int, int, str] | None
) -> None:
    """Compare the first attempt with a fresh launch from the original F6 save."""
    scenario = (
        load_scenario("last-hero")
        if name == "wipe"
        else load_scenario("injured-party").derive(
            name,
            placement=_STARTS[name],
            effects=Effects(light_turns=17, maporfic=True),
        )
    )
    seed = 13 if name == "wipe" else 12345
    out = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    saved = tmp_path / "exploration.bin"
    first: dict[str, Any] | None = None
    for attempt in ("start", "resume"):
        evidence = tmp_path / attempt
        evidence.mkdir()
        reports = Observations(evidence, name, seed)
        (evidence / "resolved.json").write_text(scenario.resolve())
        with ScenarioSession(out, scenario).prepare(automated=True) as prepared:
            root = prepared.root
            path = root / "checkpoints/exploration.bin"
            path.parent.mkdir()
            env = prepared.environment | dict(
                SORCERY_TEST_SEED=str(seed),
                SORCERY_EXPEDITION=str(root),
                SORCERY_HANDOFF="1",
                SORCERY_CHECKPOINT_BUILD=digest(root / "sorcery"),
            )
            if attempt == "resume":
                path.write_bytes(saved.read_bytes())
                env["SORCERY_RESUME_CHECKPOINT"] = "1"
            with launch(root, reports.log, env, "--start-engine", "--go-to") as game:
                initial = reports.read(game, "HANDOFF")
                initial.pop("elapsed_ms")
                c = Controls.connect(game, env, reports)
                with _evidence(c):
                    if attempt == "start":
                        reports.expect("checkpoint", initial, _capture(c, game))
                        saved.write_bytes(path.read_bytes())
                        (tmp_path / "before.json").write_text(json.dumps(initial))
                    else:
                        before = json.loads((tmp_path / "before.json").read_text())
                        reports.expect("restored turn", before, initial)
                    if destination is None:
                        state = _wipe(c, root)
                    else:
                        _step(name, c, game)
                        state = _capture(c, game)
                        square = tuple(state[k] for k in ("depth", "x", "y", "facing"))
                        reports.expect("destination", destination, square)
                        reports.expect("turn", 1, state["turn"])
                        effects = {
                            "light_turns": 0 if name == "darkness" else 16,
                            "latumapic": False,
                            "maporfic": True,
                        }
                        reports.expect("effects", effects, state["effects"])
                        tiles = state["explored"][str(state["depth"])]
                        reports.expect(
                            "explored", True, [state["x"], state["y"]] in tiles
                        )
                    if attempt == "start":
                        first = state
                    else:
                        reports.expect("replay", first, state)
                c.finish()
