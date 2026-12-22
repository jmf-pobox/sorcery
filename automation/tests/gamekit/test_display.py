"""Exercise X server startup failures without accessing the host display."""

import os
import select
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from sorcery_test.gamekit import JourneyError, display


@pytest.mark.parametrize("ready", [True, False])
def test_unusable_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ready: bool
) -> None:
    server = Mock()
    server.wait.side_effect = [subprocess.TimeoutExpired("Xvfb", 5), 0]

    def start(args: list[str], **options: object) -> Mock:
        assert args[-1] == "1280x720x24"
        os.write(int(args[2]), b"invalid\n")
        return server

    monkeypatch.setattr(subprocess, "Popen", start)
    monkeypatch.setattr(select, "select", lambda *a: ([1] if ready else [], [], []))
    with (
        pytest.raises(JourneyError, match="private display" if ready else "15 seconds"),
        display.xvfb(tmp_path, "1280x720x24"),
    ):
        pytest.fail("Should not send input on an unverified display")
    server.terminate.assert_called_once()
    server.kill.assert_called_once()
