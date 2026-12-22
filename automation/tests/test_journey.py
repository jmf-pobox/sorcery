"""Reproduce an exploration journey in a fresh game."""

import json
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import pytest
from generated_starts import Case

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.journey import record, replay
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.recording import digest
from sorcery_test.adapters.tools import run as run_tool
from sorcery_test.domain.variation import Effects


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_combat_stops_exploration(tmp_path: Path) -> None:
    scenario = (
        Case.generate(32)
        .scenario()
        .derive("combat-32", effects=Effects(maporfic=True, latumapic=True))
    )
    source = tmp_path / "combat.json"
    source.write_text(scenario.resolve())
    route = ("turn_left", "walk_forward")
    folder = record(
        source, route, approach=("turn_right", "turn_left", "turn_around"), seed=32
    )
    saved = (folder / "exploration.bin").read_bytes()
    state = json.loads((folder / "checkpoint.json").read_bytes())["state"]
    assert state["turn"] == 3
    assert state["facing"] == "SOUTH"
    with pytest.raises(ValueError, match="actions"):
        replay(folder, ("turn_left", "turn_right"))
    repeated = replay(folder, route)
    assert (folder / "exploration.bin").read_bytes() == saved
    pids = set()
    for run in (folder, repeated):
        result = json.loads((run / "result.json").read_bytes())
        pids.add(result["pid"])
        assert result["steps"] == [
            {"action": "turn_left", "screen": "COMBAT", "rolls": [7]}
        ]
        assert result["final"] == {"screen": "COMBAT", "unplayed": ["walk_forward"]}
        # The encounter panel's white border is dimmed during fade-in.
        assert _brightness(run / "combat.png") == 255
        assert not (run / "failure.json").exists()
        sent = [
            json.loads(line)["action"]
            for line in (run / "actions.jsonl").read_text().splitlines()
        ]
        assert sent == (
            ["turn_right", "turn_left", "turn_around", "checkpoint"]
            if run == folder
            else []
        ) + ["turn_left"]
    assert len(pids) == 2
    _interactive(folder, tmp_path)


def _brightness(image: Path) -> int:
    return int(
        run_tool(
            [
                "magick",
                image,
                "-crop",
                "740x12+144+16",
                "+repage",
                "-format",
                "%[fx:round(255*maxima)]",
                "info:",
            ],
            capture=True,
            timeout=5,
        )
    )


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
