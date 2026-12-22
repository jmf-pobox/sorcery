"""Check the diagnostic paths for malformed party reports."""

import json
from pathlib import Path

import pytest

from sorcery_test.adapters.party_report import observed_party
from sorcery_test.gamekit.comparison import compare


def test_stable_fields() -> None:
    hero = {
        "derived": {"ATTACK_MODIFIER": 1, "other": 0},
        "known_spells": ["MILWA", "DIOS"],
        "inventory": [{"usable": True, "cursed": False, "type": "HELM"}],
    }
    assert observed_party([hero]) == [
        {
            "derived": {"ATTACK_MODIFIER": 1},
            "known_spells": ["DIOS", "MILWA"],
            "inventory": [{"type": "HELM"}],
        }
    ]
    assert hero["known_spells"] == ["MILWA", "DIOS"]


@pytest.mark.parametrize(
    ("hero", "path"),
    [(None, "party[0]"), ({"inventory": [None]}, "party[0].inventory[0]")],
)
def test_malformed_report(tmp_path: Path, hero: object, path: str) -> None:
    failure = tmp_path / "failure.json"
    with pytest.raises(AssertionError):
        compare(
            {"party": [{"inventory": [{}]}]},
            {"party": observed_party([hero])},
            failure,
            "repeat-test",
        )
    assert json.loads(failure.read_bytes())["field"] == path
