"""Check generated starts and input validation without launching the game."""

import json
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sorcery_test.dsl import Game, Placement, Scenario
from sorcery_test.generators import Case, Change, minimize, starts


@given(st.integers(0, 2**32 - 1))
def test_repeatable(seed: int) -> None:
    case = Case.generate(seed)
    first = case.scenario()
    assert first.resolve() == Case.generate(seed).scenario().resolve()
    party = json.loads(first.roster)["party"]
    assert len(party) == 6
    assert party[0]["status"] == "OK"
    for hero in party:
        assert 0 < hero["hp"] <= hero["max_hp"]
        assert hero["gold"] >= 0
    assert first.placement.depth in {-1, -7, -9}


def test_bad_input() -> None:
    with pytest.raises(ValueError, match="seed"):
        Case.generate(-1)
    invalid = Case(2468, (Change("Gareth", "hp", -5),))
    with pytest.raises(ValueError, match="hp"):
        minimize(invalid, lambda game: pytest.fail("invalid input reached game"))


def test_reduce_one_hero(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def launch(scenario: Scenario, *, seed: int) -> nullcontext[Game]:
        directory = tmp_path / str(len(list(tmp_path.iterdir())))
        directory.mkdir()
        game = Mock(spec=Game, evidence=directory)
        hp = json.loads(scenario.roster)["party"][0]["hp"]
        if hp != 58:
            report = dict(
                index=1,
                action="inspect_member(1)",
                field="hp",
                expected=58,
                revision="example",
            )
            (directory / "failure.json").write_text(json.dumps(report))
            game.expect_member.side_effect = AssertionError("hp mismatch")
        return nullcontext(game)

    monkeypatch.setattr(starts, "start", launch)
    case = Case(
        42, (Change("Gareth", "hp", 3), Change("Mira", "hp", 4)), Placement(x=11)
    )
    result = minimize(case, lambda game: game.expect_member("Gareth", hp=58))
    report = json.loads((result / "shrink.json").read_bytes())
    assert report["changes"] == {"Gareth.hp": [58, 3]}
    assert report["runs"] == len(list(tmp_path.iterdir()))
    assert report["failures"][-1] == str(result)
