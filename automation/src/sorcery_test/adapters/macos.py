"""Run the Homebrew CI build, including historical source checkouts."""

from __future__ import annotations

import os
from pathlib import Path

from sorcery_test.adapters.native import CMake
from sorcery_test.adapters.tools import run
from sorcery_test.application.native import Native
from sorcery_test.domain.config import Command, Settings
from sorcery_test.domain.ctest import require_tests

LEGACY = frozenset(
    {
        "enum_resource_compatibility",
        "preserve_saves_on_rebuild",
        "menu_keyboard_navigation",
        "saved_game_runtime_restoration",
    }
)


def homebrew() -> None:
    """Build with Apple Clang and check the source revision's required test groups."""
    flags = [
        "-DSORCERY_PORTABLE_ENUMS=ON",
        "-DCMAKE_PREFIX_PATH="
        + run(["brew", "--prefix"], capture=True).decode().strip(),
        "-DCMAKE_CXX_COMPILER="
        + run(["xcrun", "--find", "clang++"], capture=True).decode().strip(),
    ]
    legacy = (
        bool(os.getenv("SOURCE_REF"))
        and "option(SORCERY_RULE_TESTS" not in Path("tests/CMakeLists.txt").read_text()
    )
    if not legacy:
        flags.append("-DSORCERY_RULE_TESTS=ON")
    tools = CMake(
        Settings(jobs=3, darwin=True, flags=tuple(flags)), Path("build/macos")
    )
    if legacy:
        Native(tools).build()
        require_tests(tools.registered(), LEGACY)
        require_tests(tools.run_tests(Command.TEST), LEGACY)
    else:
        Native(tools).run(Command.TEST, ())


if __name__ == "__main__":
    homebrew()
