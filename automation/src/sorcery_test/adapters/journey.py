"""Record and repeat short journeys from a settled exploration turn."""

from __future__ import annotations

import argparse
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any, final

from typer import echo

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import CombatStartedError, Observations
from sorcery_test.adapters.play import Game
from sorcery_test.adapters.process import GameProcess, launch
from sorcery_test.adapters.recording import MOVES, Recording, digest, validate
from sorcery_test.adapters.scenario import PreparedGame, ScenarioSession
from sorcery_test.adapters.tools import run
from sorcery_test.adapters.variations import load_scenario
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import Trace


def _output() -> Path:
    return Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix")).resolve()


def _new() -> Recording:
    runs = _output() / "journeys"
    runs.mkdir(parents=True, exist_ok=True)
    return Recording(Path(tempfile.mkdtemp(dir=runs)))


def _environment(prepared: PreparedGame, seed: int) -> dict[str, str]:
    root = prepared.root
    (root / "checkpoints").mkdir()
    return prepared.environment | dict(
        SORCERY_EXPEDITION=str(root),
        SORCERY_TEST_SEED=str(seed),
        SORCERY_CHECKPOINT_BUILD=digest(root / "sorcery"),
    )


@final
@dataclass(frozen=True, slots=True)
class _Journey:
    run: Recording
    actions: tuple[str, ...]
    approach: tuple[str, ...] = ()
    source: Recording | None = None

    def execute(self, prepared: PreparedGame, reports: Observations) -> Path:
        env = _environment(prepared, reports.seed)
        env["SORCERY_HANDOFF"] = "1"
        expected = None
        if self.source:
            reports.reproduction = _command(self.source.directory)
            data = self.source.check(self.actions)
            self.source.restore(prepared.root, data)
            expected = self.source.read("result")
            reports.expect(
                "checkpoint",
                digest(self.source.directory / "checkpoint.json"),
                expected["checkpoint"],
            )
            reports.expect("actions", list(self.actions), _recorded_actions(expected))
            env["SORCERY_RESUME_CHECKPOINT"] = "1"
        elif "SORCERY_RESUME_CHECKPOINT" in os.environ:
            raise ValueError("Cannot record with inherited resume settings")
        with launch(
            prepared.root, reports.log, env, "--start-engine", "--go-to"
        ) as child:
            initial = reports.read(child, "HANDOFF")
            initial.pop("elapsed_ms")
            if self.source:
                reports.expect("checkpoint state", data["state"], initial)
            controls = Controls.connect(child, env, reports)
            game = Game(controls, initial)
            try:
                if not self.source:
                    for name in self.approach:
                        MOVES[name](game)
                    state = self._capture(controls, child)
                    shutil.copyfile(
                        prepared.root / "checkpoints/exploration.bin",
                        self.run.directory / "exploration.bin",
                    )
                    self.run.bind(env["SORCERY_CHECKPOINT_BUILD"], state, self.actions)
                    reports.reproduction = _command(self.run.directory)
                controls.capture("checkpoint")
                self._follow(game, controls, child, expected)
                controls.finish()
            except Exception:
                with suppress(OSError, JourneyError, subprocess.SubprocessError):
                    controls.capture("failure")
                raise
        return self.run.directory

    @staticmethod
    def _capture(controls: Controls, child: GameProcess) -> dict[str, Any]:
        # A blocked step displays a temporary Ouch message. Only retry an
        # explicit rejection; never queue F6 while a write is still pending.
        deadline = child.now() + 8
        while child.now() < deadline:
            controls.screen("ENGINE")
            offset = controls.key("checkpoint", "F6")
            if _captured(controls.reports.log, offset, child, deadline):
                return controls.reports.read(child, "CAPTURE", offset)
            child.pause(0.25)
        raise JourneyError("No settled exploration turn for checkpoint")

    def _follow(
        self,
        game: Game,
        controls: Controls,
        child: GameProcess,
        expected: dict[str, Any] | None,
    ) -> None:
        reports = controls.reports
        steps = []
        for index, name in enumerate(self.actions):
            controls.screen("ENGINE")
            offset = reports.log.stat().st_size
            try:
                MOVES[name](game)
                movement = reports.read(child, "MOVEMENT", offset)
                step: dict[str, object] = {"action": name, "movement": movement}
            except CombatStartedError:
                _capture_combat(controls, child)
                step = {"action": name, "screen": "COMBAT"}
            step["rolls"] = _rolls(reports.log, offset)
            if expected:
                reports.expect(f"turn {index + 1}", expected["steps"][index], step)
            steps.append(step)
            if step.get("screen") == "COMBAT":
                final = {
                    "screen": "COMBAT",
                    "unplayed": list(self.actions[index + 1 :]),
                }
                break
        else:
            final = self._capture(controls, child)
        if expected:
            reports.expect("final state", expected["final"], final)
        checkpoint = digest((self.source or self.run).directory / "checkpoint.json")
        self.run.save(
            "result.json",
            dict(checkpoint=checkpoint, pid=child.pid, steps=steps, final=final),
        )
        self.run.save("result.sha256", digest(self.run.directory / "result.json"))

    def start(self, seed: int) -> Path:
        if sys.platform != "linux":
            raise JourneyError("Replay requires private Linux Xvfb")
        scenario = load_scenario(self.run.directory / "resolved.json")
        folder = (self.source or self.run).directory
        reports = Observations(self.run.directory, scenario.name, seed)
        try:
            with ScenarioSession(_output(), scenario).prepare(
                automated=True
            ) as prepared:
                return self.execute(prepared, reports)
        except Exception as error:
            reports.failure("journey", "successful replay", str(error))
            error.add_note(f"Evidence: {self.run.directory}; checkpoint: {folder}")
            raise


