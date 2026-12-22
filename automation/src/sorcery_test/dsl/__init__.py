"""Build a Sorcery scenario, play it and check the observed game state."""

from __future__ import annotations

from sorcery_test.domain.variation import Effects, Placement, Scenario
from sorcery_test.dsl.actions import Game, start
from sorcery_test.dsl.scenarios import load_scenario

__all__ = ["Effects", "Game", "Placement", "Scenario", "load_scenario", "start"]
