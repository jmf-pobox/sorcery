"""Exercise the imports used by scenario and gameplay authors."""

import json

from sorcery_test.dsl import Effects, Placement, Scenario, load_scenario


def test_public_dsl() -> None:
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
    assert source.effects.light_turns == 0
    assert changed.roster == source.roster
    snapshot = json.loads(changed.resolve())
    assert snapshot["placement"]["facing"] == "NORTH"
    assert snapshot["effects"]["light_turns"] == 3
    assert snapshot["roster"]["party"][0]["hp"] == 3
