"""Choose a combat exit only after its button appears on the private display."""

from __future__ import annotations

import subprocess
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.tools import run
from sorcery_test.domain.session import JourneyError


@dataclass(frozen=True, slots=True, kw_only=True)
class CombatChoice:
    """Pair a player shortcut with its menu and expected response."""

    name: str
    menu: str
    key: str
    response: str

    def play(self, game: GameProcess, controls: Controls) -> None:
        """Wait through announcements and check the result before the maze returns."""
        _wait_for(game, controls, self.menu, "535x18+202+377")
        # Both shortcuts also turn the party in the maze.
        controls.reports.expect("choice screen", "COMBAT", game.screen())
        controls.key(self.name, self.key)
        _wait_for(game, controls, self.response, "486x18+201+358")


LEAVE_IN_PEACE = CombatChoice(
    name="leave_in_peace", menu="friendly", key="l", response="peace"
)
RUN = CombatChoice(name="run", menu="actions", key="r", response="escaped")


def _wait_for(game: GameProcess, controls: Controls, label: str, crop: str) -> None:
    name = f"combat-{label}"
    reference = Path("automation/gameplay/visual") / f"{name}.png"
    try:
        if _matches(game, controls, reference, crop):
            return
    except (OSError, subprocess.SubprocessError) as error:
        controls.reports.failure(name, reference.name, str(error))
        _capture_failure(controls)
        raise JourneyError(f"Cannot compare {name}: {error}") from error
    controls.reports.failure(name, reference.name, "timed out")
    _capture_failure(controls)
    raise JourneyError(
        f"Missing {name} on combat screen; see {controls.reports.directory}"
    )


def _capture_failure(controls: Controls) -> None:
    # A second screenshot must not mask the original failure.
    with suppress(OSError, subprocess.SubprocessError, JourneyError):
        controls.capture("failure")


def _matches(game: GameProcess, controls: Controls, reference: Path, crop: str) -> bool:
    name = reference.stem
    expected = run(
        ["magick", reference, "-depth", "8", "gray:-"], capture=True, timeout=5
    )
    deadline = game.now() + 10
    while game.now() < deadline:
        controls.reports.expect(name, "COMBAT", game.screen())
        controls.capture(name)
        image = controls.reports.directory / f"{name}.png"
        actual = run(
            [
                "magick",
                image,
                "-crop",
                crop,
                "+repage",
                "-colorspace",
                "Gray",
                "-threshold",
                "45%",
                "-depth",
                "8",
                "gray:-",
            ],
            capture=True,
            timeout=5,
        )
        if actual == expected:
            return True
        game.pause(0.1)
    return False
