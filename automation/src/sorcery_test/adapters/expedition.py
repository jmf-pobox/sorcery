"""Launch interactive expeditions and automated game journeys."""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from pathlib import Path

from typer import echo

from sorcery_test.adapters import game
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.domain.config import Command, Settings
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import Trace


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
    out: Path, root: Path, args: tuple[str, ...]
) -> dict[str, str]:
    """Expose one local checkpoint directory and identify the staged executable."""
    directory = (out / "level-seven").resolve()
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


def play_level_seven(out: Path, args: tuple[str, ...]) -> None:
    """Start fresh or resume a trusted local exploration checkpoint."""
    if args not in ((), ("resume",)):
        raise ValueError("Expected level-seven or level-seven resume")
    session = ScenarioSession(out, Path("tests/fixtures/experienced-six.json"))
    with session.prepare(automated=False) as prepared:
        root = prepared.root
        config = root / "cfg/config.ini"
        text = config.read_text()
        for key, value in (("depth", -7), ("x", 10), ("y", 7), ("dir", 1)):
            text, count = re.subn(
                rf"(?m)^quick_start_{key}\s*=.*$", f"quick_start_{key} = {value}", text
            )
            if count != 1:
                raise JourneyError(f"Expected one quick_start_{key} setting")
        config.write_text(text)
        env = _checkpoint_environment(out, root, args)
        echo("F6 saves a checkpoint. Resume with: nix run .#level-seven -- resume")
        subprocess.run(
            [root / "sorcery", "--start-engine", "--go-to"],
            cwd=root,
            env=env | prepared.environment,
            check=True,
        )
