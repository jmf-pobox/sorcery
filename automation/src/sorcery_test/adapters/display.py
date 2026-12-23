"""Provide a private Linux display or native macOS startup environment."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sorcery_test.gamekit.display import xvfb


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
    with xvfb(root, "2800x1000x24") as display:
        yield common | {
            "DISPLAY": display,
            "SDL_VIDEODRIVER": "x11",
            "__GLX_VENDOR_LIBRARY_NAME": "mesa",
            "LIBGL_ALWAYS_SOFTWARE": "1",
        }
