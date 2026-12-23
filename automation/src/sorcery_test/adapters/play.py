"""Keep existing player scripts working; new tests import sorcery_test.dsl."""

from __future__ import annotations

from sorcery_test.dsl import Game, Scenario, load_scenario, start

__all__ = ["Game", "Scenario", "load_scenario", "start"]
