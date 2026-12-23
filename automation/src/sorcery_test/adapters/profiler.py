"""Wait for both profiler controls to reflect a single click."""

from __future__ import annotations

import time
from pathlib import Path

from sorcery_test.adapters.tools import run
from sorcery_test.domain.session import JourneyError


def _capture(image: Path, window: str, env: dict[str, str]) -> bytes:
    run(["magick", "import", "-window", window, image], env=env, timeout=2)
    return run(
        ["magick", image, "-crop", "280x21+5+49", "+repage", "-depth", "8", "gray:-"],
        capture=True,
        env=env,
        timeout=2,
    )


def _ready(pixels: bytes, paused: bool) -> bool:
    # In the existing 280x21 crop, Resume extends past Pause. Both buttons
    # end before Reset Statistics. The Log filter spans that gap instead.
    row = pixels[4 * 280 : 5 * 280]
    if len(pixels) != 280 * 21 or row[54] or not row[64]:
        return False
    # ImGui draws the button before handling its click, then draws the new
    # status. Only Recording reaches the rightmost columns of the crop.
    return (bool(row[47]), _recording(pixels)) == (paused, not paused)


def _recording(pixels: bytes) -> bool:
    return any(any(pixels[y * 280 + 236 : (y + 1) * 280]) for y in range(21))


def wait(
    image: Path,
    window: str,
    env: dict[str, str],
    *,
    paused: bool = False,
    expected: bytes | None = None,
) -> bytes:
    """Retain the last full screenshot and require two matching control rows."""
    deadline = time.monotonic() + 4
    previous = None
    while time.monotonic() < deadline:
        crop = _capture(image, window, env)
        if crop == previous and (expected is None or crop == expected):
            return crop
        previous = crop if _ready(crop, paused) else None
        time.sleep(0.1)
    raise JourneyError(f"Profiler did not settle: {image}")
