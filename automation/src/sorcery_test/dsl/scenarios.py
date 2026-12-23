"""Resolve standalone rosters and named, file-relative scenario variations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sorcery_test.domain.variation import Effects, Placement, Scenario


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(pairs) != len(result):
        raise ValueError("Duplicate scenario field")
    return result


def _read(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ValueError(f"Missing scenario: {path}")
    data = json.loads(path.read_bytes(), object_pairs_hook=_unique)
    if not isinstance(data, dict):
        raise ValueError(f"Expected scenario object: {path}")
    return data


def _roster(roster: object) -> bytes:
    if not isinstance(roster, dict) or set(roster) != {"version", "party"}:
        raise ValueError("Expected a versioned roster")
    if type(roster["version"]) is not int or roster["version"] != 1:
        raise ValueError("Unsupported roster version")
    party = roster["party"]
    _check_party(party)
    return json.dumps(roster).encode()


def _check_party(party: object) -> None:
    if (
        not isinstance(party, list)
        or len(party) != 6
        or not all(
            isinstance(h, dict) and isinstance(h.get("name"), str) for h in party
        )
    ):
        raise ValueError("Expected six named heroes")


def _base(data: dict[str, Any], name: str) -> Scenario:
    if "roster" in data and set(data) != {"name", "placement", "effects", "roster"}:
        raise ValueError("Invalid resolved scenario")
    return Scenario(
        name,
        _roster(data.get("roster", data)),
        Placement.model_validate(data.get("placement", {})),
        Effects.model_validate(data.get("effects", {})),
    )


def _resolve(path: Path, seen: set[Path]) -> Scenario:
    path = path.resolve()
    if path in seen or len(seen) >= 64:
        raise ValueError(f"Scenario cycle or excessive nesting: {path}")
    seen.add(path)
    data = _read(path)
    name = data.get("name", path.stem)
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Expected a scenario name")
    if "extends" not in data:
        return _base(data, name)
    if set(data) - {"name", "extends", "characters", "placement", "effects"}:
        raise ValueError("Unexpected variation field")
    if not isinstance(data["extends"], str) or not isinstance(
        data.get("characters", {}), dict
    ):
        raise ValueError("Invalid parent or character changes")
    parent = _resolve(path.parent / data["extends"], seen)
    return parent.derive(
        name,
        characters=data.get("characters"),
        placement=Placement.model_validate(
            parent.placement.model_dump() | data.get("placement", {})
        ),
        effects=Effects.model_validate(
            parent.effects.model_dump() | data.get("effects", {})
        ),
    )


def _source_path(source: str | Path) -> Path:
    path = Path(source)
    if isinstance(source, str) and path.name == source and not path.suffix:
        return Path("scenarios") / f"{source}.json"
    return path


def load_scenario(source: str | Path) -> Scenario:
    """Load a named or file-based scenario, rejecting conflicts and cycles."""
    path = _source_path(source)
    try:
        return _resolve(path, set())
    except (KeyError, TypeError, AttributeError, IndexError) as error:
        raise ValueError(f"Invalid scenario data: {path}") from error
