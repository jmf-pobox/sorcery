from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from sorcery_test.adapters.native import CMake, junit_passes, output
from sorcery_test.application.native import Native, Toolchain
from sorcery_test.domain.config import LABELS, Command, Settings, validate
from sorcery_test.domain.ctest import REQUIRED
from sorcery_test.domain.session import JourneyError


@pytest.mark.parametrize("operation", ["compile", "run_tests", "registered"])
def test_failure_stops(operation: str) -> None:
    tools = Mock(spec=Toolchain)
    tools.registered.return_value = set(REQUIRED)
    getattr(tools, operation).side_effect = subprocess.CalledProcessError(1, "test")
    with pytest.raises(subprocess.CalledProcessError):
        Native(tools).run(Command.TEST, ())
    if operation != "run_tests":
        tools.run_tests.assert_not_called()


def test_required(tmp_path: Path) -> None:
    xml = tmp_path / "results.xml"
    xml.write_text(
        '<testsuite><testcase name="x"/><testcase name="y"><skipped/></testcase></testsuite>'
    )
    assert junit_passes(xml) == {"x"}
    tools = Mock(spec=Toolchain)
    tools.registered.return_value = REQUIRED - {"chests"}
    with pytest.raises(JourneyError, match="chests"):
        Native(tools).test()
    tools.registered.return_value = REQUIRED
    tools.run_tests.return_value = REQUIRED - {"rewards"}
    with pytest.raises(JourneyError, match="rewards"):
        Native(tools).test()


@pytest.mark.parametrize("command", [*LABELS, Command.STRESS, Command.SANITIZE, Command.TEST])
def test_ctest(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, command: Command) -> None:
    calls = []

    def fake(args: list[str], **options: object) -> bytes:
        calls.append(args)
        if "ctest" in args:
            (tmp_path / f"{command}.xml").write_text('<testsuite><testcase name="x"/></testsuite>')
        return b'{"tests":[]}'

    monkeypatch.setenv("SORCERY_SDL3_LIB", "lib")
    monkeypatch.setattr("sorcery_test.adapters.native.run", fake)
    monkeypatch.setattr("sorcery_test.adapters.native.artwork", lambda: None)
    cmake = CMake(Settings(), tmp_path)
    cmake.configure(command)
    cmake.compile()
    assert not cmake.registered()
    assert cmake.run_tests(command) == {"x"}
    assert ("-L" in calls[-1]) == (command in LABELS)
    if command == Command.MENU:
        assert calls[-1][-1] == "^input$"
    if command == Command.SAVES:
        assert calls[-1][-1] == "^(persistence|compatibility)$"
    assert ("until-fail:10" in calls[-1]) == (command == Command.STRESS)
    assert output(command).name == ("sanitize" if command == Command.SANITIZE else "nix")


def test_arguments() -> None:
    validate(Command.PLAY, ("--debug",), Settings())
    with pytest.raises(ValueError):
        validate(Command.TEST, ("bad",), Settings())
    with pytest.raises(ValueError):
        validate(Command.GAMEPLAY, (), Settings(darwin=True))
