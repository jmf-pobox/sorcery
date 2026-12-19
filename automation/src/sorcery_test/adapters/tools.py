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
    data: bytes | None = None,
    env: dict[str, str] | None = None,
    timeout: float = 120,
) -> bytes:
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
    return run(["git", *args], capture=True).decode().strip()


def settings() -> Settings:
    return Settings.model_validate(
        {
            "jobs": os.environ.get("CMAKE_BUILD_PARALLEL_LEVEL", "6"),
            "repetitions": os.environ.get("SORCERY_STRESS_RUNS", "10"),
            "seed": seed_number(os.environ.get("SORCERY_TEST_SEED", "12345")),
            "darwin": sys.platform == "darwin",
            "flags": os.environ.get("SORCERY_CMAKE_FLAGS", "").split(),
        }
    )
