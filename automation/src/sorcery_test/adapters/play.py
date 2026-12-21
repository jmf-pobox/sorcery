"""Run named player actions through the same game as interactive scenarios."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager, suppress
from copy import deepcopy
from pathlib import Path
from typing import Any, Self, final

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import launch
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.variations import load_scenario
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import Trace
from sorcery_test.domain.variation import Scenario


@final
class Game:
    """Drive a live expedition with player input and check native observations."""

    _controls: Controls
    _initial: dict[str, Any]
    _state: dict[str, Any]
    _hero: dict[str, Any]

    def __new__(cls, controls: Controls, initial: dict[str, Any]) -> Self:
        """Bind the initial observation to this test run."""
        self = super().__new__(cls)
        self._controls = controls
        self._initial = initial
        self._state = initial
        self._hero = {}
        return self

    @property
    def initial(self) -> dict[str, Any]:
        """Return an independent copy of the first controllable state."""
        return deepcopy(self._initial)

    @property
    def evidence(self) -> Path:
        """Return the directory containing the resolved scenario and observations."""
        return self._controls.reports.directory

    def turn_right(self) -> None:
        """Press Right and observe the resulting turn."""
        self._state = self._controls.move("turn_right", "Right", "right")

    def turn_left(self) -> None:
        """Press Left and observe the resulting turn."""
        self._state = self._controls.move("turn_left", "Left", "left")

    def turn_around(self) -> None:
        """Press X and observe the resulting turn."""
        self._state = self._controls.move("turn_around", "x", "around")

    def walk_forward(self) -> None:
        """Press Up and observe whether the map permitted the step."""
        self._state = self._controls.move("walk_forward", "Up", "forward")

    def walk_backward(self) -> None:
        """Press Down and observe whether the map permitted the step."""
        self._state = self._controls.move("walk_backward", "Down", "backward")

    def inspect_member(self, slot: int) -> None:
        """Click the one-based party row and read the displayed character."""
        self._hero = self._controls.inspect(slot)

    def close_inspection(self) -> None:
        """Press Escape to return to the maze."""
        self._controls.key("close_inspection", "Escape")
        self._controls.screen("ENGINE")
        self._hero = {}

    def press_key(self, name: str) -> None:
        """Send a raw navigation key and invalidate earlier observations."""
        self._state = self._controls.raw(name)
        self._hero = {}

    def expect_screen(self, name: str) -> None:
        """Wait for a screen named by the native frame trace."""
        self._controls.screen(name)

    def expect_facing(self, direction: str) -> None:
        """Check the last observed compass direction."""
        self._controls.reports.expect("facing", direction, self._state.get("facing"))

    def expect_level(self, floor: int) -> None:
        """Check a positive floor number such as 7 for B7."""
        self._controls.reports.expect("depth", -floor, self._state.get("depth"))

    def expect_position(self, x: int, y: int) -> None:
        """Check both coordinates of the last observed square."""
        self._controls.reports.expect("x", x, self._state.get("x"))
        self._controls.reports.expect("y", y, self._state.get("y"))

    def expect_moved(self, moved: bool) -> None:
        """Check whether the last movement changed the party's square."""
        self._controls.reports.expect("moved", moved, self._state.get("moved"))

    def expect_party_size(self, size: int) -> None:
        """Check the party size at the first controllable turn."""
        self._controls.reports.expect("party size", size, len(self._initial["party"]))

    def expect_member(self, name: str, **fields: object) -> None:
        """Check the inspected hero's name and requested properties."""
        self._controls.reports.expect("name", name, self._hero.get("name"))
        for field, value in fields.items():
            if field not in self._hero:
                raise ValueError(f"No inspected field {field}")
            self._controls.reports.expect(field, value, self._hero[field])

    def expect_inventory(self, *items: str) -> None:
        """Check the inspected pack's complete ordered list of item types."""
        actual = [i["type"] for i in self._hero["inventory"]] if self._hero else None
        self._controls.reports.expect("inventory", list(items), actual)


@contextmanager
def start(source: str | Path | Scenario, *, seed: int = 12345) -> Iterator[Game]:
    """Start the built Linux game on private Xvfb and retain evidence after exit."""
    if sys.platform != "linux":
        raise JourneyError("Scripted gameplay requires Linux and private Xvfb")
    scenario = source if isinstance(source, Scenario) else load_scenario(source)
    seed = Trace.parse_seed(str(seed))
    out = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix")).resolve()
    runs = out / "actions"
    runs.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(dir=runs))
    (directory / "resolved.json").write_text(scenario.resolve())
    reports = Observations(directory, scenario.name, seed)
    with ExitStack() as resources:
        controls = None
        try:
            prepared = resources.enter_context(
                ScenarioSession(out, scenario).prepare(automated=True)
            )
            root, env = prepared.root, prepared.environment
            env.update(
                SORCERY_HANDOFF="1",
                SORCERY_TEST_SEED=str(seed),
                SORCERY_EXPEDITION=str(root),
            )
            child = resources.enter_context(
                launch(root, reports.log, env, "--start-engine", "--go-to")
            )
            initial = reports.read(child, "HANDOFF")
            controls = Controls.connect(child, env, reports)
            controls.capture("start")
            yield Game(controls, initial)
            controls.finish()
        except Exception as error:
            reports.failure("execution", "successful action", str(error))
            error.add_note(f"Scenario {scenario.name}; evidence: {directory}")
            if controls:
                with suppress(OSError, JourneyError, subprocess.SubprocessError):
                    controls.capture("failure")
            raise
