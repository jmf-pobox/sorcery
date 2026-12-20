"""Generate game operations and check the resulting native state."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

pytestmark = pytest.mark.properties
type Action = tuple[str, int]
cases = settings(max_examples=30, deadline=None, print_blob=True)
balances = st.lists(st.integers(0, 2**32 - 1), min_size=1, max_size=6)
items = st.lists(st.sampled_from([1, 10]), max_size=10)


class Snapshot(TypedDict):
    party: list[int]
    items: list[int]
    gold: list[int]
    free: int
    accepted: bool


def run_game(gold: list[int], actions: list[Action]) -> list[Snapshot]:
    binary = (
        Path(os.getenv("SORCERY_TEST_BUILD", "build/nix")) / "dist/sorcery_save_tests"
    )
    with TemporaryDirectory(prefix="sorcery-property-") as root:
        result = subprocess.run(
            [binary, root, "properties"],
            text=True,
            capture_output=True,
            timeout=15,
            input=json.dumps({"gold": gold, "actions": actions}),
            env=os.environ
            | {
                "SDL_AUDIODRIVER": "dummy",
                "SORCERY_TEST_SESSION": "1",
                "SORCERY_TEST_SEED": "12345",
            },
        )
    assert result.returncode == 0, (
        result.returncode,
        result.stderr,
        result.stdout[-500:],
    )
    lines = [
        s.removeprefix("PROPERTIES ")
        for s in result.stdout.splitlines()
        if s.startswith("PROPERTIES ")
    ]
    assert len(lines) == 1, result.stdout[-500:]
    snapshots: list[Snapshot] = json.loads(lines[0])
    assert len(snapshots) == len(actions)
    return snapshots


@cases
@given(
    st.lists(
        st.one_of(
            st.tuples(st.just("add"), st.sampled_from([1, 10])),
            st.tuples(st.just("discard"), st.integers(0, 9)),
        ),
        min_size=1,
        max_size=25,
    )
)
@example([("add", 1)] * 9 + [("discard", 8), ("add", 10)])
@example([("discard", 1)])
def test_pack(actions: list[Action]) -> None:
    pack: list[int] = []
    for (op, value), state in zip(actions, run_game([0], actions), strict=True):
        accepted = len(pack) < 8 if op == "add" else 1 <= value <= len(pack)
        if accepted:
            if op == "add":
                pack.append(value)
            else:
                pack.pop(value - 1)
        assert state["accepted"] == accepted
        assert state["items"] == pack
        assert state["free"] + len(pack) == 8


@cases
@given(
    st.lists(
        st.tuples(st.sampled_from(["join", "leave"]), st.integers(1, 7)),
        min_size=1,
        max_size=25,
    )
)
@example([("join", i) for i in range(1, 8)] + [("leave", 3), ("join", 7)])
@example([("join", 1), ("join", 1)])
@example([("join", 1), ("leave", 2), ("leave", 1), ("leave", 1)])
def test_membership(actions: list[Action]) -> None:
    party: list[int] = []
    for (op, hero), state in zip(actions, run_game([0] * 7, actions), strict=True):
        before = party.copy()
        if op == "join" and hero not in party and len(party) < 6:
            party.append(hero)
        elif op == "leave" and hero in party:
            party.remove(hero)
        assert state["accepted"] == (party != before), (op, hero, before)
        assert state["party"] == party


def test_duplicate_join_cannot_multiply_gold() -> None:
    actions: list[Action] = [
        ("join", 1),
        ("join", 2),
        ("join", 1),
        ("divide", 0),
        ("reload", 0),
    ]
    joined, divided, reloaded = run_game([3, 0], actions)[-3:]
    assert not joined["accepted"]
    assert divided["party"] == [1, 2]
    assert divided["gold"] == [2, 1]
    assert reloaded == divided


@cases
@given(balances)
@example([2**32 - 1] * 6)
@example([0, 1, 0])
def test_divide(gold: list[int]) -> None:
    order = list(range(len(gold), 0, -1))
    actions: list[Action] = [("join", i) for i in order]
    first, second = run_game(gold, [*actions, ("divide", 0), ("divide", 0)])[-2:]
    shares = [first["gold"][i - 1] for i in order]
    assert sum(shares) == sum(gold)
    assert shares == sorted(shares, reverse=True)
    assert max(shares) - min(shares) <= 1
    assert first == second


@cases
@given(st.lists(st.integers(0, (2**32 - 1) // 6), min_size=1, max_size=6))
def test_pool(gold: list[int]) -> None:
    # The combined balance must fit in the receiving hero's purse.
    actions: list[Action] = [("join", i) for i in range(1, len(gold) + 1)]
    pooled, restored = run_game(gold, [*actions, ("pool", len(gold)), ("reload", 0)])[
        -2:
    ]
    assert pooled["gold"] == [0] * (len(gold) - 1) + [sum(gold)]
    assert pooled == restored


@cases
@given(balances, items)
def test_reload(gold: list[int], pack: list[int]) -> None:
    actions: list[Action] = [("join", i) for i in range(len(gold), 0, -1)]
    actions.extend(("add", item) for item in pack)
    before, after, again = run_game(gold, [*actions, ("reload", 0), ("reload", 0)])[-3:]
    for key in ("party", "gold", "items", "free"):
        assert before.get(key) == after.get(key) == again.get(key)
