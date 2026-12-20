"""Require a successful CI scan on the exact fork pull request commit."""

import json
import subprocess
from pathlib import Path

import pytest

CHECK = Path(__file__).resolve().parents[2] / "nix/verify-preflight.jq"


@pytest.mark.parametrize(
    ("sha", "gate", "result"),
    [
        ("head", "success", 0),
        ("old", "success", 1),
        ("head", "skipped", 1),
        ("head", "failure", 1),
    ],
)
def test_preflight(sha: str, gate: str, result: int) -> None:
    steps = [
        {
            "name": "Measure Python and C++ coverage against the merge base",
            "conclusion": "success",
        },
        {"name": "Check the SonarQube Cloud quality gate", "conclusion": gate},
    ]
    run = {
        "headSha": sha,
        "conclusion": "success",
        "jobs": [{"name": "test", "steps": steps}],
    }
    checked = subprocess.run(
        ["jq", "-e", "--arg", "head", "head", "-f", CHECK],
        input=json.dumps(run),
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert checked.returncode == result, checked.stderr
