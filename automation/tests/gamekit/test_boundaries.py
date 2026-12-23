"""Check that the shared tools work without the Sorcery package or game."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

from sorcery_test import gamekit
from sorcery_test.gamekit import JourneyError, process
from sorcery_test.gamekit.tools import run


def test_gamekit_dependencies() -> None:
    root = Path(gamekit.__file__).parent
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0, path
                modules = [node.module or ""]
            else:
                continue
            for module in modules:
                assert (
                    module.partition(".")[0] in sys.stdlib_module_names
                    or module == gamekit.__name__
                    or module.startswith(gamekit.__name__ + ".")
                ), (path, module)


def test_frame_reader(tmp_path: Path) -> None:
    binary = tmp_path / "another-game"
    binary.symlink_to(sys.executable)
    log = tmp_path / "output"
    with process.launch(binary, log, {}, "-c", "import time;time.sleep(30)") as child:
        assert child.screen() == "START"
        with log.open("a") as stream:
            stream.write("other output\nFRAME PLAY\nFRAME PAUSE\n")
        assert child.screen() == "PAUSE"
        before = child.now()
        child.pause(0)
        assert child.now() >= before
    with pytest.raises(JourneyError, match="exited"):
        child.screen()


def test_command_failure_is_visible() -> None:
    with pytest.raises(subprocess.CalledProcessError) as raised:
        run([sys.executable, "-c", "raise SystemExit(4)"])
    assert raised.value.returncode == 4
