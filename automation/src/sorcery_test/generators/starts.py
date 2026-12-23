"""Seeded exploration cases for property tests against the running game."""

from __future__ import annotations

import json
import random
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path

from sorcery_test.domain.trace import Trace
from sorcery_test.dsl import Game, Placement, Scenario, load_scenario, start
from sorcery_test.gamekit.reduction import Failure, shrink

BASE = Path("scenarios/parties/experienced-six.json")
# Each square is also exercised by the live variation tests.
SQUARES = (Placement(), Placement(depth=-1, x=0, y=1), Placement(depth=-9, x=8, y=1))


@dataclass(frozen=True, slots=True)
class Change:
    """Describe one removable override to a hero's starting state."""

    hero: str
    field: str
    value: int | str


@dataclass(frozen=True, slots=True)
class Case:
    """Keep the seed, roster edits and starting square together."""

    seed: int
    changes: tuple[Change, ...]
    square: Placement = Placement()

    @classmethod
    def generate(cls, seed: int) -> Case:
        """Choose repeatable character changes and a playable starting square."""
        rng = random.Random(Trace.parse_seed(str(seed)))
        changes = []
        for index, hero in enumerate(json.loads(BASE.read_bytes())["party"]):
            name = hero["name"]
            changes.append(Change(name, "hp", rng.randint(1, hero["max_hp"])))
            changes.append(Change(name, "gold", rng.randrange(1000)))
            if index and rng.choice((True, False)):
                changes.append(Change(name, "status", "HELD"))
        square = rng.choice(SQUARES)
        facing = rng.choice(("NORTH", "EAST", "SOUTH", "WEST"))
        return cls(
            seed,
            tuple(changes),
            Placement.model_validate(square.model_dump() | {"facing": facing}),
        )

    def scenario(self) -> Scenario:
        """Apply the remaining edits to a fresh base party."""
        overrides: dict[str, dict[str, object]] = {}
        for change in self.changes:
            overrides.setdefault(change.hero, {})[change.field] = change.value
        return load_scenario(BASE).derive(
            f"generated-{self.seed}", characters=overrides, placement=self.square
        )

    def reductions(self) -> Iterator[Case]:
        """Try the default square and progressively smaller groups of deletions."""
        if self.square != Placement():
            yield replace(self, square=Placement())
        # Drop blocks first, then try each remaining change individually.
        width = len(self.changes)
        while width:
            for i in range(0, len(self.changes), width):
                yield replace(
                    self, changes=self.changes[:i] + self.changes[i + width :]
                )
            width //= 2


def _run(case: Case, check: Callable[[Game], None]) -> Failure | None:
    # Only a reported gameplay expectation can justify reducing a case.
    # Invalid scenarios, process exits and other exceptions propagate.
    evidence = None
    try:
        with start(case.scenario(), seed=case.seed) as game:
            evidence = game.evidence
            check(game)
    except AssertionError:
        if evidence is None:
            raise
        data = json.loads((evidence / "failure.json").read_bytes())
        if data["field"] == "execution":
            raise
        identity = tuple(
            data[key] for key in ("index", "action", "field", "expected", "revision")
        )
        return Failure(evidence, identity)
    return None


def minimize(case: Case, check: Callable[[Game], None]) -> Path:
    """Remove changes until no single deletion preserves this failure."""
    case, history, runs = shrink(case, Case.reductions, lambda c: _run(c, check))
    directory = history[-1]
    (directory / "shrink.json").write_text(
        json.dumps(
            {
                "seed": case.seed,
                "runs": runs,
                "failures": [str(path) for path in history],
                "changes": case.scenario().changes,
            },
            indent=2,
        )
    )
    return directory
