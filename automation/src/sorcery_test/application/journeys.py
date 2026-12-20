"""Exercise player journeys through the same input and screen checks as replay."""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Protocol, Self, final

from sorcery_test.domain.session import JourneyError

_SELECT_SECOND = "Down Return"
_CHEST_DIALOG = "CHEST:dialog"


class Driver(Protocol):
    """Provide input, observations and save checks for one disposable journey."""

    def start(self, *args: str) -> AbstractContextManager[None]:
        """Launch a game with the same private saves across restarts."""
        ...

    def send(self, event: str) -> None:
        """Record and deliver an input event."""
        ...

    def expect(self, screen: str) -> None:
        """Wait for the requested screen to settle."""
        ...

    def capture(self, name: str) -> None:
        """Save a named screenshot."""
        ...

    def roster(self, stage: str) -> None:
        """Check saved characters at a scenario checkpoint."""
        ...

    def saved(self, path: str) -> None:
        """Check that a save was written."""
        ...

    def disable_trap(self) -> None:
        """Make the scenario chest safe to open."""
        ...

    def compass(self) -> bytes:
        """Return the visible compass for comparison."""
        ...

    def console(self) -> None:
        """Exercise the developer console."""
        ...

    def pause(self, seconds: float) -> None:
        """Allow timed events to finish."""
        ...


