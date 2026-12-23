"""Generate playable expeditions and minimize a deliberately wrong expectation."""

import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import GameProcess
from sorcery_test.dsl import Game, load_scenario, start
from sorcery_test.generators import Case, minimize


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
@pytest.mark.parametrize(("seed", "depth"), [(0, -7), (1, -1), (2, -9)])
def test_play_generated_party(seed: int, depth: int) -> None:
    scenario = Case.generate(seed).scenario()
    assert scenario.placement.depth == depth
    with start(scenario, seed=seed) as game:
        square = scenario.placement
        game.expect_level(-depth)
        game.expect_position(square.x, square.y)
        game.expect_facing(square.facing)
        expected = json.loads(scenario.roster)["party"]
        for hero, actual in zip(expected, game.initial["party"], strict=True):
            for field in ("name", "hp", "gold", "status"):
                assert hero[field] == actual[field]
        game.turn_right()
        game.expect_position(square.x, square.y)
        game.turn_left()
        game.expect_facing(square.facing)


def _original_hp(game: Game) -> None:
    game.inspect_member(1)
    game.expect_member("Gareth", hp=58)


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_shrink_and_play(tmp_path: Path) -> None:
    case = Case.generate(2468)
    result = minimize(case, _original_hp)
    shrink = json.loads((result / "shrink.json").read_bytes())
    assert shrink["changes"] == {"Gareth.hp": [58, 36]}
    assert len(shrink["failures"]) > 1
    assert (result / "failure.png").is_file()
    reduced = load_scenario(result / "resolved.json")
    original = load_scenario(Path("scenarios/parties/experienced-six.json"))
    hero = json.loads(reduced.roster)["party"][0]
    assert hero["hp"] != 58
    assert (
        reduced.resolve()
        == original.derive(
            reduced.name, characters={"Gareth": {"hp": hero["hp"]}}
        ).resolve()
    )
    failure = json.loads((result / "failure.json").read_bytes())
    assert failure["observed"] == hero["hp"]
    assert failure["expected"] == 58
    assert failure["seed"] == case.seed
    reports = Observations(tmp_path, reduced.name, case.seed)
    with private_display(tmp_path) as env, reports.log.open("wb") as log:
        child = subprocess.Popen(
            ["nix", "run", ".#scenario", "--", str(result / "resolved.json")],
            env=os.environ
            | env
            | {"SORCERY_HANDOFF": "1", "SORCERY_TEST_SEED": str(case.seed)},
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            manual = reports.read(GameProcess(child, reports.log), "HANDOFF")
            scripted = json.loads((result / "initial.json").read_bytes())
            for report in (manual, scripted):
                assert report.pop("elapsed_ms") > 0
            assert manual == scripted
            assert manual["party"][0]["hp"] == failure["observed"]
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=10)
