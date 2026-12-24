"""Exercise the scanner routing with real Git commits and isolated refs."""

import os
import subprocess
from pathlib import Path

import pytest

from sorcery_test.adapters.tools import git

SCRIPT = Path(__file__).resolve().parents[2] / "nix/sonar-branch.sh"


@pytest.mark.parametrize("alpha", [3, 4])
def test_sonar_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, alpha: int
) -> None:
    monkeypatch.chdir(tmp_path)
    integration = f"integration/alpha-{alpha}"
    analysis = f"branch-integration-alpha-{alpha}"
    git("init", "-q", "-b", integration)
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Coverage test")
    git("commit", "--allow-empty", "-qm", "base")
    base = git("rev-parse", "HEAD")
    git("commit", "--allow-empty", "-qm", "head")
    head = git("rev-parse", "HEAD")

    def route(event: str, target: str) -> str:
        return subprocess.check_output(
            ["bash", SCRIPT],
            env=os.environ
            | {
                "GITHUB_EVENT_NAME": event,
                "TARGET": target,
                "BASE": base,
                "PR_NUMBER": "47",
                "GITHUB_HEAD_REF": "fix/stairs+coverage",
                "PR_HEAD": head,
            },
            text=True,
            timeout=10,
        ).strip()

    for event in ("push", "workflow_dispatch"):
        flags = route(event, integration)
        assert f"-Dsonar.branch.name={analysis}" in flags
        assert f"-Dsonar.scm.revision={head}" in flags
        assert f"-Dsonar.projectVersion=0.{alpha}.0" in flags
        assert "sonar.pullrequest" not in flags
    git("update-ref", f"refs/remotes/origin/{analysis}", base)
    git("update-ref", f"refs/remotes/origin/{integration}", base)
    flags = route("pull_request", analysis)
    assert f"-Dsonar.pullrequest.base={analysis}" in flags
    assert "-Dsonar.pullrequest.key=47" in flags
    assert "-Dsonar.pullrequest.branch=fix/stairs+coverage" in flags
    assert "sonar.branch.name" not in flags
    assert git("rev-parse", f"refs/remotes/origin/{analysis}") == base
    assert git("rev-parse", "HEAD") == head
    assert route("push", "master") == ""
    assert route("pull_request", "master") == ""
    with pytest.raises(subprocess.CalledProcessError):
        route("pull_request", integration)
    git("switch", "--detach", base)
    with pytest.raises(subprocess.CalledProcessError):
        route("pull_request", analysis)
    git("switch", "--detach", head)
    git("update-ref", f"refs/remotes/origin/{integration}", head)
    with pytest.raises(subprocess.CalledProcessError):
        route("pull_request", analysis)
