"""Drive private game windows and retain evidence for failed scenarios."""

from __future__ import annotations

import json
import platform
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Self, final

from typer import echo

from sorcery_test.adapters import saves
from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.process import isolated_game, launch
from sorcery_test.adapters.tools import git, run
from sorcery_test.application.journeys import Journey
from sorcery_test.application.session import Session
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import ReplayCursor, Trace


def startup(out: Path) -> None:
    """Require a stable main menu without sending any desktop input."""
    log = out / "smoke.log"
    log.write_text("")
    with (
        isolated_game(out) as root,
        private_display(root) as env,
        launch(root, log, env) as game,
    ):
        Session(game).expect("MAINMENU")
    echo("Sorcery presented MAINMENU")


@final
class Recording:
    """Check each action against the supplied trace before recording it."""

    _trace: Trace
    _path: Path
    _cursor: ReplayCursor
    _action: str

    def __new__(cls, trace: Trace, path: Path) -> Self:
        """Start recording at the first step of the supplied scenario."""
        self = super().__new__(cls)
        self._trace = trace
        self._path = path
        self._cursor = ReplayCursor(trace)
        self._action = "startup"
        return self

    def step(self, line: str) -> None:
        """Append an action or raise JourneyError before sending a divergent one."""
        self._action = line
        self._cursor.accept(line)
        with self._path.open("a") as stream:
            stream.write(f"{line}\n")

    def complete(self) -> None:
        """Raise JourneyError if the recording still has unhandled actions."""
        self._cursor.complete()

    def failure(self, error: BaseException, replaying: bool) -> None:
        """Save failure details and preserve the original replay during a retry."""
        out = self._path.parent
        if not replaying:
            (out / "last-failure.replay").write_bytes(self._path.read_bytes())
        report = dict(
            revision=git("rev-parse", "HEAD"),
            platform=platform.platform(),
            seed=self._trace.seed,
            scenario=self._trace.mode,
            action=self._action,
            index=self._cursor.index,
            error=str(error),
            replay=str(self._path),
            log=str(out / "smoke.log"),
        )
        (out / "failure.json").write_text(json.dumps(report, indent=2))
        echo(f"Replay with: nix run .#replay -- {self._path}", err=True)


