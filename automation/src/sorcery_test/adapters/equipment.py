"""Operate the camp inventory through the standard private Linux window."""

from __future__ import annotations

from dataclasses import dataclass
from typing import final

from sorcery_test.adapters.controls import Controls

_INSPECT_DIALOG = "INSPECT:dialog"
_BUTTONS = {
    "equip": (230, 450),
    "remove": (230, 478),
    "trade": (350, 450),
    "invoke": (781, 450),
}


@final
@dataclass(frozen=True, slots=True)
class Equipment:
    """Identify a hero by name and duplicate items by their order in the pack."""

    _controls: Controls
    _names: tuple[str, ...]

    def _slot(self, name: str) -> int:
        if self._names.count(name) != 1:
            raise ValueError(f"Unknown or ambiguous party member: {name}")
        return self._names.index(name) + 1

    def _select(self, action: str, hero: str, item: str, occurrence: int) -> None:
        controls = self._controls
        controls.screen("ENGINE")
        shown = controls.inspect(self._slot(hero))
        controls.reports.expect("inspected hero", hero, shown["name"])
        pack = shown["inventory"]
        slots = [i for i, entry in enumerate(pack) if entry["type"] == item]
        if not 1 <= occurrence <= len(slots):
            raise ValueError(f"No {item} #{occurrence} in {hero}'s pack")
        # The menu is vertically centered. Use only measured layouts.
        first = {4: 277, 6: 260}.get(len(pack))
        if first is None:
            raise ValueError(f"Unverified menu for {len(pack)} items")
        controls.click(action, *_BUTTONS[action])
        controls.screen(_INSPECT_DIALOG)
        controls.capture(f"{action}-menu")
        y = first + 21 * slots[occurrence - 1]
        controls.click(f"{action} {item} #{occurrence}", 510, y)

    def _leave(self, action: str, screen: str) -> None:
        self._controls.screen(screen)
        self._controls.capture(f"{action}-result")
        self._controls.key("close_inventory", "Escape")
        self._controls.screen("ENGINE")

    def equip(self, hero: str, item: str, *, occurrence: int = 1) -> None:
        """Equip the requested copy of a known item."""
        self._select("equip", hero, item, occurrence)
        self._leave("equip", _INSPECT_DIALOG)

    def remove(self, hero: str, item: str, *, occurrence: int = 1) -> None:
        """Attempt to remove equipped gear, including a cursed item."""
        self._select("remove", hero, item, occurrence)
        self._leave("remove", _INSPECT_DIALOG)

    def trade(
        self,
        hero: str,
        item: str,
        recipient: str,
        *,
        occurrence: int = 1,
        expect_full: bool = False,
    ) -> None:
        """Offer an item to another member and check whether the menu stays open."""
        if len(self._names) != 6:
            raise ValueError("Trade controls require a six-member party")
        slot = self._slot(recipient)
        self._select("trade", hero, item, occurrence)
        self._controls.screen(_INSPECT_DIALOG)
        self._controls.capture("recipient")
        self._controls.click(f"give to {recipient}", 510, 260 + 21 * (slot - 1))
        self._leave("trade", _INSPECT_DIALOG if expect_full else "INSPECT")

    def invoke(self, hero: str, item: str, *, occurrence: int = 1) -> None:
        """Invoke an item that breaks and acknowledge the decay notice."""
        self._select("invoke", hero, item, occurrence)
        self._leave("invoke", _INSPECT_DIALOG)
