"""Exercise the next step after quickload and checkpoint resume in private Xvfb."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import pytest

from sorcery_test.adapters.process import GameProcess, launch
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.tools import run
from sorcery_test.application.session import Session

BUILD = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(sys.platform != "linux", reason="Requires Xvfb"),
]


def _snapshot(game: GameProcess, log: Path, tag: str, count: int = 1) -> dict[str, Any]:
    deadline = game.now() + 10
    while game.now() < deadline:
        lines = log.read_text(errors="replace").splitlines(keepends=True)
        reports = [
            line for line in lines if line.startswith(tag + " ") and line.endswith("\n")
        ]
        if len(reports) >= count:
            data: dict[str, Any] = json.loads(reports[count - 1].split(" ", 1)[1])
            data.pop("elapsed_ms", None)
            return data
        if any(line.startswith("CHECKPOINT_REJECTED") for line in lines):
            pytest.fail(f"Capture rejected after restoration; see {log}")
        game.screen()
        game.pause(0.05)
    pytest.fail(f"Missing {tag} on {game.screen()}; see {log}")


@pytest.mark.parametrize("depth,y", [(-8, 2), (-9, 1)])
@pytest.mark.parametrize("quickload", [False, True])
def test_restored_maze(tmp_path: Path, depth: int, y: int, quickload: bool) -> None:
    """Compare the full reported state, then actually enter the room or chute."""
    scenario = ScenarioSession(BUILD, Path("tests/fixtures/experienced-six.json"))
    with scenario.prepare(automated=True) as prepared:
        root, env = prepared.root, prepared.environment
        (root / "checkpoints").mkdir()
        env.update(
            SORCERY_HANDOFF="1",
            SORCERY_EXPEDITION=str(root),
            SORCERY_TEST_SEED="12345",
            SORCERY_CHECKPOINT_BUILD=hashlib.sha256(
                (root / "sorcery").read_bytes()
            ).hexdigest(),
        )
        config = root / "cfg/config.ini"
        text = config.read_text()
        for field, value in (("depth", depth), ("x", 8), ("y", y), ("dir", 0)):
            text, count = re.subn(
                rf"(?m)^quick_start_{field}\s*=.*$",
                f"quick_start_{field} = {value}",
                text,
            )
            assert count == 1
        config.write_text(text)
        source = root / "scenario.json"
        party = json.loads(source.read_text())
        party["party"][0]["inventory"].append(
            dict(type="RING_OF_HEALING", known=True, equipped=False)
        )
        source.write_text(json.dumps(party))

        def key(name: str) -> None:
            run(["xdotool", "key", name], env=env, timeout=10)

        path = root / "checkpoints/exploration.bin"
        captured: dict[str, Any] = {}
        encounter: dict[str, Any] = {}
        for resume in (False, True):
            log = tmp_path / ("resume.log" if resume else "start.log")
            if resume:
                env["SORCERY_RESUME_CHECKPOINT"] = "1"
            with launch(root, log, env, "--start-engine", "--go-to") as game:
                session = Session(game)
                session.expect("ENGINE")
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
                    timeout=10,
                )
                initial = _snapshot(game, log, "HANDOFF")
                if not resume:
                    assert initial["item_details"]["1"][-1]["regeneration"] == 1
                    assert initial["item_details"]["1"][3]["name"] == "Potion"
                    assert initial["occupied"]
                    if quickload:
                        key("F9")
                        session.expect("ENGINE")
                        key("Right")
                        assert _snapshot(game, log, "MOVEMENT")["facing"] == "EAST"
                        key("F10")
                        session.expect("ENGINE")
                    key("F6")
                    captured = _snapshot(game, log, "CAPTURE")
                    assert captured == initial
                else:
                    assert initial == captured
                key("Up")
                if depth == -8:
                    session.expect("COMBAT")
                    observed = _snapshot(game, log, "ROOM_ENCOUNTER")
                    assert observed["room"] in captured["occupied"]
                    assert observed["groups"]
                    if resume:
                        assert observed == encounter
                    else:
                        encounter = observed
                else:
                    session.expect("ENGINE:dialog")
                    key("Escape")
                    session.expect("ENGINE")
                    departure = path.read_bytes()
                    key("F6")
                    landed = _snapshot(game, log, "CAPTURE", 1 if resume else 2)
                    assert (landed["depth"], landed["x"], landed["y"]) == (-10, 0, 0)
                    if not resume:
                        # Keep the B9 checkpoint for the second process.
                        path.write_bytes(departure)
