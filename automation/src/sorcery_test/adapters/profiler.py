"""Wait for both profiler controls to reflect a single click."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

from sorcery_test.adapters.tools import run
from sorcery_test.domain.session import JourneyError


def _capture(image: Path, window: str, env: dict[str, str], deadline: float) -> bytes:
    run(
        ["magick", "import", "-window", window, image],
        env=env,
        timeout=max(0, deadline - time.monotonic()),
    )
    return run(
        ["magick", image, "-crop", "280x21+5+49", "+repage", "-depth", "8", "gray:-"],
        capture=True,
        env=env,
        timeout=max(0, deadline - time.monotonic()),
    )


def _controls(pixels: bytes) -> str:
    # In the existing 280x21 crop, Resume extends past Pause. Both buttons
    # end before Reset Statistics. The Log filter spans that gap instead.
    row = pixels[4 * 280 : 5 * 280]
    if len(pixels) != 280 * 21 or row[54] or not row[64]:
        return "tab not visible"
    # ImGui draws the button before handling its click, then draws the new
    # status. Only Recording reaches the rightmost columns of the crop.
    button = "Resume" if row[47] else "Pause"
    status = "Recording" if _recording(pixels) else "Paused"
    return f"{button} / {status}"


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
    """Save each full PNG and wait for two identical crops with matching labels."""
    deadline = time.monotonic() + 6
    target = "Resume / Paused" if paused else "Pause / Recording"
    reason = "no capture"
    previous = None
    while time.monotonic() < deadline:
        try:
            crop = _capture(image, window, env, deadline)
        except subprocess.TimeoutExpired as exc:
            raise JourneyError(f"Profiler capture timed out: {image}") from exc
        observed = _controls(crop)
        if observed != target:
            reason = observed
        elif expected is not None and crop != expected:
            reason = "resumed controls differ from initial recording"
        elif crop == previous:
            return crop
        else:
            reason = "waiting for matching crops"
        previous = crop
        time.sleep(0.1)
    raise JourneyError(
        f"Profiler expected {target}, last observation: {reason}: {image}"
    )
