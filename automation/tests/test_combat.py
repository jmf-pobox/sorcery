"""Check that combat shortcuts cannot turn the party after a screen change."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from sorcery_test.adapters.combat import CombatChoice
from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import GameProcess
from sorcery_test.domain.session import JourneyError


def test_menu_before_input(tmp_path: Path) -> None:
    game = Mock(spec=GameProcess)
    game.screen.return_value = "COMBAT"
    game.now.return_value = 0
    controls = Mock(spec=Controls, reports=Observations(tmp_path, "room-b8", 2))
    frames = [b"leave", b"announcement", b"leave", b"peace", b"peace"]
    with patch("sorcery_test.adapters.combat.run", side_effect=frames):
        CombatChoice.LEAVE_IN_PEACE.play(game, controls)
    game.pause.assert_called_once()
    controls.key.assert_called_once_with("leave_in_peace", "l")


def test_screen_changed_after_capture(tmp_path: Path) -> None:
    game = Mock(spec=GameProcess)
    game.screen.side_effect = ["COMBAT", "ENGINE"]
    game.now.return_value = 0
    controls = Mock(spec=Controls, reports=Observations(tmp_path, "room-b8", 12345))
    with (
        patch("sorcery_test.adapters.combat.run", return_value=b"run"),
        pytest.raises(AssertionError, match="choice screen"),
    ):
        CombatChoice.RUN.play(game, controls)
    controls.key.assert_not_called()


def test_missing_menu_stops_input(tmp_path: Path) -> None:
    game = Mock(spec=GameProcess)
    game.screen.return_value = "COMBAT"
    game.now.side_effect = [0, 1, 11]
    controls = Mock(spec=Controls, reports=Observations(tmp_path, "room-b8", 12345))
    with (
        patch("sorcery_test.adapters.combat.run", side_effect=[b"run", b"leave"]),
        pytest.raises(JourneyError, match="Missing combat-actions"),
    ):
        CombatChoice.RUN.play(game, controls)
    controls.key.assert_not_called()
    failure = json.loads((tmp_path / "failure.json").read_text())
    assert failure["field"] == "combat-actions"
    assert failure["seed"] == 12345
