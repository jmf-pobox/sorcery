"""Check that combat shortcuts cannot turn the party after a screen change."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from sorcery_test.adapters.combat import LEAVE_IN_PEACE, RUN
from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import GameProcess
from sorcery_test.domain.session import JourneyError


@pytest.mark.parametrize("read_reference", [True, False])
def test_image_error_retains_evidence(tmp_path: Path, read_reference: bool) -> None:
    game = Mock(spec=GameProcess)
    game.screen.return_value = "COMBAT"
    game.now.return_value = 0
    controls = Mock(spec=Controls, reports=Observations(tmp_path, "room-b8", 2))
    error = subprocess.CalledProcessError(1, ["magick", "missing.png"])
    frames = [error] if read_reference else [b"leave", error]
    with (
        patch("sorcery_test.adapters.combat.run", side_effect=frames),
        pytest.raises(JourneyError, match="combat-friendly") as failure,
    ):
        LEAVE_IN_PEACE.play(game, controls)
    assert failure.value.__cause__ is error
    controls.key.assert_not_called()
    controls.capture.assert_called_with("failure")
    report = json.loads((tmp_path / "failure.json").read_text())
    assert report["field"] == "combat-friendly"
    assert "missing.png" in report["observed"]


def test_menu_before_input(tmp_path: Path) -> None:
    game = Mock(spec=GameProcess)
    game.screen.return_value = "COMBAT"
    game.now.return_value = 0
    controls = Mock(spec=Controls, reports=Observations(tmp_path, "room-b8", 2))
    frames = [b"leave", b"announcement", b"leave", b"peace", b"peace"]
    with patch("sorcery_test.adapters.combat.run", side_effect=frames):
        LEAVE_IN_PEACE.play(game, controls)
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
        RUN.play(game, controls)
    controls.key.assert_not_called()


def test_missing_menu_stops_input(tmp_path: Path) -> None:
    game = Mock(spec=GameProcess)
    game.screen.return_value = "COMBAT"
    game.now.side_effect = [0, 1, 11]
    controls = Mock(spec=Controls, reports=Observations(tmp_path, "room-b8", 12345))
    controls.capture.side_effect = [None, OSError("display closed")]
    with (
        patch("sorcery_test.adapters.combat.run", side_effect=[b"run", b"leave"]),
        pytest.raises(JourneyError, match="Missing combat-actions"),
    ):
        RUN.play(game, controls)
    controls.key.assert_not_called()
    failure = json.loads((tmp_path / "failure.json").read_text())
    assert failure["field"] == "combat-actions"
    assert failure["seed"] == 12345
