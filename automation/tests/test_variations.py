"""Derive named expeditions without modifying their ancestors."""

import json
from pathlib import Path

import pytest

from sorcery_test.adapters.variations import load_scenario
from sorcery_test.domain.variation import Effects, Placement

SOURCE = Path("tests/fixtures/experienced-six.json")


def test_derive(tmp_path: Path) -> None:
    original = SOURCE.read_bytes()
    base = load_scenario(SOURCE)
    less = base.derive("last-calfo", characters={"Clara": {"divine": {2: 0}}})
    assert less.changes == {"Clara.divine.2": [1, 0]}
    assert json.loads(base.roster) == json.loads(original)
    assert SOURCE.read_bytes() == original
    changed = less.derive(
        "injured",
        characters={
            "Gareth": {"hp": 3},
            "Mira": {"poison": 2},
            "Clara": {"status": "DEAD", "hp": 0},
        },
        placement=Placement(depth=-9, x=8, y=1, facing="NORTH"),
        effects=Effects(light_turns=17, maporfic=True),
    )
    assert json.loads(changed.roster)["party"][3]["divine"][1] == 0
    assert "Clara.divine.2" not in changed.changes
    resolved = tmp_path / "snapshot.json"
    resolved.write_text(changed.resolve())
    assert load_scenario(resolved).resolve() == changed.resolve()
    assert changed.derive("same", characters={"Gareth": {"hp": 3}}).changes == {}


def test_files(tmp_path: Path) -> None:
    source = tmp_path / "base.json"
    source.write_bytes(SOURCE.read_bytes())
    variant = tmp_path / "variant.json"
    variant.write_text(
        '{"extends":"base.json","characters":{"Clara":{"divine":{"2":0}}}}'
    )
    assert load_scenario(variant).changes == {"Clara.divine.2": [1, 0]}
    source.write_text('{"extends":"variant.json"}')
    with pytest.raises(ValueError, match="cycle"):
        load_scenario(variant)
    source.unlink()
    with pytest.raises(ValueError, match="Missing"):
        load_scenario(variant)


@pytest.mark.parametrize(
    "delta",
    [
        '{"Nobody":{"hp":1}}',
        '{"Clara":{"hp":true}}',
        '{"Gareth":{"hps":1}}',
        '{"Clara":{"divine":{"8":1}}}',
        '{"Mira":{"poison":-1}}',
        '{"Clara":{"hp":0}}',
        '{"Clara":{"status":"DEAD"}}',
        '{"Clara":{"hp":1,"hp":2}}',
    ],
)
def test_bad_changes(tmp_path: Path, delta: str) -> None:
    source = tmp_path / "bad.json"
    source.write_text('{"extends":"base.json","characters":' + delta + "}")
    (tmp_path / "base.json").write_bytes(SOURCE.read_bytes())
    with pytest.raises(ValueError):
        load_scenario(source)
