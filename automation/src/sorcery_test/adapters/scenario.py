"""Stage a scenario beside a disposable executable before starting Sorcery."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Self, final

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.process import isolated_game
from sorcery_test.domain.session import JourneyError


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
