"""Select the operations and gameplay scenario for a test run."""

from __future__ import annotations

from typing import Self, final

from sorcery_test.domain.config import Command
from sorcery_test.domain.trace import Trace


@final
class Suite:
    """Select checks and a recording mode for the requested command."""

    _target: Command

    def __new__(cls, target: Command) -> Self:
        """Bind the suite to a single command."""
        self = super().__new__(cls)
        self._target = target
        return self

    def operations(self) -> list[Command]:
        """Expand full verification into its ordered checks."""
        if self._target != Command.ALL:
            return [self._target]
        return [
            Command.AUTOMATION,
            Command.ARCHITECTURE,
            Command.VERIFY,
            Command.PROPERTIES,
            Command.COVERAGE,
            Command.COMPARE,
            Command.SANITIZE,
            Command.STRESS,
        ]

    def scenario_trace(self, seed: int) -> Trace:
        """Select a smoke or gameplay recording with the requested seed."""
        full = self._target in (Command.COVERAGE, Command.GAMEPLAY, Command.VISUAL)
        return Trace("gameplay" if full else "smoke", seed)
