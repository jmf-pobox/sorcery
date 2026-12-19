"""Prove the installed checks reject regressions in a disposable repository."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from sorcery_test.adapters.checks import GATES, SOURCE


def test_gates(tmp_path: Path) -> None:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("GIT_", "CI", "GITHUB_"))
    }

    def call(*args: str, success: bool = True) -> str:
        result = subprocess.run(
            args,
            cwd=tmp_path,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=60,
        )
        assert result.returncode == 0 if success else result.returncode != 0, (
            result.stdout
        )
        return result.stdout

    call("git", "init", "-q", "-b", "main")
    shutil.copy("pyproject.toml", tmp_path)
    root = tmp_path / SOURCE
    for layer in ("domain", "adapters", "application"):
        (root / layer).mkdir(parents=True)
        (root / layer / "__init__.py").touch()
    (root / "__init__.py").touch()
    source = root / "domain/model.py"
    clean = """from __future__ import annotations

class Hero:
    def heal(self) -> int:
        return 1
"""
    source.write_text(clean)
    (root / "adapters/game.py").write_text(
        "from __future__ import annotations\n"
        "from sorcery_test.domain.model import Hero\n"
    )

    def commit() -> None:
        call("git", "add", "-f", ".")
        call(
            "git",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )

    commit()
    for gate in GATES[:-1]:
        call("oo-ratchet", gate, "update", SOURCE)
    commit()
    goal = ["oo-ratchet", "goal", "show", SOURCE, "--base-ref", "HEAD"]
    call(*goal)
    source.write_text(clean + "from sorcery_test.adapters.game import Hero\n")
    assert "layers" in call(*goal, success=False)
    source.write_text(clean)
    for gate in GATES:
        args = ["oo-ratchet", gate, "check", SOURCE, "--base-ref", "HEAD"]
        if gate != "design":
            args.append("--require-base")
        call(*args)
        change = {
            "suppressions": "import os  # noqa: F401\n",
            "oo": "class Party:\n    def __init__(self) -> None:\n"
            "        self.heroes = []\n",
        }.get(gate, "from sorcery_test.adapters.game import Hero\n")
        source.write_text(clean + change)
        result = call(*args, success=False)
        assert "error:" not in result.lower(), result
        source.write_text(clean)
        call(*args)
    call(
        "oo-ratchet",
        "oo",
        "check",
        SOURCE,
        "--base-ref",
        "absent",
        "--require-base",
        success=False,
    )
