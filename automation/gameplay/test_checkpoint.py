"""Capture a real exploration turn, then replay it in another process."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.tools import run
from sorcery_test.application.session import Session

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required"),
]


def _wait(game: GameProcess, log: Path, prefix: str, count: int = 1) -> str:
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        lines = [
            line
            for line in log.read_text(errors="replace").splitlines(keepends=True)
            if line.startswith(prefix) and line.endswith("\n")
        ]
        if len(lines) >= count:
            return lines[count - 1].removeprefix(prefix).strip()
        game.screen()
        game.pause(0.05)
    pytest.fail(f"Missing {prefix} on {game.screen()}; see {log}")


def _notice(
    window: str, env: dict[str, str], path: Path, *, visible: bool = True
) -> None:
    """Check the rendered letters against the expected message above the menu."""
    # The camp dialog dims the message, so its pixels differ from the automap.
    reference = Path("automation/gameplay/visual/checkpoints") / path.name
    expected = (
        run(["magick", reference, "-depth", "8", "gray:-"], capture=True)
        if visible
        else b""
    )
    # A log line can precede presentation. Wait for a positive match, but never
    # let the two-second expiry mask a failure to dismiss on movement.
    deadline = time.monotonic() + 1
    while True:
        run(["magick", "import", "-window", window, path], env=env)
        if visible and _text_pixels(path, len(expected) // 28) == expected:
            return
        if not visible and not _has_notice(path):
            return
        if not visible or time.monotonic() >= deadline:
            pytest.fail(f"Expected notice visible={visible}; see {path}")
        time.sleep(0.05)


def _text_pixels(path: Path, width: int) -> bytes:
    """Crop the centered text, excluding the changing maze and menu behind it."""
    return run(
        [
            "magick",
            path,
            "-crop",
            f"{width}x28+{514 - width // 2}+118",
            "+repage",
            "-colorspace",
            "gray",
            "-threshold",
            "45%",
            "-depth",
            "8",
            "gray:-",
        ],
        capture=True,
    )


def _has_notice(path: Path) -> bool:
    pixels = run(
        [
            "magick",
            path,
            "-crop",
            "200x120+414+72",
            "+repage",
            "-colorspace",
            "gray",
            "-threshold",
            "65%",
            "-depth",
            "8",
            "gray:-",
        ],
        capture=True,
    )
    # Top and bottom borders are continuous; lettering lies between them.
    widths = [
        row.count(255)
        for row in (pixels[i : i + 200] for i in range(0, len(pixels), 200))
    ]
    borders = [y for y, width in enumerate(widths) if width >= 195]
    framed = bool(borders) and borders[-1] - borders[0] >= 40
    lettering = any(15 < width < 170 for width in widths[45:75])
    return framed and lettering


def _play(root: Path, resume: bool) -> tuple[dict[str, object], list[str]]:
    log = root / ("resume.log" if resume else "capture.log")
    with private_display(root) as env, log.open("wb") as output:
        env.update(
            SORCERY_HANDOFF="1",
            SORCERY_TEST_SEED="12345",
            SORCERY_TEST_CHECKPOINT_DIR=str(root),
        )
        args = ["nix", "run", ".#level-seven"]
        if resume:
            args.extend(["--", "resume"])
        child = subprocess.Popen(
            args,
            env=os.environ | env,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        game = GameProcess(child, log)
        session = Session(game)

        def key(keys: str, screen: str = "ENGINE") -> None:
            run(["xdotool", "key", "--delay", "160", *keys.split()], env=env)
            session.expect(screen)

        try:
            session.expect("ENGINE")
            window = (
                run(
                    ["xdotool", "search", "--onlyvisible", "--name", "^Sorcery$"],
                    env=env,
                    capture=True,
                )
                .decode()
                .strip()
            )
            run(["xdotool", "windowfocus", window], env=env)
            if not resume:
                key("Up")
                key("Escape", "ENGINE:dialog")
                key("F6", "ENGINE:dialog")
                assert "stable" in _wait(game, log, "CHECKPOINT_REJECTED ")
                assert not (root / "exploration.bin").exists()
                _notice(window, env, root / "camp-rejected.png")
                key("Return", "INSPECT")
                run(
                    ["magick", "import", "-window", window, root / "before.png"],
                    env=env,
                )
                # Pool all six heroes' gold with Gareth using the actual menu.
                run(
                    [
                        "xdotool",
                        "mousemove",
                        "--window",
                        window,
                        "490",
                        "452",
                        "sleep",
                        "0.25",
                        "click",
                        "1",
                        "sleep",
                        "0.25",
                        "mousemove",
                        "0",
                        "0",
                    ],
                    env=env,
                )
                session.expect("INSPECT:dialog")
                run(
                    ["magick", "import", "-window", window, root / "after.png"], env=env
                )
                key("Escape")
                # A directory at the destination makes the final rename fail.
                path = root / "exploration.bin"
                path.mkdir()
                key("F6")
                assert _wait(game, log, "CHECKPOINT_REJECTED ", 2)
                _notice(window, env, root / "write-failed.png")
                path.rmdir()
                key("F6 F6")
                assert _wait(game, log, "CHECKPOINT_SAVED ", 2) == "turn=1"
                state = json.loads(_wait(game, log, "CAPTURE "))
                assert (root / "exploration.bin").is_file()
            else:
                state = json.loads(_wait(game, log, "HANDOFF "))
            assert [h["gold"] for h in state["party"]] == [802, 0, 0, 0, 0, 0]
            assert state["item_details"]["1"][3]["name"].strip()
            assert (state["depth"], state["x"], state["y"], state["turn"]) == (
                -7,
                11,
                7,
                1,
            )
            assert state["room_count"] == 36 and len(state["occupied"]) == 9
            assert [11, 7] in state["explored"]["-7"]
            state.pop("elapsed_ms", None)
            _notice(window, env, log.with_suffix(".png"))
            offset = len(log.read_bytes())
            key("x")
            _notice(window, env, root / "dismissed.png", visible=False)
            key("Up")
            key("Left")
            key("Up")
            trace = [
                line
                for line in log.read_bytes()[offset:].decode().splitlines()
                if line.startswith(("MOVEMENT ", "ENCOUNTER_ROLL "))
            ]
            assert sum(line.startswith("ENCOUNTER_ROLL ") for line in trace) == 4
            assert sum(line.startswith("MOVEMENT ") for line in trace) == 4
            assert json.loads(trace[-1].removeprefix("MOVEMENT "))["turn"] == 5
            key("m", "AUTOMAP")
            saved = (root / "exploration.bin").read_bytes()
            key("F6", "AUTOMAP")
            assert "stable" in _wait(
                game, log, "CHECKPOINT_REJECTED ", 1 if resume else 3
            )
            _notice(window, env, root / "map-rejected.png")
            assert (root / "exploration.bin").read_bytes() == saved
            if resume:
                game.pause(2.1)
                _notice(window, env, root / "expired.png", visible=False)
            key("Escape")
            key("Escape", "ENGINE:dialog")
            run(
                [
                    "xdotool",
                    "mousemove",
                    "--window",
                    window,
                    "510",
                    "339",
                    "sleep",
                    "0.25",
                    "click",
                    "1",
                    "mousemove",
                    "0",
                    "0",
                ],
                env=env,
            )
            session.expect("CASTLE")
            key("Escape", "CASTLE:dialog")
            key("Return", "MAINMENU")
            key("Escape", "MAINMENU:dialog")
            run(["xdotool", "key", "Return"], env=env)
            assert child.wait(timeout=20) == 0
            return state, trace
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()


def test_quiet_checkpoint(tmp_path: Path) -> None:
    """A normal save and an unavailable action need only an on-screen notice."""
    log = tmp_path / "quiet.log"
    with private_display(tmp_path) as env, log.open("wb") as output:
        env.update(SORCERY_HANDOFF="0", SORCERY_TEST_CHECKPOINT_DIR=str(tmp_path))
        child = subprocess.Popen(
            ["sorcery-test", "level-seven"],
            env=os.environ | env,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            session = Session(GameProcess(child, log))
            session.expect("ENGINE")
            window = (
                run(
                    ["xdotool", "search", "--onlyvisible", "--name", "^Sorcery$"],
                    env=env,
                    capture=True,
                )
                .decode()
                .strip()
            )
            run(["xdotool", "windowfocus", window, "key", "F6"], env=env)
            _notice(window, env, tmp_path / "capture.png")
            assert (tmp_path / "exploration.bin").is_file()
            run(["xdotool", "key", "Escape"], env=env)
            session.expect("ENGINE:dialog")
            run(["xdotool", "key", "F6"], env=env)
            _notice(window, env, tmp_path / "camp-rejected.png")
            for keys, screen in (
                ("Down Down Down Return", "CASTLE"),
                ("Escape", "CASTLE:dialog"),
                ("Return", "MAINMENU"),
                ("Escape", "MAINMENU:dialog"),
            ):
                run(["xdotool", "key", "--delay", "160", *keys.split()], env=env)
                session.expect(screen)
            run(["xdotool", "key", "Return"], env=env)
            assert child.wait(timeout=20) == 0
            lines = log.read_text(errors="replace").splitlines()
            assert not [
                line
                for line in lines
                if line.startswith(("F6 saves", "CHECKPOINT_", "CAPTURE "))
            ]
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()


def test_checkpoint() -> None:
    evidence = Path("build/nix/checkpoints").resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=evidence))
    original = _play(root, False)
    assert _play(root, True) == original
    path = root / "exploration.bin"
    payload = path.read_bytes()
    header, rest = payload.split(b"\n", 1)
    version, build, seed = header.split()
    assert version == b"SORCERY-EXPLORATION-2"
    for invalid in (
        b" ".join((b"SORCERY-EXPLORATION-1", build, seed)) + b"\n" + rest,
        b"OLD" + payload[3:],
        b" ".join((version, b"wrong-build", seed)) + b"\n" + rest,
        payload[:-10],
    ):
        path.write_bytes(invalid)
        with private_display(root) as env:
            env.update(SORCERY_HANDOFF="1", SORCERY_TEST_CHECKPOINT_DIR=str(root))
            result = subprocess.run(
                ["sorcery-test", "level-seven", "resume"],
                env=os.environ | env,
                capture_output=True,
                timeout=60,
                check=False,
            )
            assert result.returncode == 1
            assert (
                b"checkpoint" in result.stderr and b"FRAME ENGINE" not in result.stderr
            )
            assert path.read_bytes() == invalid
    path.write_bytes(payload)
