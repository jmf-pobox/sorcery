"""Game-independent test support with no dependencies on Sorcery."""

from __future__ import annotations

__all__ = ["JourneyError"]


class JourneyError(RuntimeError):
    """The game did not behave as the scenario required."""
