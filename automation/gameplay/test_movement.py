"""Observe real dungeon movement and the displayed compass on private X11."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

import pytest

from sorcery_test.adapters.process import GameProcess, launch
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.tools import run
from sorcery_test.application.session import Session

DIRECTIONS = ("NORTH", "EAST", "SOUTH", "WEST")


def _observe(game: GameProcess, log: Path, turn: int) -> dict[str, object]:
    deadline = game.now() + 5
    prefix = "HANDOFF " if turn == 0 else "MOVEMENT "
    while game.now() < deadline:
        lines = log.read_text(errors="replace").splitlines(keepends=True)
        for line in reversed(lines):
            if line.startswith(prefix) and line.endswith("\n"):
                report: dict[str, object] = json.loads(line.removeprefix(prefix))
                if report["turn"] == turn:
                    return report
                break
        game.screen()
        game.pause(0.05)
    pytest.fail(f"No {prefix.strip()} for turn {turn} on {game.screen()}; see {log}")


def _direction(pixels: bytes) -> str:
    # The arrowhead narrows toward its tip; its opposite end is a flat shaft.
    assert len(pixels) == 68 * 68
    rows = [pixels[i : i + 68] for i in range(0, len(pixels), 68)]
    columns = [pixels[i::68] for i in range(68)]

    def taper(lines: list[bytes]) -> int:
        widths = [line.count(255) for line in lines if any(line)]
        if len(widths) < 40:
            return 0
        return widths[5] - widths[-6]

    dx, dy = taper(columns), taper(rows)
    if max(abs(dx), abs(dy)) < 10:
        return "UNKNOWN"
    if abs(dx) > abs(dy):
        return "EAST" if dx > 0 else "WEST"
    return "SOUTH" if dy > 0 else "NORTH"


def _compass(window: str, env: dict[str, str], path: Path, expected: str) -> None:
    # The movement report can precede presentation of the next frame.
    for _ in range(12):
        run(
            [
                "magick",
                "import",
                "-window",
                window,
                "-crop",
                "68x68+920+38",
                "+repage",
                path,
            ],
            env=env,
        )
        pixels = run(
            [
                "magick",
                path,
                "-colorspace",
                "gray",
                "-threshold",
                "35%",
                "-depth",
                "8",
                "gray:-",
            ],
            capture=True,
        )
        observed = _direction(pixels)
        if observed == expected:
            return
        GameProcess.pause(0.05)
    assert observed == expected, path


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Requires private Xvfb")
@pytest.mark.parametrize(
    ("depth", "x", "y", "wall"),
    [(-7, 10, 7, "SOUTH"), (-1, 2, 1, "NORTH"), (-7, 5, 1, "EAST"), (-1, 1, 1, "WEST")],
)
@pytest.mark.parametrize("initial", DIRECTIONS)
def test_movement(depth: int, x: int, y: int, wall: str, initial: str) -> None:
    build = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    runs = (build / "movement").resolve()
    runs.mkdir(parents=True, exist_ok=True)
    evidence = Path(
        tempfile.mkdtemp(prefix=f"level{-depth}-{x}-{y}-{initial}-", dir=runs)
    )
    log = evidence / "game.log"
    scenario = ScenarioSession(build, Path("scenarios/parties/experienced-six.json"))
    with scenario.prepare(automated=True) as prepared:
        root, env = prepared.root, prepared.environment
        env.update(
            SORCERY_EXPEDITION=str(root), SORCERY_HANDOFF="1", SORCERY_TEST_SEED="12345"
        )
        config = root / "cfg/config.ini"
        text = config.read_text()
        for key, value in (
            ("depth", depth),
            ("x", x),
            ("y", y),
            ("dir", DIRECTIONS.index(initial)),
        ):
            text, count = re.subn(
                rf"(?m)^quick_start_{key}\s*=.*$", f"quick_start_{key} = {value}", text
            )
            assert count == 1
        config.write_text(text)
        with launch(root, log, env, "--start-engine", "--go-to") as game:
            Session(game).expect("ENGINE")
            window = (
                run(
                    ["xdotool", "search", "--onlyvisible", "--name", "^Sorcery$"],
                    env=env,
                    capture=True,
                )
                .decode()
                .strip()
            )
            run(["xdotool", "windowfocus", window, "mousemove", "0", "0"], env=env)
            start = (x, y)
            vertical = wall in ("EAST", "WEST")
            destination = (x, y + 1) if vertical else (x + 1, y)
            outward, inward = ("NORTH", "SOUTH") if vertical else ("EAST", "WEST")
            route = [("", "start", start, initial)]
            facing = DIRECTIONS.index(initial)
            while DIRECTIONS[facing] != outward:
                facing = (facing + 1) % 4
                route.append(("Right", "right", start, DIRECTIONS[facing]))
            route.extend(
                [
                    ("Up", "forward", destination, outward),
                    ("Down", "backward", start, outward),
                    ("Up", "forward", destination, outward),
                    ("x", "around", destination, inward),
                    ("Up", "forward", start, inward),
                    ("Left", "left", start, wall)
                    if wall in ("SOUTH", "EAST")
                    else ("Right", "right", start, wall),
                    ("Up", "forward", start, wall),
                ]
            )
            for turn, (key, action, position, direction) in enumerate(route):
                if key:
                    run(["xdotool", "key", "--delay", "160", key], env=env)
                state = _observe(game, log, turn)
                assert [state[k] for k in ("depth", "x", "y", "facing")] == [
                    depth,
                    *position,
                    direction,
                ], (turn, key, log)
                if key:
                    assert state["action"] == action
                    assert state["moved"] == (position != route[turn - 1][2])
                _compass(window, env, evidence / f"{turn}-{action}.png", direction)
