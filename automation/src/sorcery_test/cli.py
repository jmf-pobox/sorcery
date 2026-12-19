from __future__ import annotations

from pathlib import Path

import typer

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.process import isolated_game, launch
from sorcery_test.application.session import Session


def startup(out: Path = Path("build/nix")) -> None:
    """Check that a disposable Sorcery process reaches the main menu."""
    log = out / "smoke.log"
    log.write_text("")
    with isolated_game(out) as root, private_display(root) as env, launch(root, log, env) as game:
        Session(game).expect("MAINMENU")
    typer.echo("Sorcery presented MAINMENU")


def main() -> None:
    typer.run(startup)
