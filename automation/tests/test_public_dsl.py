"""Exercise the imports used by scenario and gameplay authors."""

from sorcery_test.adapters.play import start as legacy_start
from sorcery_test.adapters.variations import load_scenario as legacy_load
from sorcery_test.dsl import Effects, Game, Placement, Scenario, load_scenario, start


def test_public_dsl() -> None:
    assert start is legacy_start
    assert load_scenario is legacy_load
    assert callable(Game.walk_forward)
    source = load_scenario("injured-party")
    assert isinstance(source, Scenario)
    changed = source.derive(
        "turn north",
        placement=Placement(facing="NORTH"),
        effects=Effects(light_turns=3),
    )
    assert changed.placement.facing == "NORTH"
    assert changed.effects.light_turns == 3
    assert source.placement.facing == "EAST"
