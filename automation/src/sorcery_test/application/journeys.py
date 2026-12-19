"""Exercise player journeys through the same input and screen checks as replay."""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Protocol

from sorcery_test.domain.session import JourneyError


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


def key(d: Driver, screen: str, keys: str = "Return") -> None:
    """Press keys and wait for the resulting screen."""
    d.send(f"key --delay 160 {keys}")
    d.expect(screen)


def click(d: Driver, x: int, y: int, screen: str = "", *, repeat: int = 1) -> None:
    """Click in window coordinates and move the pointer away from the controls."""
    d.send(
        f"mousemove --window GAME {x} {y} sleep 0.25 "
        f"click --repeat {repeat} --delay 160 1"
    )
    d.send("mousemove 0 0")
    if screen:
        d.expect(screen)


def quit_menu(d: Driver) -> None:
    """Confirm exit from the main menu."""
    key(d, "MAINMENU:dialog", "Escape")
    d.send("key Return")


def leave(d: Driver) -> None:
    """Leave the castle and shut down through the main menu."""
    key(d, "CASTLE:dialog", "Escape")
    key(d, "MAINMENU")
    quit_menu(d)


def shop(d: Driver) -> None:
    """Check saved stock purchases and sales at Boltac's shop."""
    key(d, "STORE")
    key(d, "BUY")
    d.roster("before")
    key(d, "BUY")
    d.roster("bought")
    key(d, "STORE", "Escape")
    click(d, 510, 220, "SELL")
    key(d, "SELL")
    d.roster("sold")
    key(d, "STORE", "Escape")
    key(d, "SHOP", "Escape")


def party(d: Driver) -> None:
    """Trade an item and remove, rejoin and reorder party members."""
    click(d, 360, 470, "INSPECT")
    for x in (310, 441, 510, 220):
        click(d, x, 166, "INSPECT")
    click(d, 350, 452, "INSPECT:dialog")
    key(d, "INSPECT:dialog")
    click(d, 480, 282, "INSPECT")
    d.roster("traded")
    click(d, 780, 480, "CASTLE")
    click(d, 510, 198, "TAVERN")
    for y, screen, stage in ((219, "REMOVE", "removed"), (198, "ADD", "rejoined")):
        click(d, 510, y, screen)
        key(d, screen)
        d.roster(stage)
        key(d, "TAVERN", "Escape")
    click(d, 510, 240, "REORDER")
    d.capture("order")
    key(d, "TAVERN", "Escape")
    key(d, "CASTLE", "Escape")


def recruit(d: Driver) -> None:
    """Create Thalia and inspect the saved recruit through the roster."""
    key(d, "TRAINING")
    d.capture("training")
    key(d, "CREATE_NAME")
    click(d, 500, 302)
    d.send("type --delay 100 Thalia")
    click(d, 651, 302, "CREATE_RACE")
    key(d, "CREATE_ALIGNMENT")
    key(d, "CREATE_CLASS")
    for y in (250, 299, 317):
        click(d, 490, y, repeat=12)
    click(d, 640, 230, "CREATE_CONFIRM")
    d.capture("candidate")
    click(d, 674, 504, "TRAINING")
    d.roster("created")
    click(d, 510, 315, "ROSTER")
    key(d, "INSPECT")
    for screen in ("ROSTER", "TRAINING", "EDGEOFTOWN", "CASTLE"):
        key(d, screen, "Escape")


def town(d: Driver) -> None:
    """Visit town services, test cancellation and save before restarting."""
    key(d, "TAVERN")
    d.capture("tavern")
    key(d, "CASTLE", "Escape")
    for y, screen in (
        (219, "INN"),
        (240, "SHOP"),
        (261, "TEMPLE"),
        (282, "EDGEOFTOWN"),
    ):
        d.send(f"mousemove --window GAME 510 {y} sleep 0.3 click 1")
        d.send("mousemove 0 0")
        d.expect(screen)
        d.capture(screen)
        if screen == "INN":
            key(d, "STAY")
            key(d, "NOLEVELUP")
            d.capture("rest")
            key(d, "INN", "Escape")
        if screen == "SHOP":
            shop(d)
        if screen != "EDGEOFTOWN":
            key(d, "CASTLE", "Escape")
        if screen == "SHOP":
            party(d)
    recruit(d)
    click(d, 510, 282, "EDGEOFTOWN")
    key(d, "EDGEOFTOWN", "F1")
    key(d, "EDGEOFTOWN", "Escape")
    click(d, 510, 282, "EDGEOFTOWN:dialog")
    key(d, "EDGEOFTOWN", "Escape")
    click(d, 510, 282, "EDGEOFTOWN:dialog")
    click(d, 435, 318, "MAINMENU")
    quit_menu(d)


