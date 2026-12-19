"""Select the operations and gameplay scenario for a test run."""

from __future__ import annotations

from sorcery_test.domain.config import Command
from sorcery_test.domain.trace import Trace


def operations(target: Command) -> list[Command]:
    """Expand full verification into its ordered checks."""
    if target == Command.ALL:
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
    return [target]


def scenario_trace(target: Command, seed: int) -> Trace:
    """Select a smoke or gameplay recording with the requested seed."""
    full = target in (Command.COVERAGE, Command.GAMEPLAY, Command.VISUAL)
    return Trace("gameplay" if full else "smoke", seed)
