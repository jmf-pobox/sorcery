from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Annotated

import typer

from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.native import CMake, output
from sorcery_test.adapters.process import isolated_game, launch
from sorcery_test.adapters.tools import git, settings
from sorcery_test.application.native import Native
from sorcery_test.application.session import Session
from sorcery_test.domain.config import Command, validate
from sorcery_test.domain.session import JourneyError


def startup(out: Path = Path("build/nix")) -> None:
    """Check that a disposable Sorcery process reaches the main menu."""
    log = out / "smoke.log"
    log.write_text("")
    with isolated_game(out) as root, private_display(root) as env, launch(root, log, env) as game:
        Session(game).expect("MAINMENU")
    typer.echo("Sorcery presented MAINMENU")


app = typer.Typer(add_completion=False, pretty_exceptions_enable=False)


@app.command(context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def execute(
    ctx: typer.Context, command: Annotated[Command, typer.Argument()] = Command.VERIFY
) -> None:
    """Build and test Sorcery. Pass game options after play --."""
    try:
        config = settings()
        args = tuple(ctx.args)
        validate(command, args, config)
        os.chdir(git("rev-parse", "--show-toplevel"))
        if command == Command.STARTUP:
            startup()
        else:
            Native(CMake(config, output(command))).run(command, args)
    except (ValueError, OSError, JourneyError, subprocess.SubprocessError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2 if isinstance(exc, ValueError) else 1) from exc
