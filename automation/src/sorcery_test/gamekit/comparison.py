"""Locate and report the first typed difference between two JSON values."""

from __future__ import annotations

import json
from pathlib import Path

type Difference = tuple[str, object, object] | None


def _fields(
    expected: dict[str, object], observed: dict[str, object], path: str
) -> Difference:
    for key in dict.fromkeys([*expected, *observed]):
        field = f"{path}.{key}" if path else key
        if key not in expected or key not in observed:
            return field, expected.get(key, "<missing>"), observed.get(key, "<missing>")
        if diff := difference(expected[key], observed[key], field):
            return diff
    return None


def _items(expected: list[object], observed: list[object], path: str) -> Difference:
    for i, (left, right) in enumerate(zip(expected, observed, strict=False)):
        if diff := difference(left, right, f"{path}[{i}]"):
            return diff
    if len(expected) != len(observed):
        return f"{path}.length", len(expected), len(observed)
    return None


def difference(expected: object, observed: object, path: str = "") -> Difference:
    """Find the first differing JSON field in expectation order, including types."""
    if isinstance(expected, dict) and isinstance(observed, dict):
        return _fields(expected, observed, path)
    if isinstance(expected, list) and isinstance(observed, list):
        return _items(expected, observed, path)
    if type(expected) is not type(observed) or expected != observed:
        return path, expected, observed
    return None


def compare(expected: object, observed: object, output: Path, command: str) -> None:
    """Write evidence for the first mismatch and raise an assertion."""
    diff = difference(expected, observed)
    if diff is None:
        return
    field, wanted, actual = diff
    report = {
        "field": field,
        "expected": wanted,
        "observed": actual,
        "reproduce": command,
    }
    output.write_text(json.dumps(report, indent=2) + "\n")
    raise AssertionError(
        f"{field}: expected {wanted}, observed {actual}\n"
        f"Reproduce: {command}\nEvidence: {output}"
    )
