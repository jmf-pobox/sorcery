"""Expose the installed sorcery-test command."""

from __future__ import annotations

from sorcery_test.adapters.commands import app


def main() -> None:
    """Run the requested check and return its status to the shell."""
    app()
