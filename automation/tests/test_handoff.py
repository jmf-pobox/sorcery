"""Check the actual expedition state at the end of the initial fade."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pytest

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.process import isolated_game, launch
from sorcery_test.adapters.tools import git, run
from sorcery_test.application.session import Session

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(sys.platform != "linux", reason="Private display required"),
]


def test_disabled_handoff(tmp_path: Path) -> None:
    build = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    log = tmp_path / "disabled.log"
    with isolated_game(build) as root, private_display(root) as env:
        env["SORCERY_HANDOFF"] = "0"
        with launch(root, log, env, "--start-engine", "--go-to") as child:
            session = Session(child)
            session.expect("ENGINE")
            run(
                [
                    "xdotool",
                    "search",
                    "--onlyvisible",
                    "--name",
                    "^Sorcery$",
                    "windowfocus",
                    "key",
                    "Right",
                ],
                env=env,
            )
            session.expect("ENGINE")
            run(["xdotool", "key", "m"], env=env)
            session.expect("AUTOMAP")
            lines = log.read_text(errors="replace").splitlines()
            assert not any(
                line.startswith(("ENCOUNTER_ROLL ", "MOVEMENT ", "HANDOFF "))
                for line in lines
            )


@pytest.mark.parametrize("placed", [False, True])
def test_expedition_report(tmp_path: Path, placed: bool) -> None:
    build = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    log = tmp_path / "handoff.log"
    with isolated_game(build) as root, private_display(root) as env:
        env.update(SORCERY_TEST_SEED="817294", SORCERY_HANDOFF="1")
        # Both runs request the same coordinates. Only --go-to applies them.
        config = root / "cfg/config.ini"
        text = config.read_text()
        for key, value in (("depth", -7), ("x", 10), ("y", 7), ("dir", 1)):
            text = re.sub(
                rf"(?m)^quick_start_{key}\s*=.*$", f"quick_start_{key} = {value}", text
            )
        config.write_text(text)
        args = ["--start-engine"]
        if placed:
            args.append("--go-to")
        with launch(root, log, env, *args) as child:
            Session(child).expect("ENGINE" if placed else "ENGINE:dialog")
            lines = log.read_text(errors="replace").splitlines()
            reports = [
                line.removeprefix("HANDOFF ")
                for line in lines
                if line.startswith("HANDOFF ")
            ]
            assert len(reports) == 1, lines[-4:]
            report = json.loads(reports[0])
            assert report["format"] == 1
            assert report["scenario_version"] is None
            assert report["seed"] == 817294
            assert report["elapsed_ms"] > 0
            assert report["revision"] == git("rev-parse", "HEAD")
            expected = (-7, 10, 7, "EAST") if placed else (-1, 0, 0, "NORTH")
            assert tuple(report[k] for k in ("depth", "x", "y", "facing")) == expected
            assert report["turn"] == 0
            assert report["effects"] == {
                "light_turns": 0,
                "maporfic": False,
                "latumapic": False,
            }
            party = report["party"]
            assert [hero["id"] for hero in party] == list(range(1, 7))
            assert [hero["class"] for hero in party] == [
                "FIGHTER",
                "FIGHTER",
                "THIEF",
                "PRIEST",
                "BISHOP",
                "MAGE",
            ]
            assert [item["type"] for item in party[0]["inventory"]] == [
                "LEATHER_ARMOR",
                "LONG_SWORD",
            ]
            assert all(0 < hero["hp"] <= hero["max_hp"] for hero in party)
            assert all(len(hero["attributes"]) == 6 for hero in party)
            assert "DIOS" in party[3]["known_spells"]
            assert party[3]["divine"][0] > 0
