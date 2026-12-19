from __future__ import annotations

from typing import Self, final

import pytest

from sorcery_test.application.session import Session
from sorcery_test.domain.session import JourneyError


@final
class FakeFrames:
    _frames: list[str]
    _elapsed: float

    def __new__(cls, frames: list[str]) -> Self:
        self = super().__new__(cls)
        self._frames = frames.copy()
        self._elapsed = 0
        return self

    def now(self) -> float:
        return self._elapsed

    def pause(self, seconds: float) -> None:
        self._elapsed += seconds

    def screen(self) -> str:
        return self._frames.pop(0) if len(self._frames) > 1 else self._frames[0]


def test_transition() -> None:
    frames = FakeFrames(["START", "MAINMENU"])
    Session(frames).expect("MAINMENU")
    assert frames.now() == pytest.approx(1.7)


def test_reopened_tavern() -> None:
    with pytest.raises(JourneyError, match="Left CASTLE"):
        Session(FakeFrames(["CASTLE", "TAVERN"])).expect("CASTLE")


def test_timeout() -> None:
    with pytest.raises(JourneyError, match="Expected TAVERN"):
        Session(FakeFrames(["CASTLE"])).expect("TAVERN")
