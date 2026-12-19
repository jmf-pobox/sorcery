from __future__ import annotations

import json
import os
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest

from sorcery_test.adapters import display, game, process, saves
from sorcery_test.application.session import Session
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import Trace


def test_desktop_requires_an_active_session(tmp_path: Path) -> None:
    record = game.Recording(Trace("smoke", 42), tmp_path / "actions")
    with pytest.raises(JourneyError, match="private Xvfb"):
        game.Desktop(tmp_path, tmp_path, {}, record)
    desktop = game.Desktop(tmp_path, tmp_path, {"DISPLAY": ":fake"}, record)
    with pytest.raises(JourneyError, match="No game is running"):
        desktop.expect("MAINMENU")
    assert not (tmp_path / "actions").exists()


def test_trace_matches_bash(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    reference = Path(__file__).with_name("gameplay.replay").read_text()
    trace = Trace.parse(reference)
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist/sorcery").touch()
    monkeypatch.setattr(
        game, "private_display", lambda root: nullcontext({"DISPLAY": ":fake"})
    )
    child = Mock()
    monkeypatch.setattr(game, "launch", lambda *args: nullcontext(child))
    monkeypatch.setattr(Session, "expect", lambda *args: None)
    monkeypatch.setattr(game.Desktop, "pause", lambda *args: None)
    saved = Mock()
    monkeypatch.setattr(game.Desktop, "saved", saved)
    roster = Mock()
    monkeypatch.setattr(saves, "roster", roster)
    compass = iter([b"north", b"east", b"north"])

    def fake(args: list[str], **opts: object) -> bytes:
        if args[0] == "xdotool" and "--sync" not in args and "search" in args:
            raise subprocess.CalledProcessError(1, args)
        if "png:-" in args and "gray:-" in args:
            return next(compass)
        if "gray:-" in args:
            return b"paused" if "paused.png" in str(args[1]) else b"running"
        return b"123"

    monkeypatch.setattr(game, "run", fake)
    game.exercise(tmp_path, trace, True)
    assert child.finish.call_count == 4
    assert [call.args[1] for call in roster.call_args_list] == [
        "before",
        "bought",
        "sold",
        "traded",
        "removed",
        "rejoined",
        "created",
        "continued",
    ]
    assert saved.call_count == 3
    assert next(tmp_path.glob("*.replay")).read_text() == reference
    with pytest.raises(JourneyError, match="diverged"):
        game.exercise(tmp_path, Trace("smoke", 42, ("launch", "input bad")))
    assert json.loads((tmp_path / "failure.json").read_text())["seed"] == 42
    assert (
        tmp_path / "last-failure.replay"
    ).read_text() == "sorcery-v1 smoke 42\nlaunch\n"


def test_character(tmp_path: Path) -> None:
    directory = tmp_path / "sav/characters"
    directory.mkdir(parents=True)

    def write(i: int, items: list[int], gold: int = 50, removed: int = 0) -> None:
        inventory = "".join(f"<item><value0>{item}</value0></item>" for item in items)
        xml = f"""<root><value0><value0>{removed}</value0><value4>Thalia</value4>
        <value5>1</value5><value6>1</value6><value7>1</value7>
        <value12><stat><key>7</key><value>{gold}</value></stat></value12>
        <value21><value0>{inventory}</value0></value21></value0></root>"""
        (directory / f"{i}.json").write_text(
            json.dumps({"character": {"id": i, "version": 1, "data": xml}})
        )

    write(1, [10, 1])
    write(2, [10, 1])
    saves.roster(tmp_path, "before")
    with pytest.raises(JourneyError, match="expected 25"):
        saves.roster(tmp_path, "bought")
    write(1, [10, 1, 1], 25)
    saves.roster(tmp_path, "bought")
    write(1, [1, 1])
    saves.roster(tmp_path, "sold")
    write(1, [1], removed=1)
    saves.roster(tmp_path, "removed")
    write(1, [1])
    write(2, [10, 1, 1])
    write(13, [10, 1])
    saves.roster(tmp_path, "continued")


@pytest.mark.parametrize("error", [KeyboardInterrupt, TimeoutError])
def test_cancel(tmp_path: Path, error: type[BaseException]) -> None:
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist/sorcery").symlink_to(sys.executable)
    interruption = error()
    root: Path
    pid: int

    def interrupt_session() -> None:
        nonlocal root, pid
        with (
            process.isolated_game(tmp_path) as root,
            process.launch(
                root, tmp_path / "log", {}, "-c", "import time; time.sleep(20)"
            ) as child,
        ):
            assert child.screen() == "START"
            assert (root / "sav/characters").is_dir()
            pid = child.pid
            raise interruption

    with pytest.raises(error) as raised:
        interrupt_session()
    assert raised.value is interruption
    assert not root.exists()
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_crash(tmp_path: Path) -> None:
    (tmp_path / "sorcery").symlink_to(sys.executable)
    with process.launch(
        tmp_path, tmp_path / "log", {}, "-c", "raise SystemExit(7)"
    ) as game_process:
        with pytest.raises(JourneyError, match="status 7"):
            game_process.finish()
        with pytest.raises(JourneyError, match="status 7"):
            game_process.screen()


def test_display(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    with display.private_display(tmp_path) as env:
        assert "DISPLAY" not in env
    monkeypatch.setattr(sys, "platform", "linux")
    child = Mock()

    def server(args: list[str], **options: object) -> Mock:
        os.write(int(args[2]), b"123\n")
        return child

    monkeypatch.setattr(subprocess, "Popen", server)
    with display.private_display(tmp_path) as env:
        assert env["DISPLAY"] == ":123"
    child.terminate.assert_called_once()
    child.wait.assert_called_once()
