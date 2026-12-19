from __future__ import annotations

import os
import subprocess
from pathlib import Path

from sorcery_test.adapters.native import CMake, output
from sorcery_test.adapters.tools import git, run
from sorcery_test.domain.config import Command, Settings
from sorcery_test.domain.session import JourneyError

CHECKS = "-*,bugprone-use-after-move,performance-unnecessary-value-param,bugprone-dangling-handle"
SOURCE = "automation/src/sorcery_test"
REPORTS = Path("build/automation")
GATES = ("suppressions", "oo", "coupling", "layers", "design")
ADOPTION = "dca67aabe9130039b12b38e29e8a365569aec228"


def base_ref(args: tuple[str, ...]) -> str:
    ref = args[0] if args else "origin/integration/alpha-3"
    commit = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
    return git("merge-base", commit, "HEAD")


def architecture(base: str) -> None:
    # During initial adoption the fork's parent has no measurements. Only use the
    # first four reviewed baselines when that commit lies between base and HEAD.
    if not git("ls-tree", base, "--", ".punt-labs/oo-ratchet/oo-baseline.json"):
        base = _measured_base(base)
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
        print(f"{gate} (base {base[:10]}): {result.returncode}")
        if result.returncode:
            print(result.stdout.decode())
            failures.append(gate)
    if failures:
        raise JourneyError(f"Architecture checks failed: {failures}")


def _measured_base(base: str) -> str:
    # Dave's branch has no Python package. Compare his C++ changes separately
    # and measure the fork's Python edits against the published integration branch.
    if git("branch", "-r", "--points-at", base, "--list", "upstream/Alpha_3"):
        fork = base_ref(())
        git("merge-base", "--is-ancestor", ADOPTION, fork)
        return fork
    git("merge-base", "--is-ancestor", base, ADOPTION)
    git("merge-base", "--is-ancestor", ADOPTION, "HEAD")
    return ADOPTION


def automation() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    run(["uv", "lock", "--check"])
    run(["ruff", "format", "--check", "automation"])
    run(["ruff", "check", "automation"])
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


def properties(out: Path) -> None:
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
    files = args or ("src/display/ui/menunavigation.cpp", "src/types/meta.cpp")
    run(
        [
            "clang-tidy",
            "-p",
            _index(config),
            f"--checks={CHECKS}",
            "--header-filter=/(inc|src)/",
            *files,
        ],
        timeout=1200,
    )


def quality(config: Settings, base: str) -> None:
    run(["git", "diff", "--check", base])
    run(["git-clang-format", "--diff", base, "--", "src", "inc", "tests"])
    diff = run(
        ["git", "diff", "-U0", "--no-color", base, "--", "src", "inc", "tests"], capture=True
    )
    run(
        [
            "clang-tidy-diff",
            "-p1",
            "-j",
            "2",
            "-path",
            _index(config),
            f"-checks={CHECKS}",
            "-warnings-as-errors=*",
            "-quiet",
        ],
        data=diff,
        timeout=1200,
    )
    files = run(
        ["git", "diff", "-z", "--name-only", "--diff-filter=ACMR", base, "--", "src/*.cpp"],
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
