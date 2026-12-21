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
from sorcery_test.adapters.play import start
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.tools import run
from sorcery_test.application.session import Session

REPRODUCE = (
    "nix develop -c uv run --frozen pytest -m live -q "
    "automation/tests/test_level_seven.py::test_level_seven"
)


def _difference(
    expected: object, observed: object, path: str = ""
) -> tuple[str, object, object] | None:
    """Find the first differing JSON field in expectation order, including types."""
    if isinstance(expected, dict) and isinstance(observed, dict):
        for key in dict.fromkeys([*expected, *observed]):
            field = f"{path}.{key}" if path else key
            if key not in expected or key not in observed:
                return (
                    field,
                    expected.get(key, "<missing>"),
                    observed.get(key, "<missing>"),
                )
            if diff := _difference(expected[key], observed[key], field):
                return diff
    elif isinstance(expected, list) and isinstance(observed, list):
        for i, (left, right) in enumerate(zip(expected, observed, strict=False)):
            if diff := _difference(left, right, f"{path}[{i}]"):
                return diff
        if len(expected) != len(observed):
            return f"{path}.length", len(expected), len(observed)
    elif type(expected) is not type(observed) or expected != observed:
        return path, expected, observed
    return None


def _compare(
    expected: object, observed: object, output: Path, command: str = REPRODUCE
) -> None:
    diff = _difference(expected, observed)
    if diff is None:
        return
    field, wanted, actual = diff
    report = {
        "field": field,
        "expected": wanted,
        "observed": actual,
        "reproduce": command,
    }
    output.write_text(json.dumps(report, indent=2) + "\n")
    raise AssertionError(
        f"{field}: expected {wanted}, observed {actual}\n"
        f"Reproduce: {command}\nEvidence: {output}"
    )


def test_comparison_distinguishes_missing_and_false_values() -> None:
    assert _difference({"x": 1}, {"x": True}) == ("x", 1, True)
    assert _difference({"y": None}, {}) == ("y", None, "<missing>")
    assert _difference({}, {"z": 0}) == ("z", "<missing>", 0)
    assert _difference({"items": [1]}, {"items": []}) == ("items.length", 1, 0)


def _observed_party(party: object) -> object:
    """Leave malformed values intact for the field-by-field diagnostic."""
    actual = deepcopy(party)
    if isinstance(actual, list):
        for hero in actual:
            if not isinstance(hero, dict):
                continue
            if isinstance(hero.get("derived"), dict):
                hero["derived"] = {
                    k: v
                    for k, v in hero["derived"].items()
                    if k in ("ATTACK_MODIFIER", "BONUS_DAMAGE")
                }
            spells = hero.get("known_spells")
            if isinstance(spells, list) and all(isinstance(s, str) for s in spells):
                spells.sort()
            inventory = hero.get("inventory")
            if isinstance(inventory, list):
                for item in inventory:
                    if isinstance(item, dict):
                        item.pop("usable", None)
                        item.pop("cursed", None)
    return actual


@pytest.mark.parametrize(
    ("hero", "path"),
    [(None, "party[0]"), ({"inventory": [None]}, "party[0].inventory[0]")],
)
def test_malformed_report(tmp_path: Path, hero: object, path: str) -> None:
    failure = tmp_path / "failure.json"
    with pytest.raises(AssertionError):
        _compare(
            {"party": [{"inventory": [{}]}]},
            {"party": _observed_party([hero])},
            failure,
        )
    assert json.loads(failure.read_bytes())["field"] == path


def test_first_difference(tmp_path: Path) -> None:
    expected = {"party": [{"hp": 59, "gold": 7}], "x": 9}
    actual = {"party": [{"hp": 58, "gold": 8}], "x": 10}
    with pytest.raises(
        AssertionError, match=r"party\[0\].hp: expected 59, observed 58"
    ):
        _compare(expected, actual, tmp_path / "failure.json")
    report = json.loads((tmp_path / "failure.json").read_bytes())
    assert report["field"] == "party[0].hp"
    assert report["expected"] == 59 and report["observed"] == 58
    assert "test_level_seven" in report["reproduce"]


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
    source = Path("tests/fixtures/experienced-six.json")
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
                actual = _observed_party(report.get("party"))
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
                _compare(wanted, observed, evidence / f"launch-{index}-failure.json")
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
    _compare(reports[0], reports[1], evidence / "repeat-failure.json")
    wrong = deepcopy(reports[0])
    wrong["party"][0]["hp"] += 1
    command = "SORCERY_DEMO_MISMATCH=1 " + REPRODUCE
    failure = evidence / "deliberate-mismatch.json"
    if os.environ.get("SORCERY_DEMO_MISMATCH") == "1":
        _compare(wrong, reports[1], failure, command)
    with pytest.raises(AssertionError, match=r"party\[0\].hp: expected"):
        _compare(wrong, reports[1], failure, command)
    mismatch = json.loads(failure.read_bytes())
    assert mismatch["expected"] == fixture["party"][0]["hp"] + 1
    assert mismatch["observed"] == fixture["party"][0]["hp"]
    assert mismatch["reproduce"] == command
