"""Check the saved effects of GUI actions, independently of the in-memory game."""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

directory = Path(sys.argv[1])
stage = sys.argv[2]


def character(identifier):
    record = json.loads((directory / f"{identifier}.json").read_text())["character"]
    # Character::serialize writes positional XML in the version-one envelope.
    if record["version"] != 1 or record["id"] != identifier:
        raise ValueError(f"Unexpected character record {identifier}")
    return ET.fromstring(record["data"]).find("value0")


def inventory(hero):
    return [int(item.findtext("value0")) for item in hero.find("value21/value0")]


def gold(hero):
    return int(hero.findtext("value12/*[key='7']/value"))


def expect(actual, expected):
    if actual != expected:
        raise ValueError(f"{stage}: expected {expected}, got {actual}")


armor, sword = 10, 1
first, second = character(1), character(2)
if stage in ("removed", "rejoined"):
    expect(first.findtext("value0"), "1" if stage == "removed" else "0")
    expect(second.findtext("value0"), "0")
elif stage == "before":
    expect(inventory(first), [armor, sword])
    (directory.parent.parent / "initial-gold").write_text(str(gold(first)))
elif stage in ("bought", "sold", "traded", "created", "continued"):
    initial = int((directory.parent.parent / "initial-gold").read_text())
    expect(gold(first), initial - 25 if stage == "bought" else initial)
    if stage == "bought":
        expect(inventory(first), [armor, sword, sword])
    elif stage == "sold":
        expect(inventory(first), [sword, sword])
    else:
        expect(inventory(first), [sword])
        expect(inventory(second), [armor, sword, sword])
    if stage in ("created", "continued"):
        recruit = character(13)
        expect(recruit.findtext("value4"), "Thalia")
        expect([recruit.findtext(f"value{i}") for i in (5, 6, 7)], ["1", "1", "1"])
        expect(inventory(recruit), [armor, sword])
else:
    raise ValueError(f"Unknown checkpoint: {stage}")
