"""Use real commits and LCOV inputs to check changed-line reporting."""

import json
import subprocess
from pathlib import Path

import pytest

from sorcery_test.adapters.tools import git

SCRIPT = Path(__file__).resolve().parents[2] / "nix/diff-coverage.sh"


def test_changed_lines(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    git("init", "-q", "-b", "main")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Coverage test")
    native = Path("src/maze.cpp")
    python = Path("automation/src/sorcery_test/report.py")
    for path in (native, python):
        path.parent.mkdir(parents=True)
        path.write_text("unchanged\nremoved\n")
    git("add", ".")
    git("commit", "-qm", "base")
    for path in (native, python):
        path.write_text("unchanged\nchanged\nadded\n# comment\n")
    git("commit", "-qam", "change")
    out = Path("build/automation")
    for directory, path, hit in (
        (out, python, 1),
        (Path("build/nix/coverage/reports"), native, 0),
    ):
        directory.mkdir(parents=True)
        (directory / "coverage.info").write_text(
            f"SF:{path.resolve()}\nDA:1,0\nDA:2,1\nDA:3,{hit}\nend_of_record\n"
        )
    subprocess.run(["bash", SCRIPT, "HEAD~1"], check=True, timeout=30)
    report = json.loads((out / "changed.json").read_text())
    assert report["total_num_lines"] == 4
    assert report["total_percent_covered"] == 75
    assert report["src_stats"][str(native)]["violation_lines"] == [3]
    assert report["src_stats"][str(python)]["covered_lines"] == [2, 3]
    assert report["base"] == git("rev-parse", "HEAD~1")
    assert report["head"] == git("rev-parse", "HEAD")
    subprocess.run(["bash", SCRIPT, "HEAD"], check=True, timeout=30)
    assert "No lines with coverage information" in (out / "changed.md").read_text()
    assert "100%" not in (out / "changed.md").read_text()
    assert (
        json.loads((out / "changed.json").read_text())["total_percent_covered"] is None
    )
    (out / "coverage.info").unlink()
    with pytest.raises(subprocess.CalledProcessError):
        subprocess.run(["bash", SCRIPT, "HEAD~1"], check=True, timeout=30)
    assert not (out / "changed.json").exists()
