"""Observe exploration effects through the party panel on private Xvfb."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from sorcery_test.adapters.camp import CampSpells
from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import launch
from sorcery_test.adapters.recording import digest
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.domain.session import JourneyError
from sorcery_test.dsl import Scenario, load_scenario, start

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(sys.platform != "linux", reason="Requires private Xvfb"),
]


def test_carried_rings_stack() -> None:
    """All six start at 10 HP and share the same regeneration tick."""
    expected = {"Gareth": 12, "Mira": 4, "Pip": 9, "Clara": 8, "Ansel": 6, "Rowan": 7}
    with start("ring-stacking", seed=1) as game:
        assert [hero["hp"] for hero in game.initial["party"]] == [10] * 6
        game.walk_forward()
        game.expect_position(11, 7)
        for slot, (name, hp) in enumerate(expected.items(), 1):
            game.inspect_member(slot)
            game.expect_member(name, hp=hp, status="OK")
            game.close_inspection()


def test_regeneration_across_item_types() -> None:
    """The amulet (+5), garb (+1) and ring (+1) all apply while carried."""
    items = [
        {"type": kind, "known": True, "equipped": False}
        for kind in ("AMULET_OF_WERDNA", "GARB_OF_LORDS", "RING_OF_HEALING")
    ]
    case = load_scenario("ring-stacking").derive(
        "mixed-healing", characters={"Gareth": {"inventory": items}}
    )
    with start(case, seed=1) as game:
        assert game.initial["party"][0]["hp"] == 10
        game.walk_forward()
        game.inspect_member(1)
        game.expect_member("Gareth", hp=17)
        game.close_inspection()


def test_ring_drain_and_poison() -> None:
    expected = (
        ("Gareth", 4, "OK"),
        ("Mira", 3, "OK"),
        ("Pip", 1, "OK"),
        ("Clara", 0, "DEAD"),
        ("Ansel", 1, "OK"),
        ("Rowan", 0, "DEAD"),
    )
    with start("ring-drain", seed=1) as game:
        game.walk_forward()
        game.expect_position(11, 7)
        for slot, (name, hp, status) in enumerate(expected, 1):
            game.inspect_member(slot)
            game.expect_member(name, hp=hp, status=status)
            game.close_inspection()


@pytest.mark.parametrize(("status", "remaining"), [("HELD", 6), ("DEAD", 6), ("OK", 5)])
def test_field_spell(tmp_path: Path, status: str, remaining: int) -> None:
    scenario = load_scenario("held-priest").derive(
        "cast-milwa",
        characters={"Clara": {"status": status, "hp": 0 if status == "DEAD" else 42}},
    )
    with _camp(tmp_path, scenario, 12345) as (camp, before):
        assert before["party"][3]["status"] == status
        assert before["party"][3]["divine"][0] == 6
        assert before["effects"]["light_turns"] == 32000
        camp.open("Clara")
        camp.choose("MILWA")
        camp.close()
        after = camp.observe()
        expected = deepcopy(before)
        expected["party"][3]["divine"][0] = remaining
        if status == "OK":
            assert 16 <= after["effects"]["light_turns"] <= 30
            expected["effects"]["light_turns"] = after["effects"]["light_turns"]
        assert after["effects"] == expected["effects"]
        assert after["party"] == expected["party"]


def test_dios_skips_dead_target(tmp_path: Path) -> None:
    scenario = load_scenario("temple-patient")
    with _camp(tmp_path, scenario, 42) as (camp, before):
        assert before["party"][0]["status"] == "DEAD"
        assert before["party"][0]["hp"] == 0
        assert before["party"][1]["hp"] == 1
        assert before["party"][3]["divine"][0] == 6
        camp.open("Clara")
        camp.choose("DIOS")
        camp.target("Gareth")
        camp.target("Mira")
        camp.cancel_target()
        after = camp.observe()
        assert 2 <= after["party"][1]["hp"] <= 9
        expected = deepcopy(before["party"])
        expected[1]["hp"] = after["party"][1]["hp"]
        expected[3]["divine"][0] -= 1
        assert after["party"] == expected
        assert after["effects"] == before["effects"]


def test_cancel_target(tmp_path: Path) -> None:
    with _camp(tmp_path, load_scenario("temple-patient"), 42) as (camp, before):
        camp.open("Ansel")
        camp.choose("DIOS")
        camp.cancel_target()
        after = camp.observe()
        assert after["party"] == before["party"]
        assert after["effects"] == before["effects"]


def test_last_heal_returns_to_list(tmp_path: Path) -> None:
    scenario = load_scenario("temple-patient").derive(
        "last-heal", characters={"Clara": {"divine": {1: 1}}}
    )
    with _camp(tmp_path, scenario, 42) as (camp, before):
        camp.open("Clara")
        camp.choose("DIOS")
        camp.target("Mira")
        camp.close()
        after = camp.observe()
        assert before["party"][3]["divine"][0] == 1
        assert after["party"][3]["divine"][0] == 0
        assert 2 <= after["party"][1]["hp"] <= 9


def test_heal_poisoned_patient(tmp_path: Path) -> None:
    scenario = load_scenario("injured-party").derive(
        "poisoned", characters={"Mira": {"hp": 8}}
    )
    with _camp(tmp_path, scenario, 42) as (camp, before):
        camp.open("Ansel")
        camp.choose("DIOS")
        camp.target("Mira")
        camp.cancel_target()
        after = camp.observe()
        assert 9 <= after["party"][1]["hp"] <= 16
        assert after["party"][1]["poison"] == before["party"][1]["poison"] == 2
        expected = deepcopy(before["party"])
        expected[1]["hp"] = after["party"][1]["hp"]
        expected[4]["divine"][0] -= 1
        assert after["party"] == expected
        assert after["effects"] == before["effects"]


@contextmanager
def _camp(
    tmp_path: Path, scenario: Scenario, seed: int
) -> Iterator[tuple[CampSpells, dict[str, Any]]]:
    out = Path(os.environ.get("SORCERY_TEST_BUILD", "build/nix"))
    reports = Observations(tmp_path, scenario.name, seed)
    (tmp_path / "resolved.json").write_text(scenario.resolve())
    with ScenarioSession(out, scenario).prepare(automated=True) as prepared:
        (prepared.root / "checkpoints").mkdir()
        env = prepared.environment | dict(
            SORCERY_HANDOFF="1",
            SORCERY_TEST_SEED=str(seed),
            SORCERY_EXPEDITION=str(prepared.root),
            SORCERY_CHECKPOINT_BUILD=digest(prepared.root / "sorcery"),
        )
        with launch(
            prepared.root, reports.log, env, "--start-engine", "--go-to"
        ) as child:
            initial = reports.read(child, "HANDOFF")
            controls = Controls.connect(child, env, reports)
            names = tuple(hero["name"] for hero in initial["party"])
            try:
                yield CampSpells(controls, child, names), initial
            except Exception as error:
                reports.failure("camp", "successful spell action", str(error))
                with suppress(OSError, subprocess.SubprocessError, JourneyError):
                    controls.capture("failure")
                raise
            controls.finish()
