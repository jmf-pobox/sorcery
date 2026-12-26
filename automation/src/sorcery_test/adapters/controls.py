"""Deliver ordinary keys and party-panel clicks to a private X11 game."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, final

from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.tools import run
from sorcery_test.application.session import Session
from sorcery_test.domain.session import JourneyError


@final
@dataclass(frozen=True, slots=True)
class Controls:
    """Bind every input and screenshot to a single private game window."""

    _game: GameProcess
    _env: dict[str, str]
    _window: str
    reports: Observations

    @classmethod
    def connect(
        cls, game: GameProcess, env: dict[str, str], reports: Observations
    ) -> Controls:
        """Find the sole Sorcery window and verify its process before focusing it."""
        if not env.get("DISPLAY") or env.get("SDL_VIDEODRIVER") != "x11":
            raise JourneyError("Expected private Xvfb")
        Session(game).expect("ENGINE")
        window = (
            run(
                ["xdotool", "search", "--onlyvisible", "--name", "^Sorcery$"],
                env=env,
                capture=True,
                timeout=5,
            )
            .decode()
            .strip()
        )
        if not window.isdigit():
            raise JourneyError("Expected one Sorcery window")
        owner = run(
            ["xdotool", "getwindowpid", window], env=env, capture=True, timeout=5
        )
        reports.expect("window PID", game.pid, int(owner))
        controls = cls(game, env, window, reports)
        controls._send("windowfocus", window, "mousemove", "0", "0")
        return controls

    def _send(self, *args: str) -> None:
        self._game.screen()
        run(["xdotool", *args], env=self._env, timeout=5)

    def capture(self, name: str) -> None:
        """Keep a screenshot in this test's evidence directory."""
        run(
            [
                "magick",
                "import",
                "-window",
                self._window,
                self.reports.directory / f"{name}.png",
            ],
            env=self._env,
            timeout=8,
        )

    def screen(self, expected: str) -> None:
        """Wait for the requested screen and retain its actual name on timeout."""
        try:
            Session(self._game).expect(expected)
        except JourneyError:
            self.reports.failure("screen", expected, self._game.screen())
            raise

    def key(self, action: str, name: str) -> int:
        """Send one keysym, never an arbitrary xdotool command."""
        if not re.fullmatch(r"[A-Za-z0-9_]+", name):
            raise ValueError("Expected one key name")
        offset = self.reports.begin(action, "key", name)
        self._send("key", "--delay", "160", name)
        return offset

    def move(self, action: str, key: str, expected: str) -> dict[str, Any]:
        """Require the native movement report corresponding to this key."""
        offset = self.key(action, key)
        actual = self.reports.read(self._game, "MOVEMENT", offset)
        self.reports.expect("action", expected, actual["action"])
        return actual

    def click(self, action: str, x: int, y: int) -> int:
        """Click inside the verified game window and return the report offset."""
        offset = self.reports.begin(action, "click", str(x), str(y))
        self._send(
            "mousemove",
            "--window",
            self._window,
            str(x),
            str(y),
            "sleep",
            "0.2",
            "click",
            "1",
            "mousemove",
            "0",
            "0",
        )
        return offset

    def inspect(self, slot: int) -> dict[str, Any]:
        """Click a numbered row in the standard 1028 by 600 party panel."""
        if type(slot) is not int or not 1 <= slot <= 6:
            raise ValueError("Expected party slot 1 through 6")
        offset = self.click(f"inspect_member({slot})", 340, 470 + (slot - 1) * 17)
        self.screen("INSPECT")
        result = self.reports.read(self._game, "INSPECTION", offset)
        self.reports.expect("slot", slot, result["slot"])
        self.capture(f"inspect-{slot}")
        return result

    def raw(self, name: str) -> dict[str, Any]:
        """Drain a raw movement before another key can claim its report."""
        action = f"press_key({name})"
        movements = {
            "Right": "right",
            "d": "right",
            "r": "right",
            "Left": "left",
            "a": "left",
            "l": "left",
            "x": "around",
            "Up": "forward",
            "w": "forward",
            "f": "forward",
            "Down": "backward",
            "z": "backward",
        }
        if self._game.screen() == "ENGINE" and name in movements:
            return self.move(action, name, movements[name])
        self.key(action, name)
        return {}

    def finish(self) -> None:
        """Request shutdown without additional game actions or save writes."""
        self._game.stop()
