"""Play the named expedition twice on a private Linux display."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from copy import deepcopy
from pathlib import Path

import pytest

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.party_report import observed_party
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.tools import run
from sorcery_test.application.session import Session
from sorcery_test.dsl import start
from sorcery_test.gamekit.comparison import compare

REPRODUCE = (
    "nix develop -c uv run --frozen pytest -m live -q "
    "automation/gameplay/test_level_seven.py::test_level_seven"
)


def _wait(log: Path, child: subprocess.Popen[bytes], prefix: str) -> str:
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline and child.poll() is None:
        for line in log.read_text(errors="replace").splitlines():
            if line.startswith(prefix):
                return line.removeprefix(prefix)
        time.sleep(0.05)
    pytest.fail(log.read_text(errors="replace")[-1500:])


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Requires private Xvfb")
def test_manual_start_matches_script(tmp_path: Path) -> None:
    """Launch the interactive command on private Xvfb without sending any keys."""
    with start("injured-party", seed=12345) as game:
        scripted = game.initial
        game.turn_left()
        game.expect_facing("NORTH")
    log = game.evidence / "manual.log"
    with private_display(tmp_path) as env, log.open("wb") as output:
        env.update(SORCERY_TEST_SEED="12345", SORCERY_HANDOFF="1")
        child = subprocess.Popen(
            ["nix", "run", ".#scenario", "--", str(game.evidence / "resolved.json")],
            env=os.environ | env,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            manual = json.loads(_wait(log, child, "HANDOFF "))
            assert GameProcess(child, log).screen() == "ENGINE"
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=10)
    for state in (scripted, manual):
        assert state.pop("elapsed_ms") > 0
    assert manual == scripted


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Requires private Xvfb")
def test_level_seven(tmp_path: Path) -> None:
    source = Path("scenarios/parties/experienced-six.json")
    fixture = json.loads(source.read_bytes())
    runs = Path("build/nix/level-seven").resolve()
    runs.mkdir(parents=True, exist_ok=True)
    evidence = Path(tempfile.mkdtemp(prefix="comparison-", dir=runs))
    (evidence / "scenario.json").write_bytes(source.read_bytes())
    reports = []
    for index in range(2):
        log = evidence / f"launch-{index}.log"
        with private_display(tmp_path) as env, log.open("wb") as output:
            env.update(SORCERY_HANDOFF="1", SORCERY_TEST_SEED="12345")
            child = subprocess.Popen(
                ["nix", "run", ".#level-seven"],
                env=os.environ | env,
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                report = json.loads(_wait(log, child, "HANDOFF "))
                (evidence / f"observed-{index}.json").write_text(
                    json.dumps(report, indent=2)
                )
                window = (
                    run(
                        ["xdotool", "search", "--onlyvisible", "--name", "^Sorcery$"],
                        env=env,
                        capture=True,
                    )
                    .decode()
                    .strip()
                )
                run(
                    [
                        "magick",
                        "import",
                        "-window",
                        window,
                        evidence / f"start-{index}.png",
                    ],
                    env=env,
                )
                session = Session(GameProcess(child, log))
                session.expect("ENGINE")
                report.pop("elapsed_ms")
                reports.append(report)
                expected = deepcopy(fixture["party"])
                actual = observed_party(report.get("party"))
                # The roster specifies spells as a set and only some item flags.
                for hero in expected:
                    hero["known_spells"].sort()
                    strength = hero["attributes"]["STRENGTH"]
                    bonus = max(0, strength - 15) + min(0, strength - 6)
                    hero["derived"] = {"ATTACK_MODIFIER": bonus, "BONUS_DAMAGE": bonus}
                wanted = {
                    "scenario_version": fixture["version"],
                    "seed": 12345,
                    "depth": -7,
                    "x": 10,
                    "y": 7,
                    "facing": "EAST",
                    "party": expected,
                }
                observed = {k: report[k] for k in wanted if k in report}
                observed["party"] = actual
                compare(
                    wanted,
                    observed,
                    evidence / f"launch-{index}-failure.json",
                    REPRODUCE,
                )
                run(
                    [
                        "xdotool",
                        "windowfocus",
                        window,
                        "mousemove",
                        "0",
                        "0",
                        "key",
                        "m",
                    ],
                    env=env,
                )
                session.expect("AUTOMAP")
                pid = int(
                    run(["xdotool", "getwindowpid", window], env=env, capture=True)
                )
                assert os.getpgid(pid) == child.pid
                root = Path(f"/proc/{pid}/cwd").resolve()
                assert (root / "scenario.json").read_bytes() == source.read_bytes()
                for keys, screen in (
                    ("Escape", "ENGINE"),
                    ("Escape", "ENGINE:dialog"),
                    ("Down Down Down Return", "CASTLE"),
                    ("Escape", "CASTLE:dialog"),
                    ("Return", "MAINMENU"),
                    ("Escape", "MAINMENU:dialog"),
                ):
                    run(["xdotool", "key", "--delay", "160", *keys.split()], env=env)
                    session.expect(screen)
                run(["xdotool", "key", "Return"], env=env)
                assert child.wait(timeout=20) == 0
                assert not root.exists()
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
    compare(reports[0], reports[1], evidence / "repeat-failure.json", REPRODUCE)
    wrong = deepcopy(reports[0])
    wrong["party"][0]["hp"] += 1
    command = "SORCERY_DEMO_MISMATCH=1 " + REPRODUCE
    failure = evidence / "deliberate-mismatch.json"
    if os.environ.get("SORCERY_DEMO_MISMATCH") == "1":
        compare(wrong, reports[1], failure, command)
    with pytest.raises(AssertionError, match=r"party\[0\].hp: expected"):
        compare(wrong, reports[1], failure, command)
    mismatch = json.loads(failure.read_bytes())
    assert mismatch["expected"] == fixture["party"][0]["hp"] + 1
    assert mismatch["observed"] == fixture["party"][0]["hp"]
    assert mismatch["reproduce"] == command
