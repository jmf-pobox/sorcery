from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from sorcery_test.domain.config import LABELS, Command
from sorcery_test.domain.ctest import require_tests


class Toolchain(Protocol):
    def configure(self, target: Command) -> None: ...
    def compile(self) -> None: ...
    def registered(self) -> set[str]: ...
    def run_tests(self, target: Command) -> set[str]: ...
    def play(self, args: tuple[str, ...]) -> None: ...


@dataclass(frozen=True, slots=True)
class Native:
    _tools: Toolchain

    def build(self, target: Command = Command.BUILD) -> None:
        self._tools.configure(target)
        self._tools.compile()

    def test(self, target: Command = Command.TEST) -> None:
        require_tests(self._tools.registered())
        passed = self._tools.run_tests(target)
        if target not in LABELS:
            require_tests(passed)

    def run(self, target: Command, args: tuple[str, ...]) -> None:
        if target == Command.INDEX:
            self._tools.configure(target)
            return
        self.build(target)
        if target == Command.PLAY:
            self._tools.play(args)
        elif target != Command.BUILD:
            self.test(target)
