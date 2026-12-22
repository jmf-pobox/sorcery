"""Reduce a small synthetic failure without the game or display."""

from pathlib import Path

import pytest

from sorcery_test.gamekit.reduction import Failure, shrink


def test_shrink(tmp_path: Path) -> None:
    visited = []

    def evaluate(number: int) -> Failure | None:
        visited.append(number)
        if not number:
            return None
        return Failure(tmp_path / str(number), (number % 2,))

    result, history, total = shrink(4, lambda n: reversed(range(n + 1)), evaluate)
    assert result == 2
    assert history == [tmp_path / "4", tmp_path / "2"]
    assert total == 5
    assert visited == [4, 3, 2, 1, 0]
    with pytest.raises(ValueError, match="failing case"):
        shrink(0, lambda n: (), evaluate)
