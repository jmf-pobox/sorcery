from __future__ import annotations

import os
import shutil
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from sorcery_test.domain.session import JourneyError


@dataclass(frozen=True, slots=True)
class GameProcess:
    _child: subprocess.Popen[bytes]
    _log: Path

    def screen(self) -> str:
        status = self._child.poll()
        if status is not None:
            raise JourneyError(f"Game exited with status {status}; see {self._log}")
        for line in reversed(self._log.read_text(errors="replace").splitlines()):
            if line.startswith("FRAME "):
                return line.removeprefix("FRAME ")
        return "START"

    def now(self) -> float:
        return time.monotonic()

    def pause(self, seconds: float) -> None:
        time.sleep(seconds)

    def finish(self) -> None:
        status = self._child.wait(timeout=20)
        if status:
            raise JourneyError(f"Game exited with status {status}; see {self._log}")


@contextmanager
def isolated_game(out: Path) -> Iterator[Path]:
    dist = out.resolve() / "dist"
    with TemporaryDirectory(prefix="sorcery-") as directory:
        root = Path(directory)
        shutil.copy2(dist / "sorcery", root / "sorcery")
        for name in ("cfg", "dat"):
            shutil.copytree(name, root / name)
        for name in ("doc", "gfx", "sfx", "vfx"):
            (root / name).symlink_to(dist / name, target_is_directory=True)
        for name in ("characters", "states"):
            (root / "sav" / name).mkdir(parents=True)
        yield root


@contextmanager
def launch(root: Path, log: Path, environment: dict[str, str], *args: str) -> Iterator[GameProcess]:
    with log.open("ab") as output:
        output.write(b"FRAME START\n")
        output.flush()
        child = subprocess.Popen(
            [root / "sorcery", *args],
            cwd=root,
            env=os.environ | environment,
            stdout=output,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
        try:
            yield GameProcess(child, log)
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)
