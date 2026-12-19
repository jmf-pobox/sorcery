"""Collect native coverage reports and check linked libraries."""

from __future__ import annotations

from pathlib import Path

from sorcery_test.adapters.tools import run
from sorcery_test.domain.session import JourneyError


def reset(out: Path) -> None:
    """Remove stale execution counters from the instrumented build."""
    for counter in out.rglob("*.gcda"):
        counter.unlink()


def coverage(out: Path) -> None:
    """Require game counters and enforce the native coverage thresholds."""
    if not (out / "CMakeFiles/sorcery.dir/src/sorcery.cpp.gcda").stat().st_size:
        raise JourneyError("No coverage data from the game")
    reports = out / "reports"
    reports.mkdir(exist_ok=True)
    run(
        [
            "gcovr",
            "-j",
            "4",
            "--root",
            ".",
            "--filter",
            "^(src|inc)/",
            "--exclude-throw-branches",
            "--exclude-unreachable-branches",
            "--fail-under-line",
            "65",
            "--fail-under-branch",
            "53",
            "--fail-under-function",
            "74",
            "--merge-mode-functions",
            "merge-use-line-min",
            "--print-summary",
            "--json-summary",
            reports / "summary.json",
            "--lcov",
            reports / "coverage.info",
            "--html-details",
            reports / "index.html",
            out,
        ],
        timeout=1200,
    )


def libraries(out: Path, darwin: bool) -> None:
    """Raise JourneyError for missing libraries or unexpected host paths."""
    tool = ["otool", "-L"] if darwin else ["ldd"]
    result = run([*tool, out / "dist/sorcery"], capture=True)
    (out / "libraries.txt").write_bytes(result)
    for line in result.splitlines():
        if any(
            pattern in line
            for pattern in (
                b"linuxbrew",
                b"/opt/homebrew/",
                b"/usr/local/",
                b"not found",
            )
        ):
            raise JourneyError(line.decode())
