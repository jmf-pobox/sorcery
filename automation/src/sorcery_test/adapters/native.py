"""Build Sorcery and collect native test outcomes from CMake and CTest."""

from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Self, final

from sorcery_test.adapters.tools import run
from sorcery_test.domain.config import LABELS, Command, Settings
from sorcery_test.domain.session import JourneyError

OUT = Path("build/nix")
EXTRA = {
    Command.INDEX: "-DSORCERY_PORTABLE_ENUMS=ON",
    Command.COVERAGE: "-DCMAKE_CXX_FLAGS=--coverage -fprofile-update=atomic -g1",
    Command.SANITIZE: (
        "-DCMAKE_CXX_FLAGS=-fsanitize=address,undefined "
        "-fno-omit-frame-pointer -fno-sanitize-recover=all -g1"
    ),
}


def output(target: Command) -> Path:
    """Select a separate tree for builds with incompatible compiler flags."""
    return OUT / target.value if target in EXTRA else OUT


def artwork() -> None:
    """Raise JourneyError for empty artwork or unresolved Git LFS pointers."""
    files = run(["git", "ls-files", "-z", "gfx/*.tga"], capture=True).split(b"\0")
    if not files[0]:
        raise JourneyError("No tracked artwork in this checkout")
    for raw in filter(None, files):
        path = Path(os.fsdecode(raw))
        with path.open("rb") as stream:
            header = stream.read(80)
        if not header or b"git-lfs.github.com/spec" in header:
            raise JourneyError(f"Missing artwork: {path}. Run git lfs pull.")


def junit_passes(path: Path) -> set[str]:
    """Return only successful tests that actually ran."""
    tests = ET.parse(path).findall("testcase")
    return {
        test.attrib["name"]
        for test in tests
        if test.get("status", "run") == "run"
        and not any(
            test.find(tag) is not None for tag in ("skipped", "failure", "error")
        )
    }


@final
class CMake:
    """Run the native toolchain in a single build tree."""

    _settings: Settings
    _out: Path

    def __new__(cls, settings: Settings, out: Path) -> Self:
        """Bind the build settings to the chosen output directory."""
        self = super().__new__(cls)
        self._settings = settings
        self._out = out
        return self

    def configure(self, target: Command) -> None:
        """Configure a debug build with tests and the requested instrumentation."""
        if target != Command.INDEX:
            artwork()
        options = [EXTRA[target]] if target in EXTRA else []
        run(
            [
                "cmake",
                "-S",
                ".",
                "-B",
                self._out,
                "-G",
                "Ninja",
                "-DCMAKE_BUILD_TYPE=Debug",
                "-DSORCERY_BUILD_TESTS=ON",
                *self._settings.flags,
                "-DSORCERY_GUI_PROBES=ON",
                *options,
            ],
            timeout=900,
        )

    def compile(self) -> None:
        """Compile the configured game and test targets."""
        run(
            ["cmake", "--build", self._out, "-j", str(self._settings.jobs)],
            timeout=3600,
        )

    def play(self, args: tuple[str, ...]) -> None:
        """Replace the runner with the desktop game using the supplied arguments."""
        exe = self._out / "dist/sorcery"
        os.execv(exe, [str(exe), *args])

    def registered(self) -> set[str]:
        """Return the test names registered in this build tree."""
        report = run(
            ["ctest", "--test-dir", self._out, "--show-only=json-v1"], capture=True
        )
        return {test["name"] for test in json.loads(report)["tests"]}

    def run_tests(self, target: Command) -> set[str]:
        """Run the selection and require at least one passing test.

        Raises:
            JourneyError: No test completed successfully.
            subprocess.CalledProcessError: CTest reported failure.
        """
        options = ["-L", LABELS[target]] if target in LABELS else []
        env = {}
        if target == Command.STRESS:
            options.extend(["--repeat", f"until-fail:{self._settings.repetitions}"])
        if target == Command.SANITIZE and not self._settings.darwin:
            env["LD_LIBRARY_PATH"] = os.pathsep.join(
                filter(
                    None, [os.environ["SORCERY_SDL3_LIB"], os.getenv("LD_LIBRARY_PATH")]
                )
            )
        report = self._out / f"{target}.xml"
        report.unlink(missing_ok=True)
        run(
            [
                "ctest",
                "--test-dir",
                self._out,
                "--output-on-failure",
                "--no-tests=error",
                "--output-junit",
                report.resolve(),
                *options,
            ],
            env=env,
            timeout=1800,
        )
        passed = junit_passes(report)
        if not passed:
            raise JourneyError(f"No passing CTests for {target}")
        return passed
