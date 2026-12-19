"""Define the native test groups required for a complete run."""

from __future__ import annotations

from sorcery_test.domain.session import JourneyError

REQUIRED = frozenset(
    [
        "enum_resource_compatibility",
        "preserve_saves_on_rebuild",
        "menu_keyboard_navigation",
        "saved_game_runtime_restoration",
        "prepared_party",
        "dice_notation",
        "independent_dice_rolls",
        "character_rules",
        "inventory_rules",
        "expedition_state",
        "save_file_integrity",
        "state_reliability",
        "campaign_progression",
        "room_encounters",
        "seed_reproducibility",
        "rewards",
        "chests",
    ]
)


def require_tests(actual: set[str], expected: frozenset[str] = REQUIRED) -> None:
    """Raise JourneyError with the names of missing or skipped groups."""
    if missing := expected - actual:
        raise JourneyError(f"Missing or skipped CTests: {', '.join(sorted(missing))}")
