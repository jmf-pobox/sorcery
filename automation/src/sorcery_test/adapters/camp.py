"""Select field spells and patients in the private 1028 by 600 game window."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, final

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.tools import run

_VISUAL = Path("automation/gameplay/visual")
_WIDTH = 148
_HEIGHT = 15


def _row(panel: bytes, label: bytes) -> int:
    # Disabled spells have dimmer letters. Thresholding changes a few edge pixels.
    if len(label) != _WIDTH * _HEIGHT:
        raise ValueError("Invalid spell label dimensions")
    matches = []
    for offset in range(0, len(panel) - len(label) + 1, _WIDTH):
        pixels = panel[offset : offset + len(label)]
        if sum(a != b for a, b in zip(pixels, label, strict=True)) <= 10:
            matches.append(150 + offset // _WIDTH + _HEIGHT // 2)
    if len(matches) != 1:
        raise ValueError("Expected one unique visible spell label")
    return matches[0]


def _pixels(image: Path, crop: str, *, name: bool = False) -> bytes:
    # The party panel shows injured heroes in red and poisoned heroes in green.
    channel = (
        ["-channel", "RG", "-separate", "+channel", "-evaluate-sequence", "max"]
        if name
        else []
    )
    return run(
        [
            "magick",
            image,
            "-crop",
            crop,
            "+repage",
            *channel,
            "-colorspace",
            "Gray",
            "-threshold",
            "45%",
            "-depth",
            "8",
            "gray:-",
        ],
        capture=True,
        timeout=5,
    )


@final
@dataclass(slots=True)
class CampSpells:
    """Use the party order observed at camp and the spell labels on screen."""

    _controls: Controls
    _game: GameProcess
    _names: tuple[str, ...]
    _known: tuple[str, ...] = field(default=(), init=False)
    _spell_label: bytes = field(default=b"", init=False)

    def _slot(self, name: str) -> int:
        if self._names.count(name) != 1:
            raise ValueError(f"Unknown or ambiguous party member: {name}")
        return self._names.index(name) + 1

    def open(self, caster: str) -> None:
        """Open the inspected hero's spell list, including disabled entries."""
        if len(self._names) != 6:
            raise ValueError("Camp controls require a six-member party")
        self._controls.screen("ENGINE")
        self._controls.capture("camp-party")
        hero = self._controls.inspect(self._slot(caster))
        self._controls.reports.expect("caster", caster, hero["name"])
        self._known = tuple(hero["known_spells"])
        self._controls.click("open_spells", 643, 450)
        self._controls.screen("INSPECT:dialog")

    def _panel(self, name: str, crop: str) -> bytes:
        self._controls.screen("INSPECT:dialog")
        self._controls.capture(name)
        return _pixels(self._controls.reports.directory / f"{name}.png", crop)

    def choose(self, spell: str) -> None:
        """Click a known spell by its rendered label, regardless of list length."""
        if spell not in self._known or not spell.isalpha():
            raise ValueError(f"Expected a known spell: {spell}")
        reference = _VISUAL / f"camp-{spell}.png"
        if not reference.is_file():
            raise ValueError(f"No field spell reference for {spell}")
        label = _pixels(reference, "148x15+0+0")
        panel = self._panel("spells", "148x280+255+150")
        self._controls.click(spell, 510, _row(panel, label))
        self._spell_label = label

    def _target_visible(self) -> bool:
        title = _pixels(_VISUAL / "camp-target.png", "270x17+0+0")
        actual = self._panel("patients", "270x17+389+214")
        return actual == title

    def target(self, patient: str) -> None:
        """Select a patient only while the target prompt is visible."""
        slot = self._slot(patient)
        self._controls.reports.expect("patient prompt", True, self._target_visible())
        directory = self._controls.reports.directory
        party = _pixels(
            directory / "camp-party.png",
            f"204x15+227+{462 + 17 * (slot - 1)}",
            name=True,
        )
        row = _pixels(
            directory / "patients.png", f"204x15+214+{252 + 21 * (slot - 1)}", name=True
        )
        # The two menus use slightly different character spacing. Reject a blank
        # or mismatched line before sending a click that could spend a spell point.
        difference = sum(a != b for a, b in zip(party, row, strict=True))
        self._controls.reports.expect(
            "patient row", True, difference * 5 < party.count(255)
        )
        self._controls.click(f"target {patient}", 510, 260 + 21 * (slot - 1))

    def close(self) -> None:
        """Leave the spell list, cancelling a pending patient choice first."""
        if self._target_visible():
            self._cancel_patient()
        elif self._spell_label:
            # Spending the last point reopens the list. Verify it before Escape.
            panel = self._panel("returned-list", "148x280+255+150")
            _row(panel, self._spell_label)
        self._return_to_maze()

    def cancel_target(self) -> None:
        """Use the target menu's Return item so the game clears its pending cast."""
        self._controls.reports.expect("patient prompt", True, self._target_visible())
        self._cancel_patient()
        self._return_to_maze()

    def _cancel_patient(self) -> None:
        self._controls.click("cancel_target", 510, 385)
        self._controls.screen("INSPECT")

    def _return_to_maze(self) -> None:
        self._controls.key("close_spells", "Escape")
        self._controls.screen("ENGINE")
        self._known = ()
        self._spell_label = b""

    def observe(self) -> dict[str, Any]:
        """Capture the party and active effects on the settled exploration turn."""
        self._controls.screen("ENGINE")
        offset = self._controls.key("observe_camp", "F6")
        return self._controls.reports.read(self._game, "CAPTURE", offset)
