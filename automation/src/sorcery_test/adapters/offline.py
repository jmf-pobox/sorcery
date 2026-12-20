"""Check a configured and compiled CMake tree without Git or a package index."""

from __future__ import annotations

from pathlib import Path

from sorcery_test.adapters.native import CMake
from sorcery_test.application.native import Native
from sorcery_test.domain.config import Settings


def main() -> None:
    """Require all native tests to pass in the current build directory."""
    Native(CMake(Settings(), Path.cwd())).test()


if __name__ == "__main__":
    main()
