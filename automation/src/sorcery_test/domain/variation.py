"""Derive a complete expedition without sharing mutable party data."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from itertools import zip_longest
from typing import Any, Literal, Self, final

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

_document = TypeAdapter(dict[str, Any])


class Placement(BaseModel):
    """Describe a starting square using the game's negative floor numbers."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    depth: int = Field(default=-7, ge=-10, le=-1)
    x: int = Field(default=10, ge=0, le=19)
    y: int = Field(default=7, ge=0, le=19)
    facing: Literal["NORTH", "EAST", "SOUTH", "WEST"] = "EAST"


class Effects(BaseModel):
    """Describe active party spells at the first controllable turn."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    light_turns: int = Field(default=0, ge=0, le=2147483647)
    maporfic: bool = False
    latumapic: bool = False


class _Item(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    type: str
    known: bool
    equipped: bool


class _Changes(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    hp: int = Field(default=0, ge=0)
    gold: int = Field(default=0, ge=0)
    poison: int = Field(default=0, ge=0, le=2147483647)
    status: Literal["OK", "AFRAID", "ASLEEP", "HELD", "DEAD", "LOST"] = "OK"
    divine: dict[str | int, int] = Field(default_factory=dict)
    arcane: dict[str | int, int] = Field(default_factory=dict)
    inventory: list[_Item] = Field(default_factory=list)
    add_items: list[_Item] = Field(default_factory=list)

    @staticmethod
    def _set_points(counts: list[int], slots: dict[str | int, int]) -> None:
        if len(set(map(str, slots))) != len(slots):
            raise ValueError("Duplicate spell level")
        for level, points in slots.items():
            if str(level) not in tuple("1234567") or points < 0:
                raise ValueError(f"Invalid spell level or count: {level}")
            counts[int(level) - 1] = points

    def apply(self, hero: dict[str, Any]) -> None:
        """Apply only named fields to a private copy, using one-based spell levels."""
        fields = self.model_dump(exclude_unset=True)
        if "inventory" in fields and "add_items" in fields:
            raise ValueError("Choose inventory or add_items")
        hero["inventory"].extend(fields.pop("add_items", []))
        for book in ("arcane", "divine"):
            self._set_points(hero[book], fields.pop(book, {}))
        hero.update(fields)
        self._check_health(hero)

    @staticmethod
    def _check_health(hero: dict[str, Any]) -> None:
        fallen = hero["status"] in {"DEAD", "LOST"}
        if fallen and hero.get("poison", 0):
            raise ValueError("A dead or lost hero cannot start with poison")
        if hero["hp"] > hero["max_hp"] or (hero["hp"] == 0) != fallen:
            raise ValueError(f"Inconsistent HP and status for {hero['name']}")


def _differences(
    before: dict[str, Any], after: dict[str, Any], prefix: str
) -> dict[str, Any]:
    changes = {}
    for key, value in after.items():
        old = before.get(key, 0 if key == "poison" else None)
        if isinstance(old, list) and isinstance(value, list):
            changes.update(
                {
                    f"{prefix}.{key}.{slot}": [left, right]
                    for slot, (left, right) in enumerate(zip_longest(old, value), 1)
                    if left != right
                }
            )
        elif old != value:
            changes[f"{prefix}.{key}"] = [old, value]
    return changes


@final
@dataclass(frozen=True, slots=True)
class Scenario:
    """Keep the v1 roster separate from placement and active party spells."""

    name: str
    roster: bytes
    placement: Placement = Placement()
    effects: Effects = Effects()
    _changes: bytes = b"{}"

    @property
    def changes(self) -> dict[str, Any]:
        """Return only the differences from the immediate parent."""
        return _document.validate_json(self._changes)

    def resolve(self) -> str:
        """Return a self-contained document with no parent references."""
        data = {
            "name": self.name,
            "roster": _document.validate_json(self.roster),
            "placement": self.placement.model_dump(),
            "effects": self.effects.model_dump(),
        }
        return _document.dump_json(data, indent=2).decode() + "\n"

    def derive(
        self,
        name: str,
        *,
        characters: Mapping[str, Mapping[str, object]] | None = None,
        placement: Placement | None = None,
        effects: Effects | None = None,
    ) -> Self:
        """Replace selected hero fields, placement or active spells."""
        data = _document.validate_json(self.roster)
        changes = {}
        for who, patch in (characters or {}).items():
            matches = [row for row in data["party"] if row["name"] == who]
            if len(matches) != 1:
                raise ValueError(f"Unknown or ambiguous character: {who}")
            old = deepcopy(matches[0])
            _Changes.model_validate(patch).apply(matches[0])
            changes.update(_differences(old, matches[0], who))
        square = placement or self.placement
        spells = effects or self.effects
        changes.update(
            _differences(self.placement.model_dump(), square.model_dump(), "placement")
        )
        changes.update(
            _differences(self.effects.model_dump(), spells.model_dump(), "effects")
        )
        return type(self)(
            name,
            _document.dump_json(data),
            square,
            spells,
            _document.dump_json(changes),
        )
