"""Check the driver contract without opening a display or sending real input."""

import json
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest

from sorcery_test.adapters import controls
from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import CombatStartedError, Observations
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.scenario import PreparedGame, ScenarioSession
from sorcery_test.adapters.variations import load_scenario
from sorcery_test.domain.session import JourneyError
from sorcery_test.dsl import actions as play


def test_only_fresh_combat_interrupts_movement(tmp_path: Path) -> None:
    reports = Observations(tmp_path, "encounter", 32)
    reports.log.write_bytes(b"FRAME COMBAT\nFRAME ENGINE\n")
    offset = reports.begin("turn_left", "key", "Left")
    process = Mock(spec=GameProcess)
    process.now.side_effect = [0, 0, 8]
    with reports.log.open("ab") as log:
        log.write(b"FRAME COMBAT")
    with pytest.raises(JourneyError, match="Missing MOVEMENT"):
        reports.read(process, "MOVEMENT", offset)
    with reports.log.open("ab") as log:
        log.write(b'\nMOVEMENT {"turn":4}\nINSPECTION {"slot":1}\n')
    process.now.side_effect = [0, 0, 0, 0]
    process.pause.reset_mock()
    with pytest.raises(CombatStartedError, match="turn_left"):
        reports.read(process, "MOVEMENT", offset)
    process.pause.assert_not_called()
    assert reports.read(process, "INSPECTION", offset) == {"slot": 1}


def test_observations(tmp_path: Path) -> None:
    reports = Observations(tmp_path, "stairs", 17)
    reports.log.write_text(
        'HANDOFF {"revision":"build","seed":17}\nMOVEMENT {"turn":1}\n'
    )
    process = Mock(spec=GameProcess)
    process.now.return_value = 0
    assert reports.read(process, "HANDOFF")["seed"] == 17
    offset = reports.begin("walk_forward", "key", "Up")
    with reports.log.open("a") as stream:
        stream.write('FRAME ENGINE\nMOVEMENT {"turn":2}')
    process.now.side_effect = [0, 0, 9]
    with pytest.raises(JourneyError, match="Missing MOVEMENT"):
        reports.read(process, "MOVEMENT", offset)
    with reports.log.open("a") as stream:
        stream.write("\nINSPECTION []\n")
    process.now.side_effect = None
    assert reports.read(process, "MOVEMENT", offset)["turn"] == 2
    with pytest.raises(JourneyError, match="Invalid INSPECTION"):
        reports.read(process, "INSPECTION")
    with pytest.raises(AssertionError, match="walk_forward"):
        reports.expect("moved", True, 1)
    reports.failure("other", 1, 2)
    first = json.loads((tmp_path / "failure.json").read_text())
    assert first["field"] == "moved"
    assert first["revision"] == "build"
    assert first["index"] == 1


def test_controls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reports = Observations(tmp_path, "camp", 4)
    reports.log.touch()
    process = Mock(spec=GameProcess, pid=11)
    process.now.return_value = 0
    process.screen.return_value = "ENGINE"
    send = Mock()
    monkeypatch.setattr(controls, "run", send)
    with pytest.raises(JourneyError, match="private"):
        Controls.connect(process, {}, reports)
    send.assert_not_called()
    env = {"DISPLAY": ":fake", "SDL_VIDEODRIVER": "x11"}
    send.return_value = b"12\n13"
    with pytest.raises(JourneyError, match="one Sorcery"):
        Controls.connect(process, env, reports)
    send.side_effect = [b"12", b"99"]
    with pytest.raises(AssertionError, match="window PID"):
        Controls.connect(process, env, reports)
    send.side_effect = [b"12", b"11", b""]
    driver = Controls.connect(process, env, reports)
    send.side_effect = None
    send.reset_mock()
    with pytest.raises(ValueError, match="one key"):
        driver.key("raw", "Escape key Return")
    for n in (0, 7, True):
        with pytest.raises(ValueError, match="slot"):
            driver.inspect(n)
    send.assert_not_called()
    driver.capture("before")
    process.now.side_effect = [0, 21]
    with pytest.raises(JourneyError, match="Expected INSPECT"):
        driver.screen("INSPECT")
    process.now.side_effect = None

    def answer(args: list[str], **kwargs: object) -> bytes:
        assert kwargs["env"] == env
        if args[1] == "mousemove":
            process.screen.return_value = "INSPECT"
            line = 'INSPECTION {"slot":2,"name":"Mira","inventory":[{"type":"HELM"}]}'
        else:
            line = 'MOVEMENT {"action":"forward","x":11,"y":7}'
        with reports.log.open("a") as stream:
            stream.write(line + "\n")
        return b""

    send.side_effect = answer
    assert driver.move("walk_forward", "Up", "forward")["x"] == 11
    assert driver.raw("Up")["x"] == 11
    assert driver.raw("m") == {}
    assert driver.inspect(2)["name"] == "Mira"


