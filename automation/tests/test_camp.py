"""Exercise camp controls without opening a game window."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from sorcery_test.adapters.camp import CampSpells, _row
from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import GameProcess


def test_detect_visible_row() -> None:
    label = b"\xff" * (148 * 15)
    blank = bytes(148 * 30)
    assert _row(blank + label, label) == 187
    with pytest.raises(ValueError, match="unique"):
        _row(blank, label)
    with pytest.raises(ValueError, match="unique"):
        _row(label + blank + label, label)


def test_named_controls(tmp_path: Path) -> None:
    controls = Mock(spec=Controls, reports=Observations(tmp_path, "camp", 42))
    controls.inspect.return_value = {"name": "Clara", "known_spells": ["DIOS"]}
    game = Mock(spec=GameProcess)
    small_party = CampSpells(controls, game, ("Gareth",))
    with pytest.raises(ValueError, match="six-member"):
        small_party.open("Gareth")
    camp = CampSpells(
        controls, game, ("Gareth", "Mira", "Clara", "Pip", "Ansel", "Rowan")
    )
    with pytest.raises(ValueError, match="Unknown"):
        camp.open("Nobody")
    controls.inspect.assert_not_called()
    camp.open("Clara")
    controls.inspect.assert_called_once_with(3)
    with pytest.raises(ValueError, match="known"):
        camp.choose("MILWA")
    label = b"\xff" * (148 * 15)
    with patch("sorcery_test.adapters.camp.run", side_effect=[label, label]):
        camp.choose("DIOS")
    controls.click.assert_called_with("DIOS", 510, 157)
    with pytest.raises(ValueError, match="Unknown"):
        camp.target("Nobody")
    with (
        patch(
            "sorcery_test.adapters.camp.run",
            side_effect=[b"title", b"title", b"\xff" * 200, bytes(200)],
        ),
        pytest.raises(AssertionError, match="patient row"),
    ):
        camp.target("Mira")
    controls.click.assert_called_with("DIOS", 510, 157)
    with patch("sorcery_test.adapters.camp.run", return_value=b"\xff" * 200):
        camp.target("Mira")
    controls.click.assert_called_with("target Mira", 510, 281)
    with (
        patch("sorcery_test.adapters.camp.run", side_effect=[b"title", b"other", b""]),
        pytest.raises(ValueError, match="unique"),
    ):
        camp.close()
    controls.key.assert_not_called()
    with patch("sorcery_test.adapters.camp.run", return_value=b"title"):
        camp.close()
    controls.click.assert_called_with("cancel_target", 510, 385)
    controls.key.assert_called_once_with("close_spells", "Escape")
    controls.screen.assert_called_with("ENGINE")
    game.now.return_value = 0
    controls.reports.log.write_text('CAPTURE {"turn":0}\n')
    controls.key.return_value = 0
    assert camp.observe() == {"turn": 0}