@final
class Journey:
    """Keep the same driver and disposable saves across all game launches."""

    _driver: Driver

    def __new__(cls, driver: Driver) -> Self:
        """Bind the journey to its input and observation driver."""
        self = super().__new__(cls)
        self._driver = driver
        return self

    def run(self, *, full: bool) -> None:
        """Run a castle smoke test or continue through town, dungeon and reference.

        Raises:
            JourneyError: A transition, saved result or visual check failed.
        """
        with self._driver.start():
            self._driver.capture("empty-menu" if full else "mainmenu")
            self._key("MAINMENU:dialog")
            self._driver.capture("confirm")
            self._key("CASTLE")
            self._driver.capture("town")
            self._driver.saved("characters/1.json")
            if not full:
                self._quit(from_castle=True)
                return
            self._town()
        self._driver.saved("game.json")
        with self._driver.start():
            # Both menu references show Continue Game enabled.
            self._driver.capture("mainmenu")
            self._driver.send("windowsize --sync GAME 1280 720")
            self._driver.pause(1)
            self._driver.capture("wide")
            self._driver.send("windowsize --sync GAME 1028 600")
            self._driver.pause(1)
            self._key("CASTLE", _SELECT_SECOND)
            self._driver.capture("continued")
            self._driver.roster("continued")
            self._quit(from_castle=True)
        self._driver.disable_trap()
        with self._driver.start("--start-engine"):
            self._maze()
        with self._driver.start("--debug", "--profile"):
            self._reference()

    def _key(self, screen: str, keys: str = "Return") -> None:
        self._driver.send(f"key --delay 160 {keys}")
        self._driver.expect(screen)

    def _click(self, x: int, y: int, screen: str = "", *, repeat: int = 1) -> None:
        self._driver.send(
            f"mousemove --window GAME {x} {y} sleep 0.25 "
            f"click --repeat {repeat} --delay 160 1"
        )
        self._driver.send("mousemove 0 0")
        if screen:
            self._driver.expect(screen)

    def _quit(self, *, from_castle: bool = False) -> None:
        if from_castle:
            self._key("CASTLE:dialog", "Escape")
            self._key("MAINMENU")
        self._key("MAINMENU:dialog", "Escape")
        self._driver.send("key Return")

    def _shop(self) -> None:
        self._key("STORE")
        self._key("BUY")
        self._driver.roster("before")
        self._key("BUY")
        self._driver.roster("bought")
        self._key("STORE", "Escape")
        self._click(510, 220, "SELL")
        self._key("SELL")
        self._driver.roster("sold")
        self._key("STORE", "Escape")
        self._key("SHOP", "Escape")

    def _party(self) -> None:
        self._click(360, 470, "INSPECT")
        for x in (310, 441, 510, 220):
            self._click(x, 166, "INSPECT")
        self._click(350, 452, "INSPECT:dialog")
        self._key("INSPECT:dialog")
        self._click(480, 282, "INSPECT")
        self._driver.roster("traded")
        self._click(780, 480, "CASTLE")
        self._click(510, 198, "TAVERN")
        for y, screen, stage in ((219, "REMOVE", "removed"), (198, "ADD", "rejoined")):
            self._click(510, y, screen)
            self._key(screen)
            self._driver.roster(stage)
            self._key("TAVERN", "Escape")
        self._click(510, 240, "REORDER")
        self._driver.capture("order")
        self._key("TAVERN", "Escape")
        self._key("CASTLE", "Escape")

    def _recruit(self) -> None:
        self._key("TRAINING")
        self._driver.capture("training")
        self._key("CREATE_NAME")
        self._click(500, 302)
        self._driver.send("type --delay 100 Thalia")
        self._click(651, 302, "CREATE_RACE")
        self._key("CREATE_ALIGNMENT")
        self._key("CREATE_CLASS")
        for y in (250, 299, 317):
            self._click(490, y, repeat=12)
        self._click(640, 230, "CREATE_CONFIRM")
        self._driver.capture("candidate")
        self._click(674, 504, "TRAINING")
        self._driver.roster("created")
        self._click(510, 315, "ROSTER")
        self._key("INSPECT")
        for screen in ("ROSTER", "TRAINING", "EDGEOFTOWN", "CASTLE"):
            self._key(screen, "Escape")

    def _town(self) -> None:
        self._key("TAVERN")
        self._driver.capture("tavern")
        self._key("CASTLE", "Escape")
        for y, screen in (
            (219, "INN"),
            (240, "SHOP"),
            (261, "TEMPLE"),
            (282, "EDGEOFTOWN"),
        ):
            self._driver.send(f"mousemove --window GAME 510 {y} sleep 0.3 click 1")
            self._driver.send("mousemove 0 0")
            self._driver.expect(screen)
            self._driver.capture(screen)
            if screen == "INN":
                self._key("STAY")
                self._key("NOLEVELUP")
                self._driver.capture("rest")
                self._key("INN", "Escape")
            if screen == "SHOP":
                self._shop()
            if screen != "EDGEOFTOWN":
                self._key("CASTLE", "Escape")
            if screen == "SHOP":
                self._party()
        self._recruit()
        self._click(510, 282, "EDGEOFTOWN")
        self._key("EDGEOFTOWN", "F1")
        self._key("EDGEOFTOWN", "Escape")
        self._click(510, 282, "EDGEOFTOWN:dialog")
        self._key("EDGEOFTOWN", "Escape")
        self._click(510, 282, "EDGEOFTOWN:dialog")
        self._click(435, 318, "MAINMENU")
        self._quit()

    def _chest(self) -> None:
        self._key("CHEST", "F8")
        self._driver.capture("chest")
        self._key(_CHEST_DIALOG)
        self._key("CHEST", "Escape")
        self._click(370, 112, _CHEST_DIALOG)
        self._click(480, 299, "CHEST")
        self._driver.pause(1)
        self._click(510, 112, _CHEST_DIALOG)
        self._click(480, 259, _CHEST_DIALOG)
        self._key("CHEST", "Escape")
        self._click(650, 112, _CHEST_DIALOG)
        self._click(480, 299, _CHEST_DIALOG)
        self._driver.capture("trap-selection")
        self._key("CHEST", "Escape")
        self._key("ENGINE", "Escape")
        self._key("CHEST", "F8")
        self._click(225, 112, _CHEST_DIALOG)
        self._key("ENGINE")

    def _maze(self) -> None:
        self._key("ENGINE", "Escape")
        self._driver.capture("maze")
        self._driver.send("key F9")
        self._driver.pause(1)
        self._driver.saved("states/save_state.b64")
        north = self._driver.compass()
        self._driver.send("key Right")
        self._driver.pause(1)
        if north == self._driver.compass():
            raise JourneyError("Turn did not change compass")
        self._driver.send("key F10")
        self._driver.pause(1)
        if north != self._driver.compass():
            raise JourneyError("Quickload did not restore compass")
        self._key("AUTOMAP", "m")
        self._driver.capture("automap")
        self._key("ENGINE", "Escape")
        self._key("ENGINE", "F1")
        self._driver.capture("help")
        for event in ("F1", "Up", "Up", "Left", "Up"):
            self._key("ENGINE", event)
        self._driver.capture("blocked")
        for event in ("Right", "Down", "x"):
            self._key("ENGINE", event)
        self._key("ENGINE:dialog", "Up")
        self._key("ENGINE", "Escape")
        self._chest()
        self._driver.pause(9)
        self._key("ENGINE:dialog", "Escape")
        self._driver.capture("camp")
        self._key("CASTLE", "Down Down Down Return")
        self._quit(from_castle=True)

    def _reference(self) -> None:
        self._driver.console()
        self._click(510, 481, "OPTIONS")
        self._key("MAINMENU", "Escape")
        self._click(510, 502, "COMPENDIUM")
        self._key("ATLAS")
        self._key("ATLAS", _SELECT_SECOND)
        self._driver.capture("atlas")
        self._key("COMPENDIUM", "Escape")
        self._key("BESTIARY", _SELECT_SECOND)
        self._key("COMPENDIUM", "Escape")
        for y, screen in ((308, "MUSEUM"), (329, "SPELLBOOK")):
            self._click(510, y, screen)
            self._key("COMPENDIUM", "Escape")
        self._key("MAINMENU", "Escape")
        self._click(510, 524, "LICENSE")
        self._key("MAINMENU", "Escape")
        self._quit()
