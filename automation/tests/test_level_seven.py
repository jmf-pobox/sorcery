"""Play the named expedition twice on a private Linux display."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.tools import run
from sorcery_test.application.session import Session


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
def test_level_seven(tmp_path: Path) -> None:
    source = Path("tests/fixtures/experienced-six.json")
    fixture = json.loads(source.read_bytes())
    evidence = Path("build/nix/level-seven").resolve()
    evidence.mkdir(parents=True, exist_ok=True)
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
                assert report["scenario_version"] == fixture["version"]
                assert [report[k] for k in ("depth", "x", "y", "facing")] == [
                    -7,
                    10,
                    7,
                    "EAST",
                ]
                assert len(report["party"]) == 6
                for hero in report["party"]:
                    strength = hero["attributes"]["STRENGTH"]
                    bonus = max(0, strength - 15) + min(0, strength - 6)
                    assert hero["derived"]["ATTACK_MODIFIER"] == bonus
                    assert hero["derived"]["BONUS_DAMAGE"] == bonus
                for expected, actual in zip(
                    fixture["party"], report["party"], strict=True
                ):
                    for key, value in expected.items():
                        if key == "known_spells":
                            assert sorted(actual[key]) == sorted(value)
                        elif key == "inventory":
                            for item, observed in zip(value, actual[key], strict=True):
                                assert item.items() <= observed.items()
                        else:
                            assert actual[key] == value, key
                report.pop("elapsed_ms")
                reports.append(report)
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
    assert reports[0] == reports[1]
