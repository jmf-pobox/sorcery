"""Check the release inventory without starting a game or contacting GitHub."""

import ast
import os
import re
from pathlib import Path

from sorcery_test.domain.ctest import REQUIRED
from sorcery_test.dsl import load_scenario

GUIDE = Path("automation/gameplay/ALPHA4.md")
REVIEWED = "9e4e842c7744aa94e6f20aeb488258d5f11a8e25"


def test_release_inventory() -> None:
    text = GUIDE.read_text()
    pin = re.search(r"/tree/([0-9a-f]{40})", text)
    assert pin
    assert pin[1] == REVIEWED
    assert os.getenv("SORCERY_INVENTORY_REVISION", REVIEWED) == REVIEWED, (
        "Review changed gameplay and update the release inventory before repinning"
    )
    areas = set()
    for line in text.splitlines():
        if not line.startswith("| ") or line.startswith("| Area |"):
            continue
        area, start, action, observation, evidence, gap = (
            cell.strip() for cell in line.strip("|").split("|")
        )
        assert all((start, action, observation, evidence, gap)), area
        assert area not in areas
        areas.add(area)
        for name in re.findall(r"\(../../scenarios/([\w-]+)\.json\)", start):
            load_scenario(name)
        if evidence.startswith("Native: "):
            assert evidence.removeprefix("Native: ") in REQUIRED
        elif evidence not in {"Manual", "Placeholder", "Future"}:
            match = re.fullmatch(r"\[(test_\w+)\]\((test_\w+\.py)\)", evidence)
            assert match, evidence
            tree = ast.parse((GUIDE.parent / match[2]).read_text())
            assert match[1] in {
                node.name
                for node in tree.body
                if isinstance(node, ast.FunctionDef)
                and any(
                    isinstance(stmt, (ast.Assert, ast.Call))
                    for statement in node.body
                    for stmt in ast.walk(statement)
                )
            }, evidence
    assert (
        set(
            [
                "Startup",
                "CLI",
                "Keyboard",
                "Mouse",
                "Gamepad",
                "Saves",
                "Restart",
                "Party",
                "Town",
                "Items",
                "Spells",
                "Maze",
                "Combat",
                "Rounds",
                "Chests",
                "Victory",
                "Compendium",
                "Diagnostics",
            ]
        )
        <= areas
    )
