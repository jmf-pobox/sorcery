"""Launch interactive expeditions and automated game journeys."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

from typer import echo

from sorcery_test.adapters import game
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.variations import load_scenario
from sorcery_test.domain.config import Command, Settings
from sorcery_test.domain.trace import Trace
from sorcery_test.domain.variation import Placement, Scenario


def run_game(config: Settings, target: Command, trace: Trace, out: Path) -> None:
    """Launch a startup check or drive the requested private game sessions."""
    if config.darwin or target == Command.STARTUP:
        game.startup(out)
        return
    runs = config.repetitions if target == Command.STRESS else 1
    for i in range(runs):
        echo(f"Game launch {i + 1}/{runs}")
        game.exercise(out, trace, target == Command.REPLAY)


def _checkpoint_environment(
    out: Path, root: Path, args: tuple[str, ...], directory: Path | None = None
) -> dict[str, str]:
    """Expose one local checkpoint directory and identify the staged executable."""
    directory = (directory or out / "level-seven").resolve()
    if "SORCERY_TEST_SESSION" in os.environ:
        # Automated launches must never replace the player's development checkpoint.
        directory = Path(
            os.environ.get("SORCERY_TEST_CHECKPOINT_DIR", root / "test-output")
        ).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    (root / "checkpoints").symlink_to(directory, target_is_directory=True)
    with (root / "sorcery").open("rb") as binary:
        identity = hashlib.file_digest(binary, "sha256").hexdigest()
    env = dict(
        os.environ, SORCERY_EXPEDITION=str(root), SORCERY_CHECKPOINT_BUILD=identity
    )
    env.pop("SORCERY_RESUME_CHECKPOINT", None)
    if args:
        env["SORCERY_RESUME_CHECKPOINT"] = "1"
    return env


def _play_level_seven(out: Path, args: tuple[str, ...]) -> None:
    """Start fresh or resume a trusted local exploration checkpoint."""
    if args not in ((), ("resume",)):
        raise ValueError("Expected level-seven or level-seven resume")
    _play(out, args, None, None)


def play_scenario(out: Path, target: Command, args: tuple[str, ...]) -> None:
    """Resolve a named variation and retain a standalone replayable copy."""
    if target == Command.LEVEL_SEVEN:
        _play_level_seven(out, args)
        return
    if len(args) not in (1, 2) or args[1:] not in ((), ("resolve",), ("resume",)):
        raise ValueError("Expected scenario NAME_OR_FILE [resolve|resume]")
    scenario = load_scenario(_source(args[0]))
    directory = _retain(out, scenario)
    if args[1:] != ("resolve",):
        _play(out, args[1:], scenario, directory)


def _source(name: str) -> Path:
    source = Path(name)
    if not source.suffix and source.name == name:
        source = Path("scenarios") / f"{source.name}.json"
    return source


def _retain(out: Path, scenario: Scenario) -> Path:
    snapshot = scenario.resolve()
    directory = out / "scenarios" / hashlib.sha256(snapshot.encode()).hexdigest()
    directory.mkdir(parents=True, exist_ok=True)
    resolved = directory / "resolved.json"
    if not resolved.exists():
        with resolved.open("x") as file:
            file.write(snapshot)
    elif resolved.read_text() != snapshot:
        raise ValueError(f"Conflicting snapshot: {resolved}")
    echo(json.dumps(scenario.changes, sort_keys=True))
    echo(f"Resolved: {resolved}")
    return directory


def _play(
    out: Path, args: tuple[str, ...], scenario: Scenario | None, directory: Path | None
) -> None:
    session = ScenarioSession(
        out, scenario or Path("tests/fixtures/experienced-six.json")
    )
    with session.prepare(automated=False) as prepared:
        root = prepared.root
        if scenario is None:
            session.place(root, Placement())
        env = _checkpoint_environment(out, root, args, directory)
        subprocess.run(
            [root / "sorcery", "--start-engine", "--go-to"],
            cwd=root,
            env=env | prepared.environment,
            check=True,
        )
