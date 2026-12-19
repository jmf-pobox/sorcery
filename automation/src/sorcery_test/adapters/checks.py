"""Run static analysis, architecture checks and Python tests for a checkout."""

from __future__ import annotations

import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from typer import echo

from sorcery_test.adapters.native import CMake, output
from sorcery_test.adapters.tools import git, run
from sorcery_test.domain.config import Command, Settings
from sorcery_test.domain.session import JourneyError

_CLANG_CHECKS = ",".join(
    (
        "-*",
        "bugprone-use-after-move",
        "performance-unnecessary-value-param",
        "bugprone-dangling-handle",
    )
)
SOURCE = "automation/src/sorcery_test"
REPORTS = Path("build/automation")
GATES = ("suppressions", "oo", "coupling", "layers", "design")
ADOPTION = "dca67aabe9130039b12b38e29e8a365569aec228"


def base_ref(args: tuple[str, ...]) -> str:
    """Resolve the requested Git revision to its common ancestor with HEAD."""
    ref = args[0] if args else "origin/integration/alpha-3"
    commit = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
    return git("merge-base", commit, "HEAD")


def architecture(base: str) -> None:
    """Run all five checks and retain a separate JSON report for each gate.

    Raises:
        JourneyError: A baseline is missing or a gate failed.
    """
    base = measured_base(base)
    REPORTS.mkdir(parents=True, exist_ok=True)
    failures = []
    for gate in GATES:
        args = ["oo-ratchet", gate, "check", SOURCE, "--base-ref", base, "--json"]
        if gate != "design":
            args.append("--require-base")
            if os.getenv("SORCERY_POST_MERGE") == "1":
                args.append("--tripwire")
                if gate == "oo":
                    args.append("--allow-no-improvement")
        result = subprocess.run(args, stdout=subprocess.PIPE, timeout=180)
        (REPORTS / f"{gate}.json").write_bytes(result.stdout)
        echo(f"{gate} (base {base[:10]}): {result.returncode}")
        if result.returncode:
            echo(result.stdout.decode(), err=True)
            failures.append(gate)
    if failures:
        raise JourneyError(f"Architecture checks failed: {failures}")


def measured_base(base: str) -> str:
    """Use the fork's Python scores when the C++ base predates the test package.

    Raises:
        JourneyError: A revision lost its baseline after adoption.
        subprocess.CalledProcessError: Required Git history cannot be resolved.
    """
    baseline = ".punt-labs/oo-ratchet/oo-baseline.json"
    if git("ls-tree", base, "--", baseline):
        return base
    if git("merge-base", ADOPTION, base) == ADOPTION:
        raise JourneyError(f"Missing Python baseline at {base}")
    # An upstream commit can be older than the remote tip, or have no remote here.
    fork = base_ref(())
    if git("ls-tree", fork, "--", baseline):
        git("merge-base", "--is-ancestor", ADOPTION, fork)
        return fork
    git("merge-base", "--is-ancestor", fork, ADOPTION)
    git("merge-base", "--is-ancestor", base, ADOPTION)
    git("merge-base", "--is-ancestor", ADOPTION, "HEAD")
    return ADOPTION


def automation() -> None:
    """Check the lockfile, Python style, annotations and test coverage."""
    REPORTS.mkdir(parents=True, exist_ok=True)
    run(["uv", "lock", "--check"])
    run(["ruff", "format", "--check", "automation"])
    run(["ruff", "check", "automation"])
    run(["ruff", "check", "--select", "D,D401", "--ignore", "D105,D107,D417", SOURCE])
    run(["mypy"])
    run(
        [
            "pytest",
            "-q",
            "--cov=sorcery_test",
            f"--junitxml={REPORTS}/pytest.xml",
            "--cov-report=term-missing",
            f"--cov-report=xml:{REPORTS}/coverage.xml",
        ],
        timeout=600,
    )
    _require_lines(REPORTS / "coverage.xml")


def _require_lines(report: Path) -> None:
    # Coverage.py combines lines and branches when branch measurement is enabled.
    totals = ET.parse(report).getroot().attrib
    covered = int(totals["lines-covered"])
    total = int(totals["lines-valid"])
    if total <= 0 or covered * 100 < total * 90:
        raise JourneyError(f"Python line coverage below 90%: {covered}/{total}")
    echo(f"Python line coverage: {covered / total:.2%} ({covered}/{total})")


def properties(out: Path) -> None:
    """Run generated scenarios against the native executable in the given build."""
    REPORTS.mkdir(parents=True, exist_ok=True)
    run(
        [
            "pytest",
            "-q",
            "-m",
            "properties",
            "--hypothesis-show-statistics",
            f"--junitxml={REPORTS}/properties.xml",
        ],
        env={"SORCERY_TEST_BUILD": str(out)},
        timeout=900,
    )


def _index(config: Settings) -> Path:
    path = output(Command.INDEX)
    CMake(config, path).configure(Command.INDEX)
    return path


def lint(config: Settings, args: tuple[str, ...]) -> None:
    """Run clang-tidy on the requested files or a representative pair."""
    files = args or ("src/display/ui/menunavigation.cpp", "src/types/meta.cpp")
    run(
        [
            "clang-tidy",
            "-p",
            _index(config),
            f"--checks={_CLANG_CHECKS}",
            "--header-filter=/(inc|src)/",
            *files,
        ],
        timeout=1200,
    )


def quality(config: Settings, base: str) -> None:
    """Check changed C++ lines and run the fork's architecture checks."""
    run(["git", "diff", "--check", base])
    run(["git-clang-format", "--diff", base, "--", "src", "inc", "tests"])
    diff = run(
        ["git", "diff", "-U0", "--no-color", base, "--", "src", "inc", "tests"],
        capture=True,
    )
    run(
        [
            "clang-tidy-diff",
            "-p1",
            "-j",
            "2",
            "-path",
            _index(config),
            f"-checks={_CLANG_CHECKS}",
            "-warnings-as-errors=*",
            "-quiet",
        ],
        data=diff,
        timeout=1200,
    )
    files = run(
        [
            "git",
            "diff",
            "-z",
            "--name-only",
            "--diff-filter=ACMR",
            base,
            "--",
            "src/*.cpp",
        ],
        capture=True,
    )
    if files:
        run(
            [
                "cppcheck",
                "--enable=warning",
                "--std=c++23",
                "--error-exitcode=1",
                "--quiet",
                *os.fsdecode(files).rstrip("\0").split("\0"),
            ],
            timeout=1200,
        )
    architecture(base)
