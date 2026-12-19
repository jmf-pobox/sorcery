from __future__ import annotations

import json
import platform
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile

from sorcery_test.adapters import saves
from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.process import isolated_game, launch
from sorcery_test.adapters.tools import git, run
from sorcery_test.application.journeys import journey
from sorcery_test.application.session import Session
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import Trace


def startup(out: Path) -> None:
    log = out / "smoke.log"
    log.write_text("")
    with isolated_game(out) as root, private_display(root) as env, launch(root, log, env) as game:
        Session(game).expect("MAINMENU")
    print("Sorcery presented MAINMENU")


@dataclass(slots=True)
class Recording:
    _trace: Trace
    _path: Path
    _index: int = 0
    _action: str = "startup"

    def step(self, line: str) -> None:
        self._action = line
        self._trace.check(self._index, line)
        with self._path.open("a") as stream:
            print(line, file=stream)
        self._index += 1

    def complete(self) -> None:
        self._trace.complete(self._index)

    def failure(self, error: BaseException, replaying: bool) -> None:
        out = self._path.parent
        if not replaying:
            (out / "last-failure.replay").write_bytes(self._path.read_bytes())
        report = dict(
            revision=git("rev-parse", "HEAD"),
            platform=platform.platform(),
            seed=self._trace.seed,
            scenario=self._trace.mode,
            action=self._action,
            index=self._index,
            error=str(error),
            replay=str(self._path),
            log=str(out / "smoke.log"),
        )
        (out / "failure.json").write_text(json.dumps(report, indent=2))
        print(f"Replay with: nix run .#replay -- {self._path}")


@dataclass(slots=True)
class Desktop:
    _root: Path
    _out: Path
    _env: dict[str, str]
    _record: Recording
    _session: Session = field(init=False)
    _windows: dict[str, str] = field(default_factory=dict, init=False)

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
        self._record.step(" ".join(("launch", *args)))
        with launch(self._root, self._out / "smoke.log", self._env, *args) as game:
            self._session = Session(game)
            self._windows = {"GAME": self._find("Sorcery")}
            try:
                self.send("windowfocus GAME")
                self.send("mousemove 0 0")
                self.expect("ENGINE:dialog" if "--start-engine" in args else "MAINMENU")
                yield
                game.finish()
            except BaseException:
                with suppress(OSError, JourneyError, subprocess.SubprocessError, ValueError):
                    self.capture("failure")
                raise

    def send(self, event: str) -> None:
        self._record.step("input " + event)
        self._tool("xdotool", *(self._windows.get(word, word) for word in event.split()))

    def expect(self, screen: str) -> None:
        self._record.step("expect " + screen)
        self._session.expect(screen)

    def pause(self, seconds: float) -> None:
        time.sleep(seconds)

    def capture(self, name: str) -> None:
        image = self._out / f"{name}.png"
        self._tool("magick", "import", "-window", self._windows["GAME"], image)
        if int(self._tool("magick", "identify", "-format", "%k", image)) <= 100:
            raise JourneyError(f"Too few colors in {image}")

    def saved(self, path: str) -> None:
        if not (self._root / "sav" / path).stat().st_size:
            raise JourneyError(f"Empty save {path}")

    def roster(self, stage: str) -> None:
        saves.roster(self._root, stage)

    def disable_trap(self) -> None:
        saves.disable_trap(self._root)

    def compass(self) -> bytes:
        image = self._tool("magick", "import", "-window", self._windows["GAME"], "png:-")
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
        self.send("key grave")
        name = "Sorcery Developer Console"
        self._windows["CONSOLE"] = self._find(name)
        self.send(
            "windowfocus CONSOLE mousemove --window CONSOLE 68 36 sleep 0.3 click 1 mousemove 0 0"
        )
        self.pause(0.5)
        images = []
        for state in ("profiler", "paused", "resumed"):
            if state != "profiler":
                self.send("mousemove --window CONSOLE 25 59 sleep 0.3 click 1 mousemove 0 0")
                self.pause(0.4)
            image = self._out / f"{state}.png"
            self._tool("magick", "import", "-window", self._windows["CONSOLE"], image)
            images.append(
                self._tool(
                    "magick", image, "-crop", "280x21+5+49", "+repage", "-depth", "8", "gray:-"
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
    with NamedTemporaryFile(
        dir=out, prefix=trace.mode + "-", suffix=".replay", mode="w", delete=False
    ) as file:
        print("sorcery-v1", trace.mode, trace.seed, file=file)
    record = Recording(trace, Path(file.name))
    print(f"Recording {trace.mode} with seed {trace.seed}: {file.name}", flush=True)
    (out / "smoke.log").write_text("")
    try:
        with isolated_game(out) as root, private_display(root) as env:
            if "DISPLAY" not in env:
                raise JourneyError("Interactive tests require private Xvfb")
            env["SORCERY_TEST_SEED"] = str(trace.seed)
            journey(Desktop(root, out, env, record), trace.mode == "gameplay")
            record.complete()
    except BaseException as error:
        record.failure(error, replaying)
        raise
    print(f"Passed {trace.mode}. Screenshots and screen trace: {out}")
