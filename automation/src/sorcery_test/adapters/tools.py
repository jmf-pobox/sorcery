"""Run external tools and translate environment variables into settings."""

from __future__ import annotations

import os
import sys

from sorcery_test.domain.config import Settings
from sorcery_test.domain.trace import Trace
from sorcery_test.gamekit.tools import git, run

__all__ = ["git", "run", "settings"]


def settings() -> Settings:
    """Read build and test settings, raising ValueError for invalid input."""
    return Settings.model_validate(
        {
            "jobs": os.environ.get("CMAKE_BUILD_PARALLEL_LEVEL", "6"),
            "repetitions": os.environ.get("SORCERY_STRESS_RUNS", "10"),
            "seed": Trace.parse_seed(os.environ.get("SORCERY_TEST_SEED", "12345")),
            "darwin": sys.platform == "darwin",
            "flags": os.environ.get("SORCERY_CMAKE_FLAGS", "").split(),
        }
    )
