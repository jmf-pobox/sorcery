"""Bind a trusted local F6 checkpoint to its executable and recorded turns."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, final

from sorcery_test.adapters.play import Game
from sorcery_test.domain.trace import Trace

MOVES = {
    "turn_right": Game.turn_right,
    "turn_left": Game.turn_left,
    "turn_around": Game.turn_around,
    "walk_forward": Game.walk_forward,
    "walk_backward": Game.walk_backward,
}


def validate(actions: tuple[str, ...]) -> None:
    """Check the entire route before any player input."""
    if not actions or any(name not in MOVES for name in actions):
        raise ValueError(f"Invalid exploration actions: {actions}")


def digest(path: Path) -> str:
    """Identify the exact bytes used for this run."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@final
@dataclass(frozen=True, slots=True)
class Recording:
    """Keep the original checkpoint separate from every subsequent launch."""

    directory: Path

    def save(self, name: str, data: object) -> None:
        """Write each piece of evidence once."""
        with (self.directory / name).open("x") as stream:
            json.dump(data, stream, indent=2)

    def bind(self, build: str, state: dict[str, Any], actions: tuple[str, ...]) -> None:
        """Retain a playable starting turn even if the next action fails."""
        self.save(
            "checkpoint.json",
            {
                "version": 1,
                "build": build,
                "state": state,
                "actions": actions,
                "checkpoint": digest(self.directory / "exploration.bin"),
                "scenario": digest(self.directory / "resolved.json"),
            },
        )
        self.save("checkpoint.sha256", digest(self.directory / "checkpoint.json"))

    def read(self, name: str) -> dict[str, Any]:
        """Reject edited or mixed recording files before starting the game."""
        path = self.directory / f"{name}.json"
        if digest(path) != json.loads(path.with_suffix(".sha256").read_bytes()):
            raise ValueError(f"Changed {name} recording")
        data = json.loads(path.read_bytes())
        if not isinstance(data, dict):
            raise ValueError(f"Invalid {name} recording")
        return data

    def check(self, actions: tuple[str, ...] | None) -> dict[str, Any]:
        """Check the recorded route, seed and scenario before staging."""
        data = self.read("checkpoint")
        if (
            data["version"] != 1
            or digest(self.directory / "resolved.json") != data["scenario"]
        ):
            raise ValueError("Incompatible scenario or recording version")
        recorded = tuple(data["actions"])
        validate(recorded)
        if actions is not None and actions != recorded:
            raise ValueError("Requested actions differ from recorded actions")
        Trace.parse_seed(str(data["state"]["seed"]))
        return data

    def restore(self, root: Path, data: dict[str, Any]) -> None:
        """Verify and stage a copy so even manual F6 cannot change the source."""
        build = digest(root / "sorcery")
        if build != data["build"]:
            raise ValueError("Different Sorcery build")
        payload = (self.directory / "exploration.bin").read_bytes()
        header = f"SORCERY-EXPLORATION-2 {build} {data['state']['seed']}\n"
        if hashlib.sha256(payload).hexdigest() != data[
            "checkpoint"
        ] or not payload.startswith(header.encode()):
            raise ValueError("Mismatched checkpoint")
        (root / "checkpoints/exploration.bin").write_bytes(payload)
