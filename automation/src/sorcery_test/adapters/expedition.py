"""Launch interactive expeditions and automated game journeys."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from typer import echo

from sorcery_test.adapters import game
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.domain.config import Command, Settings
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import Trace


def run_game(config: Settings, target: Command, trace: Trace, out: Path) -> None:
    """Launch a startup check or drive the requested private game sessions."""
    if config.darwin or target == Command.STARTUP:
        game.startup(out)
        return
    runs = config.repetitions if target == Command.STRESS else 1
    for i in range(runs):
        echo(f"Game launch {i + 1}/{runs}")
        game.exercise(out, trace, target == Command.REPLAY)


def play_level_seven(out: Path) -> None:
    """Run the full game until the player quits, then discard the expedition."""
    session = ScenarioSession(out, Path("tests/fixtures/experienced-six.json"))
    with session.prepare(automated=False) as prepared:
        root = prepared.root
        config = root / "cfg/config.ini"
        text = config.read_text()
        for key, value in (("depth", -7), ("x", 10), ("y", 7), ("dir", 1)):
            text, count = re.subn(
                rf"(?m)^quick_start_{key}\s*=.*$", f"quick_start_{key} = {value}", text
            )
            if count != 1:
                raise JourneyError(f"Expected one quick_start_{key} setting")
        config.write_text(text)
        subprocess.run(
            [root / "sorcery", "--start-engine", "--go-to"],
            cwd=root,
            env=os.environ | prepared.environment | {"SORCERY_EXPEDITION": str(root)},
            check=True,
        )
