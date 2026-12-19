from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from sorcery_test.domain.session import Transition


class Frames(Protocol):
    def screen(self) -> str: ...
    def now(self) -> float: ...
    def pause(self, seconds: float) -> None: ...


@dataclass(frozen=True, slots=True)
class Session:
    _frames: Frames

    def expect(self, screen: str) -> None:
        transition = Transition(screen)
        start = self._frames.now()
        while not transition.ready(self._frames.screen(), self._frames.now() - start):
            self._frames.pause(0.1)
        self._frames.pause(transition.settle)
        transition.confirm(self._frames.screen())
