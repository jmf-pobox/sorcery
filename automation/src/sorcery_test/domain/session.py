"""Decide whether a transition finished or the game returned to the previous screen."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import final


class JourneyError(RuntimeError):
    """The game did not behave as the scenario required."""


@final
@dataclass(frozen=True, slots=True)
class Transition:
    """Describe the screen and timing constraints for the next input."""

    expected: str
    timeout: timedelta = timedelta(seconds=20)

    @property
    def settle(self) -> float:
        """Return the delay in seconds before the next input can be sent."""
        # Module::_fade consumes input for 500 ms after the first frame.
        return 1.6 if self.expected in {"MAINMENU", "CASTLE"} else 0.8

    def ready(self, current: str, elapsed: timedelta) -> bool:
        """Check for arrival and raise JourneyError if the deadline passes."""
        if current == self.expected:
            return True
        if elapsed >= self.timeout:
            raise JourneyError(f"Expected {self.expected}, last screen was {current}")
        return False

    def confirm(self, current: str) -> None:
        """Raise JourneyError if the expected screen disappeared during the fade."""
        if current != self.expected:
            raise JourneyError(f"Left {self.expected} before input: now on {current}")
