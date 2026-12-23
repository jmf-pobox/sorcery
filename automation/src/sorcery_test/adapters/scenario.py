"""Stage a scenario beside a disposable executable before starting Sorcery."""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Self, final

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.process import isolated_game
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.variation import Placement, Scenario


@final
@dataclass(frozen=True, slots=True)
class PreparedGame:
    """Describe the private working directory and child environment for a launch."""

    root: Path
    environment: dict[str, str]

    def play(self, env: dict[str, str]) -> None:
        """Wait for interactive play to finish before removing the staged files."""
        command = [str(self.root / "sorcery"), "--start-engine", "--go-to"]
        with subprocess.Popen(command, cwd=self.root, env=env) as child:
            try:
                status = child.wait()
            except KeyboardInterrupt:
                # Sorcery handles SIGTERM on the game loop. Give it time to
                # finish writing before falling back to a forced shutdown.
                child.terminate()
                try:
                    child.wait(timeout=5)
                except (KeyboardInterrupt, subprocess.TimeoutExpired):
                    child.kill()
                    child.wait()
                raise
            if status:
                raise subprocess.CalledProcessError(status, command)


@final
class ScenarioSession:
    """Keep the original scenario, player configuration and saves outside a run."""

    _out: Path
    _scenario: bytes

    _variation: Scenario | None

    def __new__(cls, out: Path, source: Path | Scenario) -> Self:
        """Read the scenario before allocating a display or starting a process.

        Raises:
            JourneyError: The source is missing or has an unsupported envelope.
        """
        self = super().__new__(cls)
        self._out = out.resolve()
        self._variation = source if isinstance(source, Scenario) else None
        self._scenario = (
            source.roster if isinstance(source, Scenario) else cls._read(source)
        )
        return self

    @classmethod
    def _read(cls, source: Path) -> bytes:
        if not source.is_file():
            raise JourneyError(f"Missing scenario: {source}")
        data = source.read_bytes()
        try:
            document = json.loads(data)
        except ValueError as error:
            raise JourneyError(f"Invalid scenario JSON: {source}") from error
        cls._validate_fields(document, source)
        return data

    @staticmethod
    def _validate_fields(document: object, source: Path) -> None:
        if not isinstance(document, dict):
            raise JourneyError(f"Expected a scenario object: {source}")
        version = document.get("version")
        if type(version) is not int or version != 1:
            raise JourneyError(f"Unsupported scenario version: {source}")
        if unknown := sorted(document.keys() - {"version", "party"}):
            raise JourneyError(f"Unsupported scenario field: {unknown[0]}")

    @staticmethod
    def place(root: Path, square: Placement) -> None:
        """Set the starting square in the disposable copy of config.ini."""
        config = root / "cfg/config.ini"
        text = config.read_text()
        direction = ("NORTH", "EAST", "SOUTH", "WEST").index(square.facing)
        for key, value in (
            ("depth", square.depth),
            ("x", square.x),
            ("y", square.y),
            ("dir", direction),
        ):
            text, count = re.subn(
                rf"(?m)^quick_start_{key}\s*=.*$", f"quick_start_{key} = {value}", text
            )
            if count != 1:
                raise JourneyError(f"Expected one quick_start_{key} setting")
        config.write_text(text)

    @contextmanager
    def prepare(self, *, automated: bool) -> Iterator[PreparedGame]:
        """Keep the session alive for one launch and clean up on every exit.

        Raises:
            JourneyError: Automated input has no private display.
        """
        with isolated_game(self._out) as root:
            (root / "scenario.json").write_bytes(self._scenario)
            if self._variation:
                self.place(root, self._variation.placement)
                (root / "effects.json").write_text(
                    self._variation.effects.model_dump_json()
                )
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
