"""Provide a private Linux display or native macOS startup environment."""

from __future__ import annotations

import os
import select
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sorcery_test.domain.session import JourneyError


@contextmanager
def private_display(root: Path) -> Iterator[dict[str, str]]:
    """Yield session settings and stop the display server on exit.

    Raises:
        JourneyError: Xvfb did not allocate a display before the deadline.
    """
    common = {"SDL_AUDIODRIVER": "dummy", "SORCERY_TEST_SESSION": "1"}
    if sys.platform == "darwin":
        yield common | {"NSUnbufferedIO": "YES"}
        return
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
                "2800x1000x24",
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
            yield common | {
                "DISPLAY": f":{number.decode()}",
                "SDL_VIDEODRIVER": "x11",
                "__GLX_VENDOR_LIBRARY_NAME": "mesa",
                "LIBGL_ALWAYS_SOFTWARE": "1",
            }
        finally:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
