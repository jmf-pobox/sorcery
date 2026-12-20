"""Wait for the game to settle before delivering additional input."""

from __future__ import annotations

from datetime import timedelta
from typing import Protocol, Self, final

from sorcery_test.domain.session import Transition


class Frames(Protocol):
    """Provide screen observations and a monotonic clock."""

    def screen(self) -> str:
        """Return the most recently presented screen."""
        ...

    def now(self) -> float:
        """Return the clock reading in seconds."""
        ...

    def pause(self, seconds: float) -> None:
        """Advance the clock by the requested interval."""
        ...


@final
class Session:
    """Check transitions within a single game process."""

    _frames: Frames

    def __new__(cls, frames: Frames) -> Self:
        """Use a single source for the clock and observed frames."""
        self = super().__new__(cls)
        self._frames = frames
        return self

    def expect(self, screen: str) -> None:
        """Raise JourneyError if the game misses or leaves the requested screen."""
        transition = Transition(screen)
        start = self._frames.now()
        while not transition.ready(
            self._frames.screen(), timedelta(seconds=self._frames.now() - start)
        ):
            self._frames.pause(0.1)
        self._frames.pause(transition.settle)
        transition.confirm(self._frames.screen())
