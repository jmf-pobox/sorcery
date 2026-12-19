"""Decide whether a transition finished or the game returned to the previous screen."""

from __future__ import annotations

from dataclasses import dataclass


class JourneyError(RuntimeError):
    """The game did not behave as the scenario required."""


@dataclass(frozen=True, slots=True)
class Transition:
    expected: str
    timeout: float = 20.0

    @property
    def settle(self) -> float:
        # Module::_fade consumes input for 500 ms after the first frame.
        return 1.6 if self.expected in {"MAINMENU", "CASTLE"} else 0.8

    def ready(self, current: str, elapsed: float) -> bool:
        if current == self.expected:
            return True
        if elapsed >= self.timeout:
            raise JourneyError(f"Expected {self.expected}, last screen was {current}")
        return False

    def confirm(self, current: str) -> None:
        if current != self.expected:
            raise JourneyError(f"Left {self.expected} before input: now on {current}")
