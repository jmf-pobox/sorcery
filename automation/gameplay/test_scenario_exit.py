"""The next ordinary game in the same process has no scenario version."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from sorcery_test.adapters.process import launch
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.tools import run
from sorcery_test.application.session import Session


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Requires private Xvfb")
def test_new_game_after_expedition(tmp_path: Path) -> None:
    build = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    session = ScenarioSession(build, Path("scenarios/parties/experienced-six.json"))
    log = tmp_path / "two-games.log"
    with session.prepare(automated=True) as prepared:
        root = prepared.root
        env = prepared.environment | {
            "SORCERY_EXPEDITION": str(root),
            "SORCERY_HANDOFF": "1",
        }
        config = root / "cfg/config.ini"
        config.write_text(
            config.read_text().replace(
                "quick_start_depth = -1", "quick_start_depth = -7"
            )
        )
        with launch(root, log, env, "--start-engine", "--go-to") as game:
            screens = Session(game)
            screens.expect("ENGINE")
            run(
                [
                    "xdotool",
                    "search",
                    "--onlyvisible",
                    "--name",
                    "^Sorcery$",
                    "windowfocus",
                    "mousemove",
                    "0",
                    "0",
                ],
                env=env,
            )
            for keys, target in (
                ("Escape", "ENGINE:dialog"),
                ("Down Down Down Return", "CASTLE"),
                ("Escape", "CASTLE:dialog"),
                ("Return", "MAINMENU"),
                ("Return", "MAINMENU:dialog"),
                ("Return", "CASTLE"),
                ("Down Down Down Down Return", "EDGEOFTOWN"),
                ("Down Return", "ENGINE:dialog"),
            ):
                run(["xdotool", "key", "--delay", "160", *keys.split()], env=env)
                screens.expect(target)
            reports = [
                json.loads(line[8:])
                for line in log.read_text().splitlines()
                if line.startswith("HANDOFF ")
            ]
            assert [report["scenario_version"] for report in reports] == [1, None]
