from __future__ import annotations

from sorcery_test.domain.config import Command
from sorcery_test.domain.trace import Trace


def operations(target: Command) -> tuple[Command, ...]:
    if target == Command.ALL:
        return (
            Command.AUTOMATION,
            Command.ARCHITECTURE,
            Command.VERIFY,
            Command.PROPERTIES,
            Command.COVERAGE,
            Command.COMPARE,
            Command.SANITIZE,
            Command.STRESS,
        )
    return (target,)


def scenario_trace(target: Command, seed: int) -> Trace:
    full = target in (Command.COVERAGE, Command.GAMEPLAY, Command.VISUAL)
    return Trace("gameplay" if full else "smoke", seed)