def test_shutdown_outside_maze(tmp_path: Path) -> None:
    child = Mock(pid=123)
    child.poll.return_value = None
    child.wait.return_value = 0
    log = tmp_path / "game.log"
    log.write_text("FRAME AUTOMAP\n")
    driver = Controls(
        GameProcess(child, log), {}, "12", Observations(tmp_path, "map", 12)
    )
    driver.finish()
    child.terminate.assert_called_once()
    child.wait.assert_called_once_with(timeout=20)
    child.poll.return_value = 0
    driver.finish()
    child.terminate.assert_called_once()


def test_actions(tmp_path: Path) -> None:
    driver = Mock(spec=Controls)
    driver.reports = Observations(tmp_path, "actions", 17)
    driver.reports.log.touch()
    game = play.Game(
        driver, {"party": [1, 2], "depth": -7, "x": 10, "y": 7, "facing": "EAST"}
    )
    game.initial["party"].clear()
    game.expect_party_size(2)
    game.expect_level(7)
    game.expect_position(10, 7)
    game.expect_facing("EAST")
    for action, key, tag in [
        (game.turn_right, "Right", "right"),
        (game.turn_left, "Left", "left"),
        (game.turn_around, "x", "around"),
        (game.walk_forward, "Up", "forward"),
        (game.walk_backward, "Down", "backward"),
    ]:
        driver.move.return_value = {"moved": False}
        action()
        driver.move.assert_called_with(action.__name__, key, tag)
        game.expect_moved(False)
    driver.inspect.return_value = {
        "name": "Gareth",
        "hp": 3,
        "inventory": [{"type": "POTION_OF_DIOS"}],
    }
    game.inspect_member(1)
    game.expect_member("Gareth", hp=3)
    game.expect_inventory("POTION_OF_DIOS")
    with pytest.raises(ValueError, match="No inspected field"):
        game.expect_member("Gareth", bad=0)
    game.close_inspection()
    game.press_key("m")
    driver.raw.assert_called_with("m")
    game.expect_screen("AUTOMAP")
    driver.screen.assert_called_with("AUTOMAP")
    with pytest.raises(AssertionError, match="inventory"):
        game.expect_inventory()


def test_play_context(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    scenario = load_scenario("injured-party")
    monkeypatch.setattr(sys, "platform", "darwin")
    with pytest.raises(JourneyError, match="Linux"), play.start(scenario):
        pytest.fail("No desktop fallback")
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("SORCERY_TEST_BUILD", str(tmp_path))
    child = Mock(spec=GameProcess)
    child.now.return_value = 0

    def launch(root: Path, log: Path, env: dict[str, str], *args: str) -> object:
        assert env["SORCERY_EXPEDITION"] == str(root)
        assert args == ("--start-engine", "--go-to")
        log.write_text('HANDOFF {"revision":"demo","seed":12345,"party":[1,2]}\n')
        return nullcontext(child)

    monkeypatch.setattr(play, "launch", launch)
    prepare = Mock(return_value=nullcontext(PreparedGame(tmp_path, {})))
    monkeypatch.setattr(ScenarioSession, "prepare", prepare)

    def connect(game: GameProcess, env: dict[str, str], reports: Observations) -> Mock:
        return Mock(spec=Controls, reports=reports)

    monkeypatch.setattr(Controls, "connect", connect)
    with play.start(scenario) as game:
        game.expect_party_size(2)
        assert (
            load_scenario(game.evidence / "resolved.json").resolve()
            == scenario.resolve()
        )
    with (
        pytest.raises(AssertionError, match="party size"),
        play.start("injured-party") as other,
    ):
        other.expect_party_size(3)
    assert other.evidence != game.evidence
    assert not (game.evidence / "failure.json").exists()
    assert (other.evidence / "failure.json").is_file()
    prepare.assert_called_with(automated=True)


def test_staging_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("SORCERY_TEST_BUILD", str(tmp_path))
    with pytest.raises(FileNotFoundError), play.start("injured-party"):
        pytest.fail("Expected a missing build")
    report = json.loads(next(tmp_path.glob("actions/*/failure.json")).read_text())
    assert report["action"] == "start"
    assert "sorcery" in report["observed"]
