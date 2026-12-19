"""Run with nix develop -c uv run --frozen pytest -m live after building Sorcery."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from sorcery_test.adapters import game, visual
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import Trace

pytestmark = pytest.mark.live


@pytest.fixture
def output(tmp_path: Path) -> Path:
    dist = Path("build/nix/dist").resolve(strict=True)
    (tmp_path / "dist").symlink_to(dist, target_is_directory=True)
    return tmp_path


def test_startup(output: Path) -> None:
    game.startup(output)
    assert "FRAME MAINMENU" in (output / "smoke.log").read_text()


@pytest.mark.skipif(sys.platform != "linux", reason="Interactive tests require Xvfb")
def test_prefix(output: Path) -> None:
    with pytest.raises(JourneyError, match="diverged"):
        game.exercise(output, Trace("smoke", 2048, ("launch", "input bad")))
    prefix = Trace.parse((output / "last-failure.replay").read_text())
    assert prefix.steps == ("launch",)
    game.exercise(output, prefix, True)
    assert "FRAME CASTLE" in (output / "smoke.log").read_text()


@pytest.mark.skipif(sys.platform != "linux", reason="Interactive tests require Xvfb")
def test_gameplay(output: Path) -> None:
    reference = Path(__file__).with_name("gameplay.replay").read_text()
    game.exercise(output, Trace.parse(reference), True)
    assert next(output.glob("*.replay")).read_text() == reference
    visual.compare(output)