@final
class Desktop:
    """Control a disposable game on the private X11 display."""

    _root: Path
    _out: Path
    _env: dict[str, str]
    _record: Recording
    _session: Session | None  # The process exists only inside start().
    _windows: dict[str, str]

    def __new__(
        cls, root: Path, out: Path, env: dict[str, str], record: Recording
    ) -> Self:
        """Require a private display before accepting any interactive actions."""
        if not env.get("DISPLAY"):
            raise JourneyError("Interactive tests require private Xvfb")
        self = super().__new__(cls)
        self._root = root
        self._out = out
        self._env = env.copy()
        self._record = record
        self._session = None
        self._windows = {}
        return self

    def _tool(self, *args: str | Path) -> bytes:
        return run(args, capture=True, env=self._env, timeout=20)

    def _find(self, name: str) -> str:
        result = self._tool(
            "xdotool", "search", "--onlyvisible", "--sync", "--name", f"^{name}$"
        ).strip()
        if not result.isdigit():
            raise JourneyError(f"Expected one visible {name} window")
        return result.decode()

    @contextmanager
    def start(self, *args: str) -> Iterator[None]:
        """Focus the game and capture a screenshot if the scenario fails."""
        self._record.step(" ".join(("launch", *args)))
        with launch(self._root, self._out / "smoke.log", self._env, *args) as game:
            self._windows = {"GAME": self._find("Sorcery")}
            self._session = Session(game)
            try:
                self.send("windowfocus GAME")
                self.send("mousemove 0 0")
                self.expect("ENGINE:dialog" if "--start-engine" in args else "MAINMENU")
                yield
                game.finish()
            except BaseException:
                with suppress(
                    OSError, JourneyError, subprocess.SubprocessError, ValueError
                ):
                    self.capture("failure")
                raise
            finally:
                self._session = None
                self._windows.clear()

    def send(self, event: str) -> None:
        """Check and send one scripted input on the private display."""
        self._record.step("input " + event)
        self._tool(
            "xdotool", *(self._windows.get(word, word) for word in event.split())
        )

    def expect(self, screen: str) -> None:
        """Require the active game to present a stable screen."""
        if self._session is None:
            raise JourneyError("No game is running")
        self._record.step("expect " + screen)
        self._session.expect(screen)

    def pause(self, seconds: float) -> None:
        """Wait for animation or queued messages to finish."""
        time.sleep(seconds)

    def capture(self, name: str) -> None:
        """Save the game window and raise JourneyError for a blank image."""
        image = self._out / f"{name}.png"
        self._tool("magick", "import", "-window", self._windows["GAME"], image)
        if int(self._tool("magick", "identify", "-format", "%k", image)) <= 100:
            raise JourneyError(f"Too few colors in {image}")

    def saved(self, path: str) -> None:
        """Require a nonempty file in the session's save directory."""
        if not (self._root / "sav" / path).stat().st_size:
            raise JourneyError(f"Empty save {path}")

    def roster(self, stage: str) -> None:
        """Check the saved roster at the named point in the journey."""
        saves.roster(self._root, stage)

    def disable_trap(self) -> None:
        """Prepare a safe chest in the disposable data directory."""
        saves.disable_trap(self._root)

    def compass(self) -> bytes:
        """Return a monochrome snapshot of the compass arrow."""
        image = self._tool(
            "magick", "import", "-window", self._windows["GAME"], "png:-"
        )
        return run(
            [
                "magick",
                "png:-",
                "-crop",
                "68x68+920+38",
                "+repage",
                "-colorspace",
                "gray",
                "-threshold",
                "35%",
                "-depth",
                "8",
                "gray:-",
            ],
            capture=True,
            data=image,
        )

    def console(self) -> None:
        """Check that the profiler can pause, resume and close."""
        self.send("key grave")
        name = "Sorcery Developer Console"
        self._windows["CONSOLE"] = self._find(name)
        self.send(
            "windowfocus CONSOLE mousemove --window CONSOLE 68 36 "
            "sleep 0.3 click 1 mousemove 0 0"
        )
        self.pause(0.5)
        images = []
        for state in ("profiler", "paused", "resumed"):
            if state != "profiler":
                self.send(
                    "mousemove --window CONSOLE 25 59 sleep 0.3 click 1 mousemove 0 0"
                )
                self.pause(0.4)
            image = self._out / f"{state}.png"
            self._tool("magick", "import", "-window", self._windows["CONSOLE"], image)
            images.append(
                self._tool(
                    "magick",
                    image,
                    "-crop",
                    "280x21+5+49",
                    "+repage",
                    "-depth",
                    "8",
                    "gray:-",
                )
            )
        if images[0] == images[1] or images[0] != images[2]:
            raise JourneyError("Profiler did not pause and resume")
        self.send("windowfocus GAME key grave")
        self.pause(0.5)
        self._record.step(f"input search --onlyvisible --name ^{name}$")
        try:
            self._tool("xdotool", "search", "--onlyvisible", "--name", f"^{name}$")
        except subprocess.CalledProcessError as error:
            if error.returncode != 1:
                raise
        else:
            raise JourneyError("Developer console stayed open")
        self.send("windowfocus GAME")


def exercise(out: Path, trace: Trace, replaying: bool = False) -> None:
    """Run an isolated journey, retaining its recording and failure details."""
    with NamedTemporaryFile(
        dir=out, prefix=trace.mode + "-", suffix=".replay", mode="w", delete=False
    ) as file:
        file.write(f"sorcery-v1 {trace.mode} {trace.seed}\n")
    record = Recording(trace, Path(file.name))
    echo(f"Recording {trace.mode} with seed {trace.seed}: {file.name}")
    (out / "smoke.log").write_text("")
    try:
        with isolated_game(out) as root, private_display(root) as env:
            env["SORCERY_TEST_SEED"] = str(trace.seed)
            desktop = Desktop(root, out, env, record)
            Journey(desktop).run(full=trace.mode == "gameplay")
            record.complete()
    except BaseException as error:
        record.failure(error, replaying)
        raise
    echo(f"Passed {trace.mode}. Screenshots and screen trace: {out}")
