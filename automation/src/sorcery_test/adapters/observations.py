"""Keep the input sequence and the first divergent player observation together."""

from __future__ import annotations

import json
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Any, final

from sorcery_test.adapters.process import GameProcess
from sorcery_test.domain.session import JourneyError


class CombatStartedError(JourneyError):
    """The game displayed combat before completing the exploration action."""


@final
@dataclass(slots=True)
class Observations:
    """Track one disposable run using reports from the running game."""

    directory: Path
    scenario: str
    seed: int
    _revision: str = "unknown"
    _index: int = 0
    _action: str = "start"
    reproduction: str = ""

    @property
    def log(self) -> Path:
        """Return the combined game output and screen trace."""
        return self.directory / "game.log"

    def begin(self, action: str, *inputs: str) -> int:
        """Record the action before sending input and ignore older observations."""
        self._action = action
        self._index += 1
        record = {"index": self._index, "action": action, "input": inputs}
        with (self.directory / "actions.jsonl").open("a") as stream:
            stream.write(json.dumps(record) + "\n")
        return self.log.stat().st_size

    def read(self, game: GameProcess, tag: str, offset: int = 0) -> dict[str, Any]:
        """Wait for a complete report emitted after the corresponding input."""
        # Instrumented startup includes asset loading and the splash screen.
        deadline = game.now() + (30 if tag == "HANDOFF" else 8)
        while game.now() < deadline:
            game.screen()
            payload = self._payload(tag, offset)
            if payload is not None:
                return self._decode(tag, payload)
            game.pause(0.05)
        raise JourneyError(f"Missing {tag} on {game.screen()} after {self._action}")

    def _payload(self, tag: str, offset: int) -> bytes | None:
        # The engine emits MOVEMENT only after a fight ends. Accept the first
        # complete event for this input, never a frame from an earlier action.
        events = _events(tag)
        with self.log.open("rb") as stream:
            stream.seek(offset)
            for line in stream:
                if line.startswith(events) and line.endswith(b"\n"):
                    return line.removeprefix(events[0])
        return None

    def _decode(self, tag: str, payload: bytes) -> dict[str, Any]:
        if payload == b"FRAME COMBAT\n":
            raise CombatStartedError(f"Combat started after {self._action}")
        data = json.loads(payload)
        if not isinstance(data, dict):
            raise JourneyError(f"Invalid {tag} report")
        if tag == "HANDOFF":
            self._revision = data["revision"]
            self.expect("seed", self.seed, data["seed"])
            (self.directory / "initial.json").write_bytes(payload)
        return data

    def expect(self, field: str, expected: object, observed: object) -> None:
        """Compare exact values and retain the earliest failing field."""
        if type(expected) is type(observed) and expected == observed:
            return
        self.failure(field, expected, observed)
        raise AssertionError(
            f"{self.scenario} action {self._index} {self._action}: {field} "
            f"expected {expected!r}, observed {observed!r}; see {self.directory}"
        )

    def failure(self, field: str, expected: object, observed: object) -> None:
        """Save a reproducible first failure, including errors before handoff."""
        path = self.directory / "failure.json"
        if path.exists():
            return
        report = {
            "scenario": self.scenario,
            "seed": self.seed,
            "revision": self._revision,
            "action": self._action,
            "index": self._index,
            "field": field,
            "expected": expected,
            "observed": observed,
            "log": str(self.log),
            "actions": str(self.directory / "actions.jsonl"),
            "snapshot": str(self.directory / "resolved.json"),
            "launch": self.reproduction
            or f"SORCERY_TEST_SEED={self.seed} nix run .#scenario -- "
            + shlex.quote(str(self.directory / "resolved.json")),
            "screenshot": str(self.directory / "failure.png"),
        }
        path.write_text(json.dumps(report, indent=2, default=str) + "\n")


def _events(tag: str) -> tuple[bytes, ...]:
    prefix = tag.encode() + b" "
    return (prefix, b"FRAME COMBAT\n") if tag == "MOVEMENT" else (prefix,)
