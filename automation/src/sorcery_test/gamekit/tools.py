"""Run bounded external commands for a test session."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Sequence
from pathlib import Path


def run(
    args: Sequence[str | Path],
    *,
    capture: bool = False,
    data: bytes | None = None,  # None inherits stdin; empty bytes send EOF.
    env: dict[str, str] | None = None,  # No overrides means inherit the environment.
    timeout: float = 120,
) -> bytes:
    """Run a bounded command and return captured output when requested.

    Raises:
        OSError: The executable could not start.
        subprocess.CalledProcessError: The command returned a nonzero status.
        subprocess.TimeoutExpired: The time limit expired.
    """
    result = subprocess.run(
        args,
        check=True,
        timeout=timeout,
        input=data,
        stdout=subprocess.PIPE if capture else None,
        env=os.environ | (env or {}),
    )
    return result.stdout or b""


def git(*args: str) -> str:
    """Return Git output without surrounding whitespace, propagating failures."""
    return run(["git", *args], capture=True).decode().strip()
