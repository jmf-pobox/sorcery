"""Exercise real startup routes with a private display and empty saves."""

from __future__ import annotations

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
