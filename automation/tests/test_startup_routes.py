"""Exercise real startup routes with a private display and empty saves."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pytest

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.process import isolated_game, launch
from sorcery_test.adapters.tools import run
from sorcery_test.application.session import Session

BUILD = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(sys.platform != "linux", reason="Requires a private X display"),
]


@pytest.mark.parametrize(
    ("arguments", "first", "roster_size"),
    [((), "MAINMENU", 0), (("--quickstart",), "CASTLE", 12)],
)
def test_town_start(
    tmp_path: Path, arguments: tuple[str, ...], first: str, roster_size: int
) -> None:
    log = tmp_path / "startup.log"
    with (
        isolated_game(BUILD) as root,
        private_display(root) as env,
        launch(root, log, env, *arguments) as game,
    ):
        Session(game).expect(first)
        assert len(list((root / "sav/characters").glob("*.json"))) == roster_size
        assert "EXPEDITION_READY" not in log.read_text(errors="replace")


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (("--start-engine",), "depth=-1 x=0 y=0 facing=0 party=6"),
        (("--start-engine", "--go-to"), "depth=-7 x=10 y=7 facing=1 party=6"),
    ],
)
def test_dungeon_start(
    tmp_path: Path, arguments: tuple[str, ...], expected: str
) -> None:
    log = tmp_path / "startup.log"
    with isolated_game(BUILD) as root, private_display(root) as env:
        assert env["DISPLAY"]
        env["SORCERY_TEST_SEED"] = "12345"
        config = root / "cfg/config.ini"
        text = config.read_text()
        for key, value in (("depth", -7), ("x", 10), ("y", 7), ("dir", 1)):
            text, count = re.subn(
                rf"(?m)^quick_start_{key}\s*=.*$", f"quick_start_{key} = {value}", text
            )
            assert count == 1
        config.write_text(text)
        with launch(root, log, env, *arguments) as game:
            session = Session(game)
            placed = "--go-to" in arguments
            session.expect("ENGINE" if placed else "ENGINE:dialog")
            lines = log.read_text(errors="replace").splitlines()
            assert f"EXPEDITION_READY {expected}" in lines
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
            if not placed:
                run(["xdotool", "key", "Escape"], env=env)
                session.expect("ENGINE")
            run(["xdotool", "key", "m"], env=env)
            session.expect("AUTOMAP")


def test_quickload_after_combat(tmp_path: Path) -> None:
    """An F9 save after leaving combat must accept COMBAT as the previous screen."""
    log = tmp_path / "combat.log"
    with isolated_game(BUILD) as root, private_display(root) as env:
        env.update(SORCERY_HANDOFF="1", SORCERY_TEST_SEED="12345")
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

            def keys(*names: str) -> None:
                run(["xdotool", "key", "--delay", "60", *names], env=env, timeout=10)

            def moves() -> list[tuple[int, str]]:
                rows = [
                    json.loads(line[9:])
                    for line in log.read_text().splitlines()
                    if line.startswith("MOVEMENT ")
                ]
                return [(row["turn"], row["facing"]) for row in rows]

            # Turn in place until the seeded encounter. Run or leave in peace.
            for _ in range(24):
                if game.screen() == "COMBAT":
                    break
                keys(*(["Right"] * 10))
            session.expect("COMBAT")
            for _ in range(16):
                if game.screen() != "COMBAT":
                    break
                keys("r", "l")
                game.pause(0.5)
            session.expect("ENGINE")
            keys("F9")
            session.expect("ENGINE")
            saved = root / "sav/states/save_state.b64"
            assert saved.read_bytes().startswith(b"SORCERY\x00")
            before = moves()
            keys("Right")
            session.expect("ENGINE")
            first = moves()
            assert len(first) == len(before) + 1
            keys("F10")
            session.expect("ENGINE")
            keys("Right")
            session.expect("ENGINE")
            replay = moves()
            assert len(replay) == len(first) + 1
            assert replay[-1] == first[-1]
