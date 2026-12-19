"""Stage a scenario beside a disposable executable before starting Sorcery."""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Self, final

from typer import echo

from sorcery_test.adapters import game
from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.process import isolated_game
from sorcery_test.domain.config import Command, Settings
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import Trace


@final
@dataclass(frozen=True, slots=True)
class PreparedGame:
    """Describe the private working directory and child environment for a launch."""

    root: Path
    environment: dict[str, str]


@final
class ScenarioSession:
    """Keep the original scenario, player configuration and saves outside a run."""

    _out: Path
    _scenario: bytes

    def __new__(cls, out: Path, source: Path) -> Self:
        """Read the scenario before allocating a display or starting a process.

        Raises:
            JourneyError: The source is missing or has an unsupported envelope.
        """
        self = super().__new__(cls)
        self._out = out.resolve()
        self._scenario = cls._read(source)
        return self

    @staticmethod
    def _read(source: Path) -> bytes:
        if not source.is_file():
            raise JourneyError(f"Missing scenario: {source}")
        data = source.read_bytes()
        try:
            document = json.loads(data)
        except ValueError as error:
            raise JourneyError(f"Invalid scenario JSON: {source}") from error
        version = document.get("version") if isinstance(document, dict) else None
        if not isinstance(version, int) or isinstance(version, bool) or version != 1:
            raise JourneyError(f"Unsupported scenario version: {source}")
        return data

    @contextmanager
    def prepare(self, *, automated: bool) -> Iterator[PreparedGame]:
        """Keep the session alive for one launch and clean up on every exit.

        Raises:
            JourneyError: Automated input has no private display.
        """
        with isolated_game(self._out) as root:
            (root / "scenario.json").write_bytes(self._scenario)
            # Keep application preferences and caches local. Leave HOME and display
            # credentials intact for a human using the desktop session.
            paths = {
                "XDG_CONFIG_HOME": str(root / "cfg"),
                "XDG_DATA_HOME": str(root / "dat"),
                "XDG_CACHE_HOME": str(root / "cache"),
            }
            display: AbstractContextManager[dict[str, str]]
            display = private_display(root) if automated else nullcontext({})
            with display as env:
                if automated and not env.get("DISPLAY"):
                    raise JourneyError("Automated scenarios require private Xvfb")
                yield PreparedGame(root, paths | env)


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
