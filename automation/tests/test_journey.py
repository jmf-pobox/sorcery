"""Reproduce an exploration journey in a fresh game."""

import json
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.journey import record, replay
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.recording import digest


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_checkpoint_journey(tmp_path: Path) -> None:
    actions = ("turn_around", "walk_forward", "turn_left", "walk_forward")
    folder = record("injured-party", actions, approach=("walk_forward",))
    original = (folder / "exploration.bin").read_bytes()
    with pytest.raises(ValueError, match="action"):
        replay(folder, (*actions[:-1], "turn_right"))
    result = replay(folder, actions)
    assert (folder / "exploration.bin").read_bytes() == original
    before, after = [
        json.loads((d / "result.json").read_text()) for d in (folder, result)
    ]
    assert before["pid"] != after["pid"]
    assert before["steps"] == after["steps"]
    assert len(after["steps"]) == 4
    assert after["steps"][0]["movement"]["turn"] == 2
    assert after["steps"][-1]["movement"]["turn"] == 5
    assert all(s["rolls"] for s in after["steps"])
    assert before["final"] == after["final"]
    copy = shutil.copytree(folder, folder.with_name(folder.name + "-divergence"))
    (copy / "exploration.bin").write_bytes(original[:-1])
    with pytest.raises(ValueError, match="checkpoint"):
        replay(copy)
    (copy / "exploration.bin").write_bytes(original)
    before["steps"][1]["rolls"] = [-1]
    result_file = copy / "result.json"
    result_file.write_text(json.dumps(before))
    result_file.with_suffix(".sha256").write_text(json.dumps(digest(result_file)))
    existing = set(folder.parent.iterdir())
    with pytest.raises(AssertionError, match="turn 2"):
        replay(copy)
    (failed,) = set(folder.parent.iterdir()) - existing
    failure = json.loads((failed / "failure.json").read_bytes())
    assert failure["index"] == 2 and failure["action"] == "walk_forward"
    assert len((failed / "actions.jsonl").read_text().splitlines()) == 2
    assert (failed / "failure.png").is_file()
    assert str(copy) in failure["launch"]
    _interactive(copy, tmp_path)
    assert (copy / "exploration.bin").read_bytes() == original


def _interactive(folder: Path, tmp_path: Path) -> None:
    state = json.loads((folder / "checkpoint.json").read_bytes())["state"]
    reports = Observations(tmp_path, "interactive", state["seed"])
    with private_display(tmp_path) as env, reports.log.open("wb") as log:
        child = subprocess.Popen(
            [sys.executable, "-m", "sorcery_test.adapters.journey", str(folder)],
            env=os.environ | env | {"SORCERY_HANDOFF": "1"},
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            observed = reports.read(GameProcess(child, reports.log), "HANDOFF")
            assert observed.pop("elapsed_ms") > 0
            assert observed == state
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=10)
