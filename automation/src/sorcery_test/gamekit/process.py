"""Own a child process and read its line-oriented frame trace."""

from __future__ import annotations

import os
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Self, final

from sorcery_test.gamekit import JourneyError


@final
class GameProcess:
    """Observe a running game and its frame log."""

    _child: subprocess.Popen[bytes]
    _log: Path

    def __new__(cls, child: subprocess.Popen[bytes], log: Path) -> Self:
        """Pair a child with its frame log for the lifetime of the launch."""
        self = super().__new__(cls)
        self._child = child
        self._log = log
        return self

    @property
    def pid(self) -> int:
        """Return the game process ID for cleanup checks."""
        return self._child.pid

    def screen(self) -> str:
        """Return the latest frame or raise JourneyError if the game exited."""
        status = self._child.poll()
        if status is not None:
            raise JourneyError(f"Game exited with status {status}; see {self._log}")
        for line in reversed(self._log.read_text(errors="replace").splitlines()):
            if line.startswith("FRAME "):
                return line.removeprefix("FRAME ")
        return "START"

    @staticmethod
    def now() -> float:
        """Return the monotonic clock reading in seconds."""
        return time.monotonic()

    @staticmethod
    def pause(seconds: float) -> None:
        """Allow the game to run for the requested interval."""
        time.sleep(seconds)

    def stop(self) -> None:
        """Ask the owned game to terminate and wait for the normal exit."""
        if self._child.poll() is None:
            self._child.terminate()
        self.finish()

    def finish(self) -> None:
        """Wait for normal exit, raising JourneyError for a failed shutdown."""
        status = self._child.wait(timeout=20)
        if status:
            raise JourneyError(f"Game exited with status {status}; see {self._log}")


@contextmanager
def launch(
    executable: Path, log: Path, environment: dict[str, str], *args: str
) -> Iterator[GameProcess]:
    """Start the game and reap it even if the scenario fails or is cancelled."""
    with log.open("ab") as output:
        output.write(b"FRAME START\n")
        output.flush()
        child = subprocess.Popen(
            [executable, *args],
            cwd=executable.parent,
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
