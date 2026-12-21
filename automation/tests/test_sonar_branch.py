"""Exercise the scanner routing with real Git commits and isolated refs."""

import os
import subprocess
from pathlib import Path

import pytest

from sorcery_test.adapters.tools import git

SCRIPT = Path(__file__).resolve().parents[2] / "nix/sonar-branch.sh"


def test_sonar_branch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    git("init", "-q", "-b", "integration/alpha-3")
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
            },
            text=True,
            timeout=10,
        ).strip()

    for event in ("push", "workflow_dispatch"):
        flags = route(event, "integration/alpha-3")
        assert "-Dsonar.branch.name=branch-integration-alpha-3" in flags
        assert f"-Dsonar.scm.revision={head}" in flags
        assert "-Dsonar.projectVersion=0.3.0" in flags
        assert "sonar.pullrequest" not in flags
    git("update-ref", "refs/remotes/origin/branch-integration-alpha-3", base)
    git("update-ref", "refs/remotes/origin/integration/alpha-3", base)
    flags = route("pull_request", "branch-integration-alpha-3")
    assert "-Dsonar.pullrequest.base=branch-integration-alpha-3" in flags
    assert "-Dsonar.pullrequest.key=47" in flags
    assert "-Dsonar.pullrequest.branch=fix/stairs+coverage" in flags
    assert "sonar.branch.name" not in flags
    assert git("rev-parse", "refs/remotes/origin/branch-integration-alpha-3") == base
    assert git("rev-parse", "HEAD") == head
    assert route("push", "master") == ""
    assert route("pull_request", "master") == ""
    with pytest.raises(subprocess.CalledProcessError):
        route("pull_request", "integration/alpha-3")
    git("update-ref", "refs/remotes/origin/integration/alpha-3", head)
    with pytest.raises(subprocess.CalledProcessError):
        route("pull_request", "branch-integration-alpha-3")
