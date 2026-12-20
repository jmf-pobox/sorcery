from __future__ import annotations

from pathlib import Path

import pytest

from sorcery_test.adapters.game import Recording
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import ReplayCursor, Trace


@pytest.mark.parametrize(
    "text",
    [
        "",
        "sorcery-v2 smoke 1\n",
        "sorcery-v1 test 1\n",
        "sorcery-v1 smoke -1\n",
        "sorcery-v1 smoke １２\n",
        "sorcery-v1 gameplay 4294967296\n",
        "sorcery-v1 smoke 1\nlaunch",
        "sorcery-v1 smoke 1\n\n",
    ],
)
def test_corrupt(text: str) -> None:
    with pytest.raises(ValueError):
        Trace.parse(text)


def test_seed_requires_ascii_digits() -> None:
    assert Trace.parse_seed("0000000042") == 42
    with pytest.raises(ValueError, match="decimal uint32"):
        Trace.parse_seed("１２")


def test_prefix(tmp_path: Path) -> None:
    path = tmp_path / "prefix"
    record = Recording(Trace.parse("sorcery-v1 gameplay 4294967295\nlaunch\n"), path)
    with pytest.raises(JourneyError, match="Unhandled"):
        record.complete()
    with pytest.raises(JourneyError, match="diverged"):
        record.step("input bad")
    assert not path.exists()
    record.step("launch")
    record.step("input windowfocus GAME")
    record.complete()
    assert path.read_text() == "launch\ninput windowfocus GAME\n"


def test_retry_does_not_consume_an_action() -> None:
    trace = Trace("smoke", 42, ("launch", "expect MAINMENU"))
    cursor = ReplayCursor(trace)
    cursor.accept("launch")
    with pytest.raises(JourneyError, match="diverged at 1: expected expect MAINMENU"):
        cursor.accept("expect CASTLE")
    assert cursor.index == 1
    cursor.accept("expect MAINMENU")
    cursor.complete()
    assert cursor.index == 2
    assert ReplayCursor(trace).index == 0
