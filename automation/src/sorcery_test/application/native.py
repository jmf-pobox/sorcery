"""Coordinate builds and require the expected native tests to run."""

from __future__ import annotations

from typing import Protocol, Self, final

from sorcery_test.domain.config import LABELS, Command
from sorcery_test.domain.ctest import require_tests


class Toolchain(Protocol):
    """Define the build and test operations required by the runner."""

    def configure(self, target: Command) -> None:
        """Prepare the build for a target."""
        ...

    def compile(self) -> None:
        """Build the configured targets."""
        ...

    def registered(self) -> set[str]:
        """List the available test groups."""
        ...

    def run_tests(self, target: Command) -> set[str]:
        """Return the groups that passed the requested run."""
        ...

    def play(self, args: tuple[str, ...]) -> None:
        """Launch the desktop game."""
        ...


@final
class Native:
    """Apply the fork's test requirements to a native toolchain."""

    _tools: Toolchain

    def __new__(cls, tools: Toolchain) -> Self:
        """Select the tools for this run."""
        self = super().__new__(cls)
        self._tools = tools
        return self

    def build(self, target: Command = Command.BUILD) -> None:
        """Configure and compile the requested variant."""
        self._tools.configure(target)
        self._tools.compile()

    def test(self, target: Command = Command.TEST) -> None:
        """Raise JourneyError if a required group is missing or skipped."""
        require_tests(self._tools.registered())
        passed = self._tools.run_tests(target)
        if target not in LABELS:
            require_tests(passed)

    def run(self, target: Command, args: tuple[str, ...]) -> None:
        """Run a native operation, stopping immediately on build failure."""
        if target == Command.INDEX:
            self._tools.configure(target)
            return
        self.build(target)
        if target == Command.PLAY:
            self._tools.play(args)
        elif target != Command.BUILD:
            self.test(target)
