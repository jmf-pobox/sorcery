"""Check the cost of Recall in a disposable game and after a fresh load."""

import json
import os
import sys
from pathlib import Path

import pytest

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import launch
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.adapters.tools import run
from sorcery_test.adapters.variations import load_scenario
from sorcery_test.application.session import Session


def test_recall_description() -> None:
    strings = json.loads(Path("dat/strings.json").read_bytes())
    text = strings["SPELL_LOKTOFEIT_DESC"].lower()
    assert "forget" in text
    assert "keep" in text
    assert "gold" in text
    assert "equipment" in text
    assert "amulet" in text


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
@pytest.mark.parametrize(("seed", "returned"), [(42, True), (1, False)])
@pytest.mark.parametrize("amulet", [False, True])
def test_recall_cost(tmp_path: Path, seed: int, returned: bool, amulet: bool) -> None:
    data = json.loads(Path("tests/fixtures/experienced-six.json").read_bytes())
    data["party"][3].update(
        level=12, known_spells=["LOKTOFEIT"], divine=[0, 0, 0, 0, 0, 1, 0]
    )
    if amulet:
        data["party"][0]["inventory"].append(
            {"type": "AMULET_OF_WERDNA", "known": True, "equipped": False}
        )
    victory = amulet and returned
    path = tmp_path / "recall.json"
    path.write_text(json.dumps(data))
    scenario = load_scenario(path)
    out = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    reports = Observations(tmp_path, scenario.name, seed)
    with ScenarioSession(out, scenario).prepare(automated=True) as prepared:
        root = prepared.root
        env = prepared.environment | dict(
            SORCERY_HANDOFF="1",
            SORCERY_TEST_SEED=str(seed),
            SORCERY_EXPEDITION=str(root),
        )
        with launch(root, reports.log, env, "--start-engine", "--go-to") as child:
            initial = reports.read(child, "HANDOFF")["party"]
            controls = Controls.connect(child, env, reports)
            priest = controls.inspect(4)
            assert priest["known_spells"] == ["LOKTOFEIT"]
            assert priest["divine"][5] == 1
            run(
                [
                    "xdotool",
                    "getwindowfocus",
                    "mousemove",
                    "--window",
                    "%1",
                    "643",
                    "450",
                    "sleep",
                    "0.3",
                    "click",
                    "1",
                    "mousemove",
                    "0",
                    "0",
                ],
                env=env,
                timeout=5,
            )
            controls.screen("INSPECT:dialog")
            controls.key("recall", "Return")
            if victory:
                controls.screen("VICTORY")
                controls.key("continue", "Escape")
            if returned:
                controls.screen("CASTLE")
            else:
                controls.key("dismiss", "Return")
                controls.key("close", "Escape")
                controls.screen("ENGINE")
            controls.capture("after-recall")
            controls.finish()
        with launch(root, reports.log, env, "--load") as child:
            Session(child).expect("CASTLE")
            window = (
                run(
                    ["xdotool", "search", "--onlyvisible", "--pid", str(child.pid)],
                    env=env,
                    capture=True,
                    timeout=5,
                )
                .decode()
                .strip()
            )
            assert window.isdigit()
            run(["xdotool", "windowfocus", window], env=env, timeout=5)
            controls = Controls(child, env, window, reports)
            for slot, hero in enumerate(initial, 1):
                actual = controls.inspect(slot)
                assert actual["name"] == hero["name"]
                assert actual["gold"] == hero["gold"] + (50000 if victory else 0)
                pack = hero["inventory"]
                if victory and slot == 1:
                    assert pack[-1]["type"] == "AMULET_OF_WERDNA"
                    pack = pack[:-1]
                assert actual["inventory"] == pack
                if slot == 4:
                    assert actual["known_spells"] == []
                    assert actual["divine"][5] == 0
                controls.key("close", "Escape")
                controls.screen("CASTLE")
            controls.finish()
