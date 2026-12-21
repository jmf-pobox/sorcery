"""Ensure checkpoint routing cannot mix manual and automated sessions."""

from __future__ import annotations

from pathlib import Path

import pytest

from sorcery_test.adapters.expedition import _checkpoint_environment, play_scenario
from sorcery_test.domain.config import Command, Settings


def test_checkpoint_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SORCERY_TEST_SESSION", raising=False)
    monkeypatch.setenv("SORCERY_RESUME_CHECKPOINT", "1")
    out = tmp_path / "build"
    manual = tmp_path / "manual"
    manual.mkdir()
    (manual / "sorcery").write_bytes(b"one")
    fresh = _checkpoint_environment(out, manual, ())
    assert "SORCERY_RESUME_CHECKPOINT" not in fresh
    assert (manual / "checkpoints").samefile(out / "level-seven")
    player = manual / "checkpoints/exploration.bin"
    player.write_bytes(b"keep")

    monkeypatch.setenv("SORCERY_TEST_SESSION", "1")
    monkeypatch.delenv("SORCERY_TEST_CHECKPOINT_DIR", raising=False)
    auto = tmp_path / "auto"
    auto.mkdir()
    (auto / "sorcery").write_bytes(b"two")
    resume = _checkpoint_environment(out, auto, ("resume",))
    assert resume["SORCERY_RESUME_CHECKPOINT"] == "1"
    assert resume["SORCERY_CHECKPOINT_BUILD"] != fresh["SORCERY_CHECKPOINT_BUILD"]
    (auto / "checkpoints/exploration.bin").write_bytes(b"new")
    assert player.read_bytes() == b"keep"


def test_resume_arguments(tmp_path: Path) -> None:
    settings = Settings()
    settings.validate_command(Command.LEVEL_SEVEN, ("resume",))
    with pytest.raises(ValueError, match="Unexpected arguments"):
        settings.validate_command(Command.LEVEL_SEVEN, ("resume", "file"))
    with pytest.raises(ValueError, match="level-seven resume"):
        play_scenario(tmp_path, Command.LEVEL_SEVEN, ("file",))
