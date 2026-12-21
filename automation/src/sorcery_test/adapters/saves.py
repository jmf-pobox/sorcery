"""Check saved characters independently of the game's in-memory roster."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

from sorcery_test.domain.session import JourneyError


def character(root: Path, identifier: int) -> ET.Element:
    """Read the saved character and raise JourneyError for an unexpected record."""
    record = json.loads((root / f"sav/characters/{identifier}.json").read_text())[
        "character"
    ]
    hero = ET.fromstring(record["data"]).find("value0")
    if record["version"] != 2 or record["id"] != identifier or hero is None:
        raise JourneyError(f"Unexpected character record {identifier}")
    return hero


def inventory(hero: ET.Element) -> list[int]:
    """Return item type IDs in saved pack order."""
    return [
        int(item.findtext("value0", "")) for item in hero.findall("value21/value0/*")
    ]


def roster(root: Path, stage: str) -> None:
    """Raise JourneyError if the roster disagrees with the named checkpoint."""
    first, second = character(root, 1), character(root, 2)

    def expect(actual: object, expected: object) -> None:
        if actual != expected:
            raise JourneyError(f"{stage}: expected {expected}, got {actual}")

    if stage in ("removed", "rejoined"):
        expect(first.findtext("value0"), "1" if stage == "removed" else "0")
        expect(second.findtext("value0"), "0")
        return
    gold = int(first.findtext("value12/*[key='7']/value", ""))
    initial = root / "initial-gold"
    armor, sword = 10, 1
    if stage == "before":
        expect(inventory(first), [armor, sword])
        initial.write_text(str(gold))
        return
    expect(gold, int(initial.read_text()) - (25 if stage == "bought" else 0))
    if stage == "bought":
        expect(inventory(first), [armor, sword, sword])
    elif stage == "sold":
        expect(inventory(first), [sword, sword])
    else:
        expect(inventory(first), [sword])
        expect(inventory(second), [armor, sword, sword])
    if stage in ("created", "continued"):
        recruit = character(root, 13)
        expect(
            [recruit.findtext(f"value{i}") for i in range(4, 8)],
            ["Thalia", "1", "1", "1"],
        )
        expect(inventory(recruit), [armor, sword])


def disable_trap(root: Path) -> None:
    """Clear the test chest's trap mask in the disposable reward file."""
    path = root / "dat/rewards.json"
    data = json.loads(path.read_text())
    for row in data["reward"]:
        if row["id"] == 15:
            row["trap mask"] = 0
            path.write_text(json.dumps(data))
            return
    raise JourneyError("Missing chest reward 15")
