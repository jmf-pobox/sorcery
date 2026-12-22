"""Try an invalid DIOS target and then choose a living patient in camp."""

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


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_dios_skips_dead_target(tmp_path: Path) -> None:
    scenario = load_scenario("temple-patient")
    (tmp_path / "resolved.json").write_text(scenario.resolve())
    out = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    reports = Observations(tmp_path, scenario.name, 42)
    with ScenarioSession(out, scenario).prepare(automated=True) as prepared:
        root = prepared.root
        env = prepared.environment | dict(
            SORCERY_HANDOFF="1", SORCERY_TEST_SEED="42", SORCERY_EXPEDITION=str(root)
        )
        with launch(root, reports.log, env, "--start-engine", "--go-to") as child:
            initial = reports.read(child, "HANDOFF")["party"]
            assert initial[0]["hp"] == 0
            assert initial[1]["hp"] == 1
            controls = Controls.connect(child, env, reports)
            assert controls.inspect(4)["divine"][0] == 6
            for label, x, y in (("spell", "643", "450"), ("DIOS", "510", "250")):
                reports.begin(label, "click", x, y)
                run(
                    [
                        "xdotool",
                        "getwindowfocus",
                        "mousemove",
                        "--window",
                        "%1",
                        x,
                        y,
                        "sleep",
                        "0.3",
                        "click",
                        "1",
                        "mousemove",
                        "0",
                        "0",
                        "sleep",
                        "0.3",
                    ],
                    env=env,
                    timeout=5,
                )
                controls.screen("INSPECT:dialog")
            controls.key("try_gareth", "Return")
            controls.screen("INSPECT:dialog")
            controls.key("next_patient", "Down")
            controls.key("heal_mira", "Return")
            controls.key("close_inspection", "Escape")
            controls.screen("ENGINE")
            gareth = controls.inspect(1)
            assert gareth["hp"] == 0
            assert gareth["status"] == "DEAD"
            controls.key("close_inspection", "Escape")
            controls.screen("ENGINE")
            assert 2 <= controls.inspect(2)["hp"] <= 9
            controls.key("close_inspection", "Escape")
            controls.screen("ENGINE")
            assert controls.inspect(4)["divine"][0] == 5
            controls.finish()
