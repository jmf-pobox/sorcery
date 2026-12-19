from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from sorcery_test.adapters.native import CMake, junit_passes, output
from sorcery_test.application.native import Native, Toolchain
from sorcery_test.domain.config import LABELS, Command, Settings
from sorcery_test.domain.ctest import REQUIRED
from sorcery_test.domain.session import JourneyError


def test_offline_check(tmp_path: Path) -> None:
    # The Nix build directory has neither a Git checkout nor a virtual environment.
    suite = tmp_path / "CTestTestfile.cmake"
    command = [sys.executable, "-m", "sorcery_test.adapters.offline"]
    suite.write_text('add_test(chests "${CMAKE_COMMAND}" -E true)\n')
    result = subprocess.run(
        command, cwd=tmp_path, capture_output=True, text=True, timeout=30
    )
    assert result.returncode != 0
    assert "Missing or skipped CTests" in result.stderr
    suite.write_text(
        "".join(
            f'add_test({name} "{sys.executable}" -c "pass")\n'
            for name in sorted(REQUIRED)
        )
    )
    subprocess.run(command, cwd=tmp_path, check=True, timeout=30)
    assert junit_passes(tmp_path / "test.xml") == REQUIRED
    with suite.open("a") as stream:
        stream.write("set_tests_properties(chests PROPERTIES DISABLED TRUE)\n")
    result = subprocess.run(
        command, cwd=tmp_path, capture_output=True, text=True, timeout=30
    )
    assert result.returncode != 0
    assert "Missing or skipped CTests: chests" in result.stderr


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
        '<testsuite><testcase name="x"/>'
        '<testcase name="y"><skipped/></testcase></testsuite>'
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


@pytest.mark.parametrize(
    "command", [*LABELS, Command.STRESS, Command.SANITIZE, Command.TEST]
)
def test_ctest(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, command: Command
) -> None:
    calls = []

    def fake(args: list[str], **options: object) -> bytes:
        calls.append(args)
        if "ctest" in args:
            (tmp_path / f"{command}.xml").write_text(
                '<testsuite><testcase name="x"/></testsuite>'
            )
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
    assert output(command).name == (
        "sanitize" if command == Command.SANITIZE else "nix"
    )


def test_arguments() -> None:
    config = Settings()
    config.validate_command(Command.PLAY, ("--debug",))
    config.validate_command(Command.GOAL, ("HEAD~1",))
    with pytest.raises(ValueError, match="Unexpected arguments for goal"):
        config.validate_command(Command.GOAL, ("HEAD", "HEAD~1"))
    with pytest.raises(ValueError):
        config.validate_command(Command.TEST, ("bad",))
    mac = Settings(darwin=True)
    with pytest.raises(ValueError, match="gameplay requires Linux X11"):
        mac.validate_command(Command.GAMEPLAY, ())