def _capture_combat(controls: Controls, child: GameProcess) -> None:
    # The first combat frame can still be fading in. The encounter panel has
    # a white upper border in the private game's standard 1028 x 600 window.
    image = controls.reports.directory / "combat.png"
    deadline = child.now() + 8
    while child.now() < deadline:
        controls.screen("COMBAT")
        controls.capture("combat")
        peak = run(
            [
                "magick",
                image,
                "-crop",
                "740x12+144+16",
                "+repage",
                "-format",
                "%[fx:round(255*maxima)]",
                "info:",
            ],
            capture=True,
            timeout=5,
        )
        if int(peak) == 255:
            return
        child.pause(0.05)
    raise JourneyError("Timed out waiting for the combat panel to finish fading in")


def _rolls(log: Path, offset: int) -> list[int]:
    rolls = []
    with log.open("rb") as stream:
        stream.seek(offset)
        for line in stream:
            if line.startswith((b"FRAME COMBAT\n", b"MOVEMENT ")):
                break
            if line.startswith(b"ENCOUNTER_ROLL "):
                rolls.append(int(line.split()[1]))
    return rolls


def _recorded_actions(result: dict[str, Any]) -> list[str]:
    steps = result["steps"]
    actions = [step["action"] for step in steps]
    final = result["final"]
    combat = [i for i, step in enumerate(steps) if step.get("screen") == "COMBAT"]
    if final.get("screen") == "COMBAT":
        if combat != [len(steps) - 1] or not isinstance(final.get("unplayed"), list):
            raise ValueError("Invalid combat transition in recorded steps")
        actions.extend(final["unplayed"])
    elif combat:
        raise ValueError("Unexpected combat transition in recorded steps")
    return actions


def _command(folder: Path) -> str:
    return (
        "nix develop -c uv run --frozen python -m sorcery_test.adapters.journey "
        + shlex.quote(str(folder))
    )


def _captured(log: Path, offset: int, child: GameProcess, deadline: float) -> bool:
    with log.open("rb") as stream:
        stream.seek(offset)
        while child.now() < deadline:
            child.screen()
            position = stream.tell()
            line = stream.readline()
            if not line.endswith(b"\n"):
                stream.seek(position)
                child.pause(0.05)
            elif line.startswith(b"CAPTURE "):
                return True
            elif line.startswith(b"CHECKPOINT_REJECTED Capture requires"):
                return False
            elif line.startswith(b"CHECKPOINT_REJECTED "):
                raise JourneyError(line.decode(errors="replace"))
    raise JourneyError("Missing checkpoint response")


def record(
    source: str | Path,
    actions: tuple[str, ...],
    *,
    approach: tuple[str, ...] = (),
    seed: int = 12345,
) -> Path:
    """Play the approach, press F6, then record the requested turns."""
    validate(actions)
    validate(approach + actions)
    run = _new()
    (run.directory / "resolved.json").write_text(load_scenario(source).resolve())
    return _Journey(run, actions, approach).start(Trace.parse_seed(str(seed)))


def replay(directory: Path, actions: tuple[str, ...] | None = None) -> Path:
    """Run the checked recording in a new private process."""
    source = Recording(directory.resolve())
    data = source.check(actions)
    run = _new()
    shutil.copyfile(source.directory / "resolved.json", run.directory / "resolved.json")
    return _Journey(run, tuple(data["actions"]), source=source).start(
        data["state"]["seed"]
    )


def _progress(directory: Path, resume: bool) -> Path:
    progress = directory / "progress"
    saved = progress / "exploration.bin"
    if progress.is_symlink() or saved.is_symlink():
        raise ValueError("Replay progress cannot be a symbolic link")
    if resume and not saved.is_file():
        raise ValueError(
            "No saved progress for this recording; press F6 in the maze first"
        )
    progress.mkdir(exist_ok=True)
    return progress


def play(directory: Path, *, resume: bool = False) -> None:
    """Play the recorded turn or resume the last interactive F6 save."""
    source = Recording(directory.resolve())
    data = source.check(None)
    scenario = load_scenario(source.directory / "resolved.json")
    with ScenarioSession(_output(), scenario).prepare(automated=False) as prepared:
        env = _environment(prepared, data["state"]["seed"])
        source.restore(prepared.root, data)
        progress = _progress(source.directory, resume)
        checkpoints = prepared.root / "checkpoints"
        checkpoints.rename(prepared.root / "recording")
        checkpoints.symlink_to(progress, target_is_directory=True)
        env["SORCERY_RESUME_CHECKPOINT"] = "1" if resume else "original"
        echo(f"F6 saves progress in {progress}.")
        echo(f"Resume with: {_command(source.directory)} resume")
        subprocess.run(
            [prepared.root / "sorcery", "--start-engine", "--go-to"],
            cwd=prepared.root,
            env=os.environ | env,
            check=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Play a trusted local journey")
    parser.add_argument("directory", type=Path)
    parser.add_argument("mode", nargs="?", choices=["resume"])
    args = parser.parse_args()
    try:
        play(args.directory, resume=args.mode == "resume")
    except (OSError, ValueError, JourneyError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
