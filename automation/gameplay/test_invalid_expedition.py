"""Reject invalid expeditions before starting play or clearing disposable saves."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from sorcery_test.adapters.scenario import ScenarioSession


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Requires private Xvfb")
@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("version", "version"),
        ("json_depth", "depth"),
        ("json_position", "position"),
        ("json_facing", "facing"),
        ("floor", "depth -99"),
        ("rock", "rock at (17, 0)"),
        ("bounds", "(20, 7)"),
        ("direction", "dir"),
        ("number", "quick_start_x"),
        ("duplicate", "party[5].id"),
        ("item", "party[0].inventory[0]"),
        ("equipment", "party[5].inventory[0]"),
        ("points", "party[3].divine[1]"),
        ("effects", "Invalid starting spell effects"),
        ("dead", "hp"),
        ("poison", "poison"),
    ],
)
def test_invalid_expedition(case: str, message: str, tmp_path: Path) -> None:
    build = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    source = tmp_path / "party.json"
    original = Path("scenarios/parties/experienced-six.json").read_bytes()
    source.write_bytes(original)
    session = ScenarioSession(build, source)
    with session.prepare(automated=True) as prepared:
        root = prepared.root
        config = root / "cfg/config.ini"
        text = config.read_text()
        placement = dict(depth=-7, x=10, y=7, dir=1)
        data = json.loads(original)
        party = data["party"]
        match case:
            case "version":
                data["version"] = 2
            case "json_depth":
                data["depth"] = -99
            case "json_position":
                data["position"] = {"x": 20, "y": 7}
            case "json_facing":
                data["facing"] = "WEST"
            case "floor":
                placement["depth"] = -99
            case "rock":
                placement.update(depth=-8, x=17, y=0)
            case "bounds":
                placement["x"] = 20
            case "direction":
                placement["dir"] = 4
            case "duplicate":
                party[5]["id"] = 1
            case "item":
                party[0]["inventory"][0]["type"] = "NOT_AN_ITEM"
            case "equipment":
                party[5]["inventory"][0]["type"] = "PLATE_MAIL"
            case "points":
                party[3]["divine"][1] = 10
            case "effects":
                (root / "effects.json").write_text(
                    '{"light_turns":-1,"maporfic":true,"latumapic":false}'
                )
            case "dead":
                party[3]["status"] = "DEAD"
            case "poison":
                party[1]["poison"] = -2
        for field, value in placement.items():
            raw = "10oops" if case == "number" and field == "x" else str(value)
            text, count = re.subn(
                rf"(?m)^quick_start_{field}\s*=.*$",
                f"quick_start_{field} = {raw}",
                text,
            )
            assert count == 1
        config.write_text(text)
        scenario = root / "scenario.json"
        scenario.write_text(json.dumps(data))
        sentinels = [
            root / name / "sentinel"
            for name in ("cfg", "sav", "sav/characters", "sav/states")
        ]
        for path in sentinels:
            path.write_text(case)
        before = {p: p.read_bytes() for p in [source, scenario, *sentinels]}
        result = subprocess.run(
            [root / "sorcery", "--start-engine", "--go-to"],
            cwd=root,
            env=os.environ
            | prepared.environment
            | {"SORCERY_EXPEDITION": str(root), "SORCERY_HANDOFF": "1"},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=20,
            check=False,
        )
        log = result.stdout.decode(errors="replace")
        assert result.returncode == 1, log[-500:]
        assert "Invalid expedition:" in log and message in log, log[-500:]
        assert "FRAME ENGINE" not in log and "HANDOFF " not in log
        assert all(p.read_bytes() == content for p, content in before.items())
    assert not root.exists() and source.read_bytes() == original
