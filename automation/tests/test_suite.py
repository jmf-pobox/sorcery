from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from sorcery_test import cli
from sorcery_test.adapters import checks, commands, game, native, reports, suite, visual
from sorcery_test.adapters.tools import git
from sorcery_test.application.suite import Suite
from sorcery_test.domain.config import Command, Settings
from sorcery_test.domain.session import JourneyError


def test_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["sorcery-test", "--help"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 0
    runner = CliRunner()
    assert runner.invoke(commands.app, ["unknown"]).exit_code == 2
    target = Mock()
    monkeypatch.setattr(commands, "dispatch", target)
    assert runner.invoke(commands.app, ["play", "--", "--debug"]).exit_code == 0
    assert target.call_args.args[2] == ("--debug",)
    target.side_effect = JourneyError("missing")
    assert runner.invoke(commands.app, ["verify"]).exit_code == 1
    target.side_effect = KeyboardInterrupt
    interrupted = runner.invoke(commands.app, ["scenario", "injured-party"])
    assert interrupted.exit_code == 130
    assert not interrupted.output.strip()
    monkeypatch.setenv("SORCERY_TEST_SEED", "1_2")
    assert runner.invoke(commands.app, ["smoke"]).exit_code == 2


def test_suite_order() -> None:
    assert Suite(Command.ALL).operations() == [
        Command.AUTOMATION,
        Command.ARCHITECTURE,
        Command.VERIFY,
        Command.PROPERTIES,
        Command.COVERAGE,
        Command.COMPARE,
        Command.SANITIZE,
        Command.STRESS,
    ]
    for command in Command:
        if command != Command.ALL:
            assert Suite(command).operations() == [command]
    assert Suite(Command.GAMEPLAY).scenario_trace(42).seed == 42
    assert Suite(Command.VISUAL).scenario_trace(42).mode == "gameplay"
    assert Suite(Command.VERIFY).scenario_trace(42).mode == "smoke"


def test_all(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(native, "OUT", tmp_path)
    tools = Mock()
    monkeypatch.setattr(suite, "Native", tools)
    verification = Mock()
    monkeypatch.setattr(suite, "checks", verification)
    monkeypatch.setattr(suite, "reports", Mock())
    compare = Mock()
    exercise = Mock()
    monkeypatch.setattr(visual, "compare", compare)
    monkeypatch.setattr(game, "exercise", exercise)
    config = Settings(repetitions=2)
    suite.dispatch(config, Command.ALL, ())
    verification.properties.assert_called_once_with(tmp_path)
    assert [call.args[1].mode for call in exercise.call_args_list] == [
        "smoke",
        "gameplay",
        "smoke",
        "smoke",
    ]
    compare.assert_called_once_with(tmp_path / "coverage")
    tools.return_value.run.assert_called_once_with(Command.SANITIZE, ())
    suite.dispatch(config, Command.VISUAL, ())
    suite.dispatch(config, Command.COMPARE, ("screens",))
    compare.assert_called_with(Path("screens"))
    with pytest.raises(ValueError, match="No recording"):
        suite.dispatch(config, Command.REPLAY, ())
    (tmp_path / "last-failure.replay").write_text("sorcery-v1 smoke 8\nlaunch\n")
    suite.dispatch(config, Command.REPLAY, ())
    assert exercise.call_args.args[1].seed == 8
    assert exercise.call_args.args[2]
    startup = Mock()
    monkeypatch.setattr(game, "startup", startup)
    suite.dispatch(Settings(darwin=True), Command.SMOKE, ())
    startup.assert_called_once_with(tmp_path)


def test_reports(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    counter = tmp_path / "CMakeFiles/sorcery.dir/src/sorcery.cpp.gcda"
    counter.parent.mkdir(parents=True)
    counter.write_bytes(b"test")
    run = Mock(return_value=b"/usr/local/lib/libSDL.so")
    monkeypatch.setattr(reports, "run", run)
    reports.coverage(tmp_path)
    args = run.call_args.args[0]
    for kind, minimum in [("line", "65"), ("branch", "53"), ("function", "74")]:
        assert args[args.index("--fail-under-" + kind) + 1] == minimum
    reports.reset(tmp_path)
    assert not counter.exists()
    with pytest.raises(JourneyError, match="libSDL"):
        reports.libraries(tmp_path, False)


def test_visual(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def identify(args: list[str], **opts: object) -> bytes:
        return b"1280x720" if "wide.png" in str(args[-1]) else b"1028x600"

    monkeypatch.setattr(visual, "run", identify)
    diff = Mock(return_value=subprocess.CompletedProcess([], 0, stderr=b"0"))
    monkeypatch.setattr(subprocess, "run", diff)
    visual.compare(tmp_path)
    assert diff.call_count == 13
    diff.return_value = subprocess.CompletedProcess([], 1, stderr=b"17")
    with pytest.raises(JourneyError, match="mainmenu: 17 pixels differ"):
        visual.compare(tmp_path)
    assert (tmp_path / "visual/camp.txt").read_text() == "17"


def test_checks(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(checks, "REPORTS", tmp_path)
    run = Mock(return_value=b"src/file.cpp\0")
    monkeypatch.setattr(checks, "run", run)
    monkeypatch.setattr(checks, "git", Mock(side_effect=["sha", "base", "measured"]))
    monkeypatch.setattr(native.CMake, "configure", Mock())
    report = b'{"distance":{"total":1},"target_changed":true,"next":[{"why":"gap"}]}'
    result = Mock(return_value=subprocess.CompletedProcess([], 0, stdout=report))
    monkeypatch.setattr(subprocess, "run", result)
    monkeypatch.setenv("SORCERY_POST_MERGE", "1")
    suite.dispatch(Settings(), Command.QUALITY, ("HEAD~1",))
    assert len(list(tmp_path.glob("*.json"))) == 6
    assert (tmp_path / "goal.json").exists()
    assert result.call_args.args[0] == [
        "oo-ratchet",
        "goal",
        "show",
        checks.SOURCE,
        "--base-ref",
        "base",
        "--json",
    ]
    assert "--allow-no-improvement" in result.call_args_list[1].args[0]
    suite.dispatch(Settings(), Command.LINT, ())
    (tmp_path / "coverage.xml").write_text(
        '<coverage lines-covered="9" lines-valid="10"/>'
    )
    checks.automation()
    assert [c.args[0][0] for c in run.call_args_list][-7:] == [
        "clang-tidy",
        "uv",
        "ruff",
        "ruff",
        "ruff",
        "mypy",
        "pytest",
    ]
    monkeypatch.setattr(checks, "git", Mock(return_value="base"))
    result.return_value = subprocess.CompletedProcess([], 1, stdout=b"failure")
    with pytest.raises(JourneyError, match="Architecture"):
        checks.architecture("HEAD")


def test_goal_command(monkeypatch: pytest.MonkeyPatch) -> None:
    run = Mock()
    monkeypatch.setattr(checks, "run", run)
    monkeypatch.setattr(checks, "git", Mock(return_value="measured"))
    suite.dispatch(Settings(), Command.GOAL, ("HEAD~1",))
    run.assert_called_once_with(
        ["oo-ratchet", "goal", "show", checks.SOURCE, "--base-ref", "measured", "--all"]
    )


def test_branch_coverage_cannot_hide_missing_lines(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(checks, "REPORTS", tmp_path)
    monkeypatch.setattr(checks, "run", Mock())
    (tmp_path / "coverage.xml").write_text(
        '<coverage lines-covered="89" lines-valid="100" '
        'branches-covered="100" branches-valid="100"/>'
    )
    with pytest.raises(JourneyError, match="line coverage"):
        checks.automation()


def test_sync_checks_python_against_fork(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # A clone of our fork may have the merged commits but no remote named upstream.
    monkeypatch.chdir(tmp_path)
    git("init", "-q", "-b", "fork")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    git("commit", "--allow-empty", "-qm", "shared history")
    shared = git("rev-parse", "HEAD")
    git("branch", "dave")
    integration = "refs/remotes/origin/integration/alpha-3"
    git("update-ref", integration, shared)
    baseline = Path(".punt-labs/oo-ratchet/oo-baseline.json")
    baseline.parent.mkdir(parents=True)
    baseline.write_text("{}")
    git("add", "-f", str(baseline))
    git("commit", "-qm", "adopt")
    adoption = git("rev-parse", "HEAD")
    monkeypatch.setattr(checks, "ADOPTION", adoption)
    assert checks.measured_base(shared) == adoption
    git("commit", "--allow-empty", "-qm", "measured integration")
    fork = git("rev-parse", "HEAD")
    git("update-ref", integration, fork)
    git("switch", "-q", "dave")
    git("commit", "--allow-empty", "-qm", "combat")
    combat = git("rev-parse", "HEAD")
    git("switch", "-q", "fork")
    git("merge", "-q", "--no-edit", "dave")
    assert checks.measured_base(shared) == fork
    assert checks.measured_base(combat) == fork
    assert checks.measured_base(adoption) == adoption
    git("rm", "-q", str(baseline))
    git("commit", "-qm", "lost baseline")
    with pytest.raises(JourneyError, match="baseline"):
        checks.measured_base(git("rev-parse", "HEAD"))


def test_artwork(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    image = tmp_path / "image.tga"
    monkeypatch.setattr(native, "run", Mock(return_value=bytes(image) + b"\0"))
    image.write_bytes(b"version https://git-lfs.github.com/spec/v1")
    with pytest.raises(JourneyError, match="git lfs pull"):
        native.artwork()
    image.write_bytes(b"pixels")
    native.artwork()
