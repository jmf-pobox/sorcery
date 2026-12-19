from __future__ import annotations

from dataclasses import dataclass

import pytest

from sorcery_test.application.session import Session
from sorcery_test.domain.session import JourneyError


@dataclass
class FakeFrames:
    frames: list[str]
    elapsed: float = 0

    def now(self) -> float:
        return self.elapsed

    def pause(self, seconds: float) -> None:
        self.elapsed += seconds

    def screen(self) -> str:
        return self.frames.pop(0) if len(self.frames) > 1 else self.frames[0]


def test_transition() -> None:
    frames = FakeFrames(["START", "MAINMENU"])
    Session(frames).expect("MAINMENU")
    assert frames.elapsed == pytest.approx(1.7)


def test_reopened_tavern() -> None:
    with pytest.raises(JourneyError, match="Left CASTLE"):
        Session(FakeFrames(["CASTLE", "TAVERN"])).expect("CASTLE")


def test_timeout() -> None:
    with pytest.raises(JourneyError, match="Expected TAVERN"):
        Session(FakeFrames(["CASTLE"])).expect("TAVERN")
