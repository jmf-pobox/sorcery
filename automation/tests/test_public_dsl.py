"""Exercise the imports used by scenario and gameplay authors."""

from sorcery_test.adapters import play, variations
from sorcery_test.dsl import Effects, Game, Placement, Scenario, load_scenario, start


def test_public_dsl() -> None:
    assert start is play.start
    assert Game is play.Game
    assert load_scenario is variations.load_scenario
    assert Effects is variations.Effects
    assert Placement is variations.Placement
    assert Scenario is variations.Scenario
    assert Scenario is play.Scenario
    assert load_scenario is play.load_scenario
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
