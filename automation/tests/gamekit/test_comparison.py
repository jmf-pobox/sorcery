"""Check comparison order, missing values and types."""

import json
from pathlib import Path

import pytest

from sorcery_test.gamekit.comparison import compare, difference


def test_comparison_distinguishes_missing_and_false_values() -> None:
    assert difference({"x": 1}, {"x": True}) == ("x", 1, True)
    assert difference({"y": None}, {}) == ("y", None, "<missing>")
    assert difference({}, {"z": 0}) == ("z", "<missing>", 0)
    assert difference({"items": [1]}, {"items": []}) == ("items.length", 1, 0)


def test_first_difference(tmp_path: Path) -> None:
    expected = {"party": [{"hp": 59, "gold": 7}], "x": 9}
    actual = {"party": [{"hp": 58, "gold": 8}], "x": 10}
    with pytest.raises(
        AssertionError, match=r"party\[0\].hp: expected 59, observed 58"
    ):
        compare(expected, actual, tmp_path / "failure.json", "repeat-test")
    report = json.loads((tmp_path / "failure.json").read_bytes())
    assert report["field"] == "party[0].hp"
    assert report["expected"] == 59
    assert report["observed"] == 58
    assert report["reproduce"] == "repeat-test"
    compare(expected, expected, tmp_path / "equal.json", "repeat-test")
    assert not (tmp_path / "equal.json").exists()
