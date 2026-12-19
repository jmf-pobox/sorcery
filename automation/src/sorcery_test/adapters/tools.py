"""Run external tools and translate environment variables into settings."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from sorcery_test.domain.config import Settings
from sorcery_test.domain.trace import seed_number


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


def settings() -> Settings:
    """Read build and test settings, raising ValueError for invalid input."""
    return Settings.model_validate(
        {
            "jobs": os.environ.get("CMAKE_BUILD_PARALLEL_LEVEL", "6"),
            "repetitions": os.environ.get("SORCERY_STRESS_RUNS", "10"),
            "seed": seed_number(os.environ.get("SORCERY_TEST_SEED", "12345")),
            "darwin": sys.platform == "darwin",
            "flags": os.environ.get("SORCERY_CMAKE_FLAGS", "").split(),
        }
    )
