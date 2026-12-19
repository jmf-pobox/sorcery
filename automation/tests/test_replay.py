from __future__ import annotations

from pathlib import Path

import pytest

from sorcery_test.adapters.game import Recording
from sorcery_test.domain.session import JourneyError
from sorcery_test.domain.trace import Trace


@pytest.mark.parametrize(
    "text",
    [
        "",
        "sorcery-v2 smoke 1\n",
        "sorcery-v1 test 1\n",
        "sorcery-v1 smoke -1\n",
        "sorcery-v1 gameplay 4294967296\n",
        "sorcery-v1 smoke 1\nlaunch",
        "sorcery-v1 smoke 1\n\n",
    ],
)
def test_corrupt(text: str) -> None:
    with pytest.raises(ValueError):
        Trace.parse(text)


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
