"""Define the commands, platform restrictions and validated run settings."""

from __future__ import annotations

from enum import StrEnum
from typing import final

from pydantic import BaseModel, ConfigDict, Field


class Command(StrEnum):
    """Identify a supported operation by its command-line spelling."""

    BUILD = "build"
    INDEX = "index"
    PLAY = "play"
    LEVEL_SEVEN = "level-seven"
    SCENARIO = "scenario"
    TEST = "test"
    UNIT = "unit"
    COMPONENT = "component"
    INTEGRATION = "integration"
    REWARDS = "rewards"
    CHESTS = "chests"
    MENU = "menu"
    SAVES = "saves"
    STARTUP = "startup"
    SMOKE = "smoke"
    GAMEPLAY = "gameplay"
    REPLAY = "replay"
    VISUAL = "visual"
    COMPARE = "compare"
    VERIFY = "verify"
    ALL = "verify-all"
    LINT = "lint"
    QUALITY = "quality"
    ARCHITECTURE = "architecture"
    GOAL = "goal"
    AUTOMATION = "automation"
    PROPERTIES = "properties"
    COVERAGE = "coverage"
    STRESS = "stress"
    SANITIZE = "sanitize"


@final
class Settings(BaseModel):
    """Validate the build limits, platform and random seed for one invocation."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    jobs: int = Field(default=6, gt=0)
    repetitions: int = Field(default=10, gt=0)
    seed: int = Field(default=12345, ge=0, le=2**32 - 1)
    darwin: bool = False
    flags: tuple[str, ...] = ()

    def validate_command(self, command: Command, args: tuple[str, ...]) -> None:
        """Reject unavailable commands and unexpected arguments with ValueError."""
        if self.darwin and command in LINUX_ONLY:
            raise ValueError(f"{command} requires Linux X11")
        if command in {Command.PLAY, Command.LINT, Command.SCENARIO}:
            return
        limit = int(command in _OPTIONAL_ARGUMENT)
        if len(args) > limit:
            raise ValueError(f"Unexpected arguments for {command}")


LINUX_ONLY = frozenset(
    {
        Command.COVERAGE,
        Command.GAMEPLAY,
        Command.VISUAL,
        Command.COMPARE,
        Command.REPLAY,
        Command.STRESS,
        Command.ALL,
    }
)
LABELS = {
    Command.UNIT: "^unit$",
    Command.COMPONENT: "^component$",
    Command.INTEGRATION: "^integration$",
    Command.REWARDS: "^rewards$",
    Command.CHESTS: "^chests$",
    Command.MENU: "^input$",
    Command.SAVES: "^(persistence|compatibility)$",
}


_OPTIONAL_ARGUMENT = frozenset(
    {
        Command.LEVEL_SEVEN,
        Command.REPLAY,
        Command.QUALITY,
        Command.ARCHITECTURE,
        Command.GOAL,
        Command.COMPARE,
    }
)
