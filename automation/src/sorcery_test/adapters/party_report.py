"""Select the stable character fields observed at the first playable frame."""

from __future__ import annotations

from copy import deepcopy


def _inventory(items: object) -> None:
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict):
                item.pop("usable", None)
                item.pop("cursed", None)


def _hero(hero: dict[str, object]) -> None:
    derived = hero.get("derived")
    if isinstance(derived, dict):
        hero["derived"] = {
            k: v for k, v in derived.items() if k in ("ATTACK_MODIFIER", "BONUS_DAMAGE")
        }
    spells = hero.get("known_spells")
    if isinstance(spells, list) and all(isinstance(s, str) for s in spells):
        spells.sort()
    _inventory(hero.get("inventory"))


def observed_party(party: object) -> object:
    """Leave malformed values intact for the field-by-field diagnostic."""
    actual = deepcopy(party)
    if isinstance(actual, list):
        for hero in actual:
            if isinstance(hero, dict):
                _hero(hero)
    return actual
