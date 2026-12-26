"""Check pack selection and input safety without a display."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest

from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.equipment import Equipment
from sorcery_test.adapters.observations import Observations


def test_select_duplicate(tmp_path: Path) -> None:
    c = Mock(spec=Controls, reports=Observations(tmp_path, "gear", 42))
    c.inspect.return_value = {"name": "Gareth", "inventory": [{"type": "HELM"}] * 6}
    small = Equipment(c, ("Gareth", "Mira"))
    with pytest.raises(ValueError, match="six-member"):
        small.trade("Gareth", "HELM", "Mira")
    c.inspect.assert_not_called()
    gear = Equipment(c, ("Gareth", "Mira", "Pip", "Clara", "Ansel", "Rowan"))
    for occurrence in (0, 7):
        with pytest.raises(ValueError, match="HELM"):
            gear.equip("Gareth", "HELM", occurrence=occurrence)
    c.click.assert_not_called()
    gear.equip("Gareth", "HELM", occurrence=6)
    c.click.assert_called_with("equip HELM #6", 510, 365)
    gear.remove("Gareth", "HELM")
    c.click.assert_called_with("remove HELM #1", 510, 260)
    gear.trade("Gareth", "HELM", "Mira")
    c.click.assert_called_with("give to Mira", 510, 281)
    gear.invoke("Gareth", "HELM")
    c.capture.assert_called_with("invoke-result")
    with pytest.raises(ValueError, match="Unknown"):
        gear.trade("Gareth", "HELM", "Missing")
