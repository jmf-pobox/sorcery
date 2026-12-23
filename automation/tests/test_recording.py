"""Exercise validation and first-divergence handling without a real display."""

import json
import runpy
import shlex
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

from sorcery_test.adapters import journey
from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.recording import Recording, digest
from sorcery_test.adapters.scenario import PreparedGame, ScenarioSession
from sorcery_test.domain.session import JourneyError
from sorcery_test.dsl import load_scenario


def test_interactive_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "my recording"
    folder.mkdir()
    (folder / "resolved.json").write_text(load_scenario("injured-party").resolve())
    binary = tmp_path / "sorcery"
    binary.write_bytes(b"example executable")
    build = digest(binary)
    (folder / "exploration.bin").write_bytes(
        f"SORCERY-EXPLORATION-2 {build} 42\noriginal".encode()
    )
    Recording(folder).bind(build, {"seed": 42}, ("turn_left",))
    launch = MagicMock()
    child = launch.return_value.__enter__.return_value
    child.wait.return_value = 0
    monkeypatch.setattr(subprocess, "Popen", launch)

    def invoke(stage: str, *args: str) -> None:
        root = tmp_path / stage
        root.mkdir()
        (root / "sorcery").write_bytes(binary.read_bytes())
        prepared = nullcontext(PreparedGame(root, {}))
        monkeypatch.setattr(ScenarioSession, "prepare", Mock(return_value=prepared))
        monkeypatch.setattr(sys, "argv", [journey.__file__, str(folder), *args])
        runpy.run_path(journey.__file__, run_name="__main__")

    with pytest.raises(SystemExit) as missing:
        invoke("missing", "resume")
    assert missing.value.code == 2
    assert "No saved progress" in capsys.readouterr().err
    with pytest.raises(SystemExit) as typo:
        invoke("typo", "resuem")
    assert typo.value.code == 2
    assert "invalid choice" in capsys.readouterr().err
    launch.assert_not_called()
    invoke("original")
    assert launch.call_args.kwargs["env"]["SORCERY_RESUME_CHECKPOINT"] == "original"
    command = capsys.readouterr().out.split("Resume with: ")[-1]
    assert shlex.split(command)[-2:] == [str(folder), "resume"]
    (folder / "progress/exploration.bin").write_bytes(b"saved")
    invoke("continued", "resume")
    assert launch.call_args.kwargs["env"]["SORCERY_RESUME_CHECKPOINT"] == "1"
    assert launch.call_count == 2
    child.wait.side_effect = [KeyboardInterrupt, 0]
    with pytest.raises(SystemExit) as interrupted:
        invoke("interrupted", "resume")
    assert interrupted.value.code == 130
    assert not capsys.readouterr().err.strip()
    child.terminate.assert_called_once()
    child.kill.assert_not_called()
    assert (folder / "progress/exploration.bin").read_bytes() == b"saved"


