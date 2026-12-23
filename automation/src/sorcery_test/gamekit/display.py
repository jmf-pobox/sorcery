"""Allocate an isolated X server for a graphical test."""

from __future__ import annotations

import os
import select
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sorcery_test.gamekit import JourneyError


@contextmanager
def xvfb(root: Path, geometry: str) -> Iterator[str]:
    """Yield a display name and stop the display server on exit.

    Raises:
        JourneyError: Xvfb did not allocate a display before the deadline.
    """
    # Xvfb picks an unused display and writes its number only once the server is ready.
    reader, writer = os.pipe()
    with os.fdopen(reader, "rb") as pipe, os.fdopen(writer, "wb") as signal:
        child = subprocess.Popen(
            [
                "Xvfb",
                "-displayfd",
                str(writer),
                "-nolisten",
                "tcp",
                "-screen",
                "0",
                geometry,
            ],
            cwd=root,
            pass_fds=(writer,),
            stderr=subprocess.DEVNULL,
        )
        signal.close()
        try:
            if not select.select([pipe], [], [], 15)[0]:
                raise JourneyError("Xvfb did not start within 15 seconds")
            number = pipe.read(32).strip()
            if not number.isdigit():
                raise JourneyError("Xvfb did not allocate a private display")
            yield f":{number.decode()}"
        finally:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
