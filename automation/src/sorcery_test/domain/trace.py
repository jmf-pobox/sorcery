"""Validate a versioned recording before replaying its checked-in scenario."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Self, final

from sorcery_test.domain.session import JourneyError


@final
@dataclass(frozen=True, slots=True)
class Trace:
    """Represent a complete recording or a prefix ending at the point of failure."""

    mode: str
    seed: int
    steps: tuple[str, ...] = ()

    @staticmethod
    def parse_seed(value: str) -> int:
        """Parse a decimal uint32 seed or raise ValueError."""
        if not re.fullmatch(r"\d{1,10}", value, re.ASCII) or int(value) > 4294967295:
            raise ValueError("Expected a decimal uint32 seed")
        return int(value)

    @classmethod
    def parse(cls, text: str) -> Self:
        """Read a v1 trace, raising ValueError for a malformed header or step."""
        header, *steps = text.split("\n")
        match = re.fullmatch(r"sorcery-v1 (smoke|gameplay) (\d+)", header, re.ASCII)
        if not match or not text.endswith("\n") or "" in steps[:-1]:
            raise ValueError("Invalid Sorcery replay")
        return cls(match[1], cls.parse_seed(match[2]), tuple(steps[:-1]))


@final
class ReplayCursor:
    """Track progress through a recording without modifying the original trace."""

    _steps: tuple[str, ...]
    _index: int

    def __new__(cls, trace: Trace) -> Self:
        """Start at the first recorded action."""
        self = super().__new__(cls)
        self._steps = trace.steps
        self._index = 0
        return self

    @property
    def index(self) -> int:
        """Return the zero-based position of the next action."""
        return self._index

    def accept(self, action: str) -> None:
        """Advance on a match or raise JourneyError without consuming the step."""
        # A failure recording can stop partway through a scenario.
        if self._index < len(self._steps) and action != self._steps[self._index]:
            raise JourneyError(
                f"Replay diverged at {self._index}: "
                f"expected {self._steps[self._index]}, got {action}"
            )
        self._index += 1

    def complete(self) -> None:
        """Raise JourneyError if the scenario ended before the recorded actions."""
        if self._index < len(self._steps):
            raise JourneyError(f"Unhandled replay step: {self._steps[self._index]}")
