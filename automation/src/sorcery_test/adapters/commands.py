"""Translate command-line arguments and failures into shell exit codes."""

from __future__ import annotations

import os
import subprocess
from typing import Annotated

import typer

from sorcery_test.adapters.suite import dispatch
from sorcery_test.adapters.tools import git, settings
from sorcery_test.domain.config import Command, validate
from sorcery_test.domain.session import JourneyError

app = typer.Typer(add_completion=False, pretty_exceptions_enable=False)


@app.command(
    context_settings={"allow_extra_args": True, "ignore_unknown_options": True}
)
def execute(
    ctx: typer.Context, command: Annotated[Command, typer.Argument()] = Command.VERIFY
) -> None:
    """Build and test Sorcery. Pass game options after play --."""
    try:
        config = settings()
        args = tuple(ctx.args)
        validate(command, args, config)
        os.chdir(git("rev-parse", "--show-toplevel"))
        dispatch(config, command, args)
    except (ValueError, OSError, JourneyError, subprocess.SubprocessError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2 if isinstance(exc, ValueError) else 1) from exc
