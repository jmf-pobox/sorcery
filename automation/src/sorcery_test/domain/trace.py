from __future__ import annotations

import re
from dataclasses import dataclass

from sorcery_test.domain.session import JourneyError


def seed_number(value: str) -> int:
    if not re.fullmatch("[0-9]{1,10}", value) or int(value) > 4294967295:
        raise ValueError("Expected a decimal uint32 seed")
    return int(value)


@dataclass(frozen=True, slots=True)
class Trace:
    mode: str
    seed: int
    steps: tuple[str, ...] = ()

    @classmethod
    def parse(cls, text: str) -> Trace:
        header, *steps = text.split("\n")
        match = re.fullmatch("sorcery-v1 (smoke|gameplay) ([0-9]+)", header)
        if not match or not text.endswith("\n") or "" in steps[:-1]:
            raise ValueError("Invalid Sorcery replay")
        return cls(match[1], seed_number(match[2]), tuple(steps[:-1]))

    def check(self, index: int, action: str) -> None:
        # A failure recording can stop partway through a scenario.
        if index < len(self.steps) and action != self.steps[index]:
            raise JourneyError(
                f"Replay diverged at {index}: expected {self.steps[index]}, got {action}"
            )

    def complete(self, count: int) -> None:
        if count < len(self.steps):
            raise JourneyError(f"Unhandled replay step: {self.steps[count]}")
