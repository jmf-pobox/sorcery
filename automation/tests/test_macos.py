from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest

from sorcery_test.adapters import macos
from sorcery_test.domain.config import Command
from sorcery_test.domain.ctest import REQUIRED


@pytest.mark.parametrize("legacy", [True, False])
def test_homebrew(
    legacy: bool, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_REF", "old")
    Path("tests").mkdir()
    Path("tests/CMakeLists.txt").write_text(
        "" if legacy else "option(SORCERY_RULE_TESTS"
    )
    monkeypatch.setattr(macos, "run", Mock(return_value=b"/opt/homebrew"))
    cmake = Mock()
    names = macos.LEGACY if legacy else REQUIRED
    cmake.return_value.registered.return_value = names
    cmake.return_value.run_tests.return_value = names
    monkeypatch.setattr(macos, "CMake", cmake)
    macos.homebrew()
    cmake.return_value.run_tests.assert_called_once_with(Command.TEST)
    assert ("-DSORCERY_RULE_TESTS=ON" in cmake.call_args.args[0].flags) != legacy
