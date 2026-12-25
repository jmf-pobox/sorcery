"""Choose a combat exit only after its button appears on the private display."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.tools import run
from sorcery_test.domain.session import JourneyError


class CombatChoice(Enum):
    """Pair a player shortcut with its menu and expected response."""

    LEAVE_IN_PEACE = ("friendly", "l", "peace")
    RUN = ("actions", "r", "escaped")

    def play(self, game: GameProcess, controls: Controls) -> None:
        """Wait through announcements and check the result before the maze returns."""
        menu, key, response = self.value
        _wait_for(game, controls, menu, "535x18+202+377")
        # Both shortcuts also turn the party in the maze.
        controls.reports.expect("choice screen", "COMBAT", game.screen())
        controls.key(self.name.lower(), key)
        _wait_for(game, controls, response, "486x18+201+358")


def _wait_for(game: GameProcess, controls: Controls, label: str, crop: str) -> None:
    name = f"combat-{label}"
    reference = Path("automation/gameplay/visual") / f"{name}.png"
    expected = run(["magick", reference, "-depth", "8", "gray:-"], capture=True)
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
            return
        game.pause(0.1)
    controls.reports.failure(name, reference.name, "timed out")
    controls.capture("failure")
    raise JourneyError(
        f"Missing {name} on combat screen; see {controls.reports.directory}"
    )
