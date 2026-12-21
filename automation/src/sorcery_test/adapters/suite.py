"""Connect each requested check to its native tools and report directory."""

from __future__ import annotations

from pathlib import Path

from sorcery_test.adapters import checks, reports, visual
from sorcery_test.adapters.expedition import play_scenario, run_game
from sorcery_test.adapters.native import CMake, output
from sorcery_test.application.native import Native
from sorcery_test.application.suite import Suite
from sorcery_test.domain.config import LABELS, Command, Settings
from sorcery_test.domain.trace import Trace


def replay(args: tuple[str, ...]) -> Trace:
    """Load a recording or raise ValueError if it is missing or malformed."""
    path = Path(args[0]) if args else output(Command.REPLAY) / "last-failure.replay"
    if not path.is_file():
        raise ValueError(f"No recording at {path}")
    return Trace.parse(path.read_text())


def scenario(config: Settings, target: Command, args: tuple[str, ...]) -> None:
    """Build the requested game variant and exercise it in isolation."""
    out = output(target)
    native = Native(CMake(config, out))
    trace = (
        replay(args)
        if target == Command.REPLAY
        else Suite(target).scenario_trace(config.seed)
    )
    native.build(target)
    if target == Command.COVERAGE:
        reports.reset(out)
    if target in (Command.STRESS, Command.VERIFY, Command.COVERAGE):
        native.test(target)
    if target == Command.VERIFY:
        reports.libraries(out, config.darwin)
        checks.lint(config, ())
    run_game(config, target, trace, out)
    _report_results(target, out)


def _report_results(target: Command, out: Path) -> None:
    """Process evidence produced by Linux coverage and visual tests."""
    if target == Command.COVERAGE:
        reports.coverage(out)
    if target == Command.VISUAL:
        visual.compare(out)


def dispatch(config: Settings, target: Command, args: tuple[str, ...]) -> None:
    """Run checks in order, stopping at the first failure."""
    for operation in Suite(target).operations():
        if target == Command.ALL and operation == Command.COMPARE:
            visual.compare(output(Command.COVERAGE))
        else:
            execute(config, operation, args)


def build_game(config: Settings) -> Path:
    """Build the game with scenario support and return its output directory."""
    out = output(Command.BUILD)
    Native(CMake(config, out)).build()
    return out


def execute(config: Settings, target: Command, args: tuple[str, ...]) -> None:
    """Run one operation using its dedicated build directory."""
    if target in (Command.LEVEL_SEVEN, Command.SCENARIO):
        play_scenario(build_game(config), target, args)
    elif target in LABELS or target in (
        Command.BUILD,
        Command.TEST,
        Command.PLAY,
        Command.INDEX,
        Command.SANITIZE,
    ):
        Native(CMake(config, output(target))).run(target, args)
    elif target in (
        Command.LINT,
        Command.QUALITY,
        Command.ARCHITECTURE,
        Command.GOAL,
        Command.AUTOMATION,
        Command.PROPERTIES,
    ):
        check(config, target, args)
    elif target == Command.COMPARE:
        visual.compare(Path(args[0]) if args else output(target))
    else:
        scenario(config, target, args)


def check(config: Settings, target: Command, args: tuple[str, ...]) -> None:
    """Select static analysis, automation or generated native tests."""
    if target == Command.LINT:
        checks.lint(config, args)
    elif target == Command.QUALITY:
        checks.quality(config, checks.base_ref(args))
    elif target in {Command.ARCHITECTURE, Command.GOAL}:
        checks.architecture(checks.base_ref(args), goal_only=target is Command.GOAL)
    elif target == Command.PROPERTIES:
        checks.properties(build_game(config))
    else:
        checks.automation()