def chest(d: Driver) -> None:
    """Exercise inspection, spell availability and trap selection."""
    key(d, "CHEST", "F8")
    d.capture("chest")
    key(d, "CHEST:dialog")
    key(d, "CHEST", "Escape")
    click(d, 370, 112, "CHEST:dialog")
    click(d, 480, 299, "CHEST")
    d.pause(1)
    click(d, 510, 112, "CHEST:dialog")
    click(d, 480, 259, "CHEST:dialog")
    key(d, "CHEST", "Escape")
    click(d, 650, 112, "CHEST:dialog")
    click(d, 480, 299, "CHEST:dialog")
    d.capture("trap-selection")
    key(d, "CHEST", "Escape")
    key(d, "ENGINE", "Escape")
    key(d, "CHEST", "F8")
    click(d, 225, 112, "CHEST:dialog")
    key(d, "ENGINE")


def maze(d: Driver) -> None:
    """Check compass restoration, movement, treasure and camp navigation."""
    key(d, "ENGINE", "Escape")
    d.capture("maze")
    d.send("key F9")
    d.pause(1)
    d.saved("states/save_state.b64")
    north = d.compass()
    d.send("key Right")
    d.pause(1)
    if north == d.compass():
        raise JourneyError("Turn did not change compass")
    d.send("key F10")
    d.pause(1)
    if north != d.compass():
        raise JourneyError("Quickload did not restore compass")
    key(d, "AUTOMAP", "m")
    d.capture("automap")
    key(d, "ENGINE", "Escape")
    key(d, "ENGINE", "F1")
    d.capture("help")
    for event in ("F1", "Up", "Up", "Left", "Up"):
        key(d, "ENGINE", event)
    d.capture("blocked")
    for event in ("Right", "Down", "x"):
        key(d, "ENGINE", event)
    key(d, "ENGINE:dialog", "Up")
    key(d, "ENGINE", "Escape")
    chest(d)
    d.pause(9)
    key(d, "ENGINE:dialog", "Escape")
    d.capture("camp")
    key(d, "CASTLE", "Down Down Down Return")
    leave(d)


def reference(d: Driver) -> None:
    """Exercise the console, options and reference screens."""
    d.console()
    click(d, 510, 481, "OPTIONS")
    key(d, "MAINMENU", "Escape")
    click(d, 510, 502, "COMPENDIUM")
    key(d, "ATLAS")
    key(d, "ATLAS", "Down Return")
    d.capture("atlas")
    key(d, "COMPENDIUM", "Escape")
    key(d, "BESTIARY", "Down Return")
    key(d, "COMPENDIUM", "Escape")
    for y, screen in ((308, "MUSEUM"), (329, "SPELLBOOK")):
        click(d, 510, y, screen)
        key(d, "COMPENDIUM", "Escape")
    key(d, "MAINMENU", "Escape")
    click(d, 510, 524, "LICENSE")
    key(d, "MAINMENU", "Escape")
    quit_menu(d)


def journey(d: Driver, full: bool) -> None:
    """Run a castle smoke test or continue through town, dungeon and reference."""
    with d.start():
        d.capture("mainmenu")
        if full:
            d.send("windowsize --sync GAME 1280 720")
            d.pause(1)
            d.capture("wide")
            d.send("windowsize --sync GAME 1028 600")
            d.pause(1)
        key(d, "MAINMENU:dialog")
        d.capture("confirm")
        key(d, "CASTLE")
        d.capture("town")
        d.saved("characters/1.json")
        if not full:
            leave(d)
            return
        town(d)
    d.saved("game.json")
    with d.start():
        key(d, "CASTLE", "Down Return")
        d.capture("continued")
        d.roster("continued")
        leave(d)
    d.disable_trap()
    with d.start("--start-engine"):
        maze(d)
    with d.start("--debug", "--profile"):
        reference(d)