def test_recording(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("SORCERY_TEST_BUILD", str(tmp_path))
    monkeypatch.delenv("SORCERY_RESUME_CHECKPOINT", raising=False)
    binary = tmp_path / "sorcery"
    binary.write_bytes(b"test executable")
    child = Mock(spec=GameProcess, pid=15)
    child.now.return_value = 0
    log = tmp_path / "log"
    inputs: list[str] = []
    actual = {"seed": 42, "revision": "example", "turn": 2}

    def prepare(*, automated: bool) -> object:
        root = tmp_path / f"stage{len(list(tmp_path.glob('stage*')))}"
        root.mkdir()
        (root / "sorcery").write_bytes(binary.read_bytes())
        return nullcontext(PreparedGame(root, {}))

    def launch(root: Path, path: Path, env: dict[str, str], *args: str) -> object:
        nonlocal log
        log = path
        log.write_text("HANDOFF " + json.dumps(actual | {"elapsed_ms": 1}) + "\n")
        archive = root / "checkpoints/exploration.bin"
        if "SORCERY_RESUME_CHECKPOINT" in env:
            assert archive.is_file()
        else:
            archive.write_bytes(
                f"SORCERY-EXPLORATION-2 {digest(binary)} 42\nabc".encode()
            )
        return nullcontext(child)

    combat = False

    def send(self: Controls, *args: str) -> None:
        key = args[-1]
        inputs.append(key)
        with log.open("a") as stream:
            if key == "F6":
                stream.write("CAPTURE " + json.dumps(actual) + "\n")
            elif combat:
                stream.write("ENCOUNTER_ROLL 7\nFRAME COMBAT\nENCOUNTER_ROLL 999\n")
            else:
                stream.write('ENCOUNTER_ROLL 1\nMOVEMENT {"action":"right"}\n')

    monkeypatch.setattr(ScenarioSession, "prepare", Mock(side_effect=prepare))
    monkeypatch.setattr(journey, "launch", launch)
    monkeypatch.setattr(
        Controls, "connect", staticmethod(lambda c, e, r: Controls(c, e, "1", r))
    )
    monkeypatch.setattr(Controls, "_send", send)
    monkeypatch.setattr(Controls, "screen", Mock())

    frames = []

    def capture(self: Controls, name: str) -> None:
        if name == "combat":
            frames.append(name)

    monkeypatch.setattr(Controls, "capture", capture)
    manual = MagicMock()
    manual.return_value.__enter__.return_value.wait.return_value = 0
    monkeypatch.setattr(subprocess, "Popen", manual)
    actions = ("turn_right", "turn_right")
    with pytest.raises(ValueError, match="actions"):
        journey.record("injured-party", (*actions, "unknown"))
    assert not inputs
    folder = journey.record("injured-party", actions, approach=("turn_right",), seed=42)
    assert inputs == ["Right", "F6", "Right", "Right", "F6"]
    inputs.clear()
    journey.play(folder)
    manual.assert_called_once()
    assert manual.call_args.kwargs["env"]["SORCERY_RESUME_CHECKPOINT"] == "original"
    stage = manual.call_args.kwargs["cwd"]
    assert (stage / "checkpoints").samefile(folder / "progress")
    assert (stage / "recording/exploration.bin").read_bytes() == (
        folder / "exploration.bin"
    ).read_bytes()
    with pytest.raises(ValueError, match="No saved progress"):
        journey.play(folder, resume=True)
    manual.assert_called_once()
    saved = folder / "progress/exploration.bin"
    saved.symlink_to(folder / "exploration.bin")
    with pytest.raises(ValueError, match="symbolic link"):
        journey.play(folder, resume=True)
    saved.unlink()
    saved.write_bytes(b"progress")
    journey.play(folder, resume=True)
    assert manual.call_args.kwargs["env"]["SORCERY_RESUME_CHECKPOINT"] == "1"
    assert (
        manual.call_args.kwargs["cwd"] / "checkpoints/exploration.bin"
    ).read_bytes() == b"progress"
    assert not inputs
    result = journey.replay(folder)
    assert (result / "result.json").is_file()
    assert inputs == ["Right", "Right", "F6"]
    inputs.clear()
    with pytest.raises(ValueError, match="actions"):
        journey.replay(folder, actions[:-1])
    binary.write_bytes(b"other")
    with pytest.raises(ValueError, match="Different Sorcery build"):
        journey.play(folder, resume=True)
    assert saved.read_bytes() == b"progress"
    with pytest.raises(ValueError, match="build"):
        journey.replay(folder)
    binary.write_bytes(b"test executable")
    checkpoint = folder / "exploration.bin"
    original = checkpoint.read_bytes()
    checkpoint.write_bytes(original + b"other")
    with pytest.raises(ValueError, match="checkpoint"):
        journey.replay(folder)
    checkpoint.write_bytes(original)
    actual["turn"] = 3
    with pytest.raises(AssertionError, match="checkpoint state"):
        journey.replay(folder)
    actual["turn"] = 2
    result_file = folder / "result.json"
    data = json.loads(result_file.read_bytes())
    data["steps"][0]["rolls"] = [2]
    result_file.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Changed result"):
        journey.replay(folder)
    assert not inputs
    result_file.with_suffix(".sha256").write_text(json.dumps(digest(result_file)))
    with pytest.raises(AssertionError, match="turn 1"):
        journey.replay(folder)
    assert inputs == ["Right"]
    report = json.loads((log.parent / "failure.json").read_bytes())
    assert report["field"] == "turn 1"
    assert str(folder) in report["launch"]
    assert report["observed"]["rolls"] == [1]
    assert report["expected"]["rolls"] == [2]
    inputs.clear()
    combat = True
    manual = Mock()
    monkeypatch.setattr(subprocess, "run", manual)
    manual.side_effect = [Mock(stdout=b"254"), Mock(stdout=b"255"), Mock(stdout=b"255")]
    child.pause.reset_mock()
    child.now.side_effect = iter(range(100))
    fight = journey.record("injured-party", actions, seed=42)
    assert frames == ["combat", "combat"]
    assert inputs == ["F6", "Right"]
    inputs.clear()
    replayed = journey.replay(fight)
    assert len(frames) == 3
    assert inputs == ["Right"]
    assert json.loads((replayed / "result.json").read_bytes())["steps"] == [
        {"action": "turn_right", "screen": "COMBAT", "rolls": [7]}
    ]
    inputs.clear()
    manual.side_effect = None
    manual.return_value = Mock(stdout=b"0")
    with pytest.raises(JourneyError, match="combat panel"):
        journey.replay(fight)
    assert inputs == ["Right"]
    inputs.clear()
    combat = False
    with pytest.raises(AssertionError, match="turn 1"):
        journey.replay(fight)
    assert inputs == ["Right"]
    fight_file = fight / "result.json"
    invalid = json.loads(fight_file.read_bytes())
    invalid["steps"][0].pop("screen")
    fight_file.write_text(json.dumps(invalid))
    fight_file.with_suffix(".sha256").write_text(json.dumps(digest(fight_file)))
    inputs.clear()
    with pytest.raises(ValueError, match="Invalid combat"):
        journey.replay(fight)
    assert not inputs
    (folder / "resolved.json").write_text("{}")
    with pytest.raises(ValueError, match="scenario"):
        journey.replay(folder)


def test_capture_errors(tmp_path: Path) -> None:
    log = tmp_path / "log"
    child = Mock(spec=GameProcess)
    child.now.return_value = 0
    log.write_text("CHECKPOINT_REJECTED Capture requires a stable exploration turn\n")
    assert not journey._captured(log, 0, child, 1)
    log.write_text("CHECKPOINT_REJECTED write failed\n")
    with pytest.raises(JourneyError, match="write failed"):
        journey._captured(log, 0, child, 1)
    log.write_text("CAPTURE {")
    child.now.side_effect = [0, 2]
    with pytest.raises(JourneyError, match="Missing checkpoint"):
        journey._captured(log, 0, child, 1)
