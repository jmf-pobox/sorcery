from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Command(StrEnum):
    BUILD = "build"
    INDEX = "index"
    PLAY = "play"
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
    AUTOMATION = "automation"
    PROPERTIES = "properties"
    COVERAGE = "coverage"
    STRESS = "stress"
    SANITIZE = "sanitize"


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    jobs: int = Field(default=6, gt=0)
    repetitions: int = Field(default=10, gt=0)
    seed: int = Field(default=12345, ge=0, le=2**32 - 1)
    darwin: bool = False
    flags: tuple[str, ...] = ()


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


def validate(command: Command, args: tuple[str, ...], settings: Settings) -> None:
    if settings.darwin and command in LINUX_ONLY:
        raise ValueError(f"{command} requires Linux X11")
    if command in {Command.PLAY, Command.LINT}:
        return
    limit = int(command in {Command.REPLAY, Command.QUALITY, Command.ARCHITECTURE, Command.COMPARE})
    if len(args) > limit:
        raise ValueError(f"Unexpected arguments for {command}")
