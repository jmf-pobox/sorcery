"""Verify scenario preparation without opening a window on the player's desktop."""

from __future__ import annotations

import sys
import tempfile
from contextlib import nullcontext
from pathlib import Path

import pytest

from sorcery_test.adapters import process, scenario
from sorcery_test.adapters.scenario import ScenarioSession
from sorcery_test.domain.session import JourneyError


@pytest.fixture
def installation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    for name in ("cfg", "dat", "sav/characters", "dist/sav", "dist/cfg"):
        directory = tmp_path / name
        directory.mkdir(parents=True)
        (directory / "sentinel").write_text(name)
    (tmp_path / "dist/sorcery").symlink_to(sys.executable)
    (tmp_path / "expedition.json").write_text('{"version": 1}')
    return tmp_path


@pytest.mark.parametrize("automated", [False, True])
def test_disposable_state(
    installation: Path, automated: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    # macOS can expose the same temporary directory as /var and /private/var.
    alias = installation / "tmp-alias"
    alias.symlink_to(installation, target_is_directory=True)
    monkeypatch.setattr(tempfile, "tempdir", str(alias))
    monkeypatch.setattr(
        scenario, "private_display", lambda root: nullcontext({"DISPLAY": ":fake"})
    )
    source = installation / "expedition.json"
    session = ScenarioSession(installation, source)
    with session.prepare(automated=automated) as prepared:
        root = prepared.root
        assert ("DISPLAY" in prepared.environment) == automated
        assert not (root / "sav/game.json").exists()
        assert not any((root / "sav/characters").iterdir())
        assert (root / "scenario.json").read_bytes() == source.read_bytes()
        script = """from pathlib import Path
import os
assert Path(os.environ['XDG_CONFIG_HOME']).samefile(Path.cwd() / 'cfg')
names = ('cfg/sentinel', 'dat/sentinel', 'sav/characters/sentinel', 'scenario.json')
for name in names:
    Path(name).write_text('changed')
"""
        with process.launch(
            root, root / "game.log", prepared.environment, "-c", script
        ) as child:
            child.finish()
        assert (root / "scenario.json").read_text() == "changed"
    assert not root.exists()
    assert source.read_text() == '{"version": 1}'
    for sentinel in installation.rglob("sentinel"):
        assert sentinel.read_text() == str(sentinel.parent.relative_to(installation))


def test_missing_input_never_starts_the_game(installation: Path) -> None:
    with pytest.raises(JourneyError, match="Missing scenario"):
        ScenarioSession(installation, installation / "missing.json")


def test_cancellation_cleans_up(installation: Path) -> None:
    session = ScenarioSession(installation, installation / "expedition.json")
    root: Path

    def cancel() -> None:
        nonlocal root
        with session.prepare(automated=False) as prepared:
            root = prepared.root
            (root / "cfg/sentinel").write_text("changed")
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        cancel()
    assert not root.exists()
    assert (installation / "cfg/sentinel").read_text() == "cfg"


@pytest.mark.parametrize(
    "text", ["{", "[]", '{"version": 2}', '{"version": true}', '{"version": 1.0}']
)
def test_invalid_input(installation: Path, text: str) -> None:
    source = installation / "bad.json"
    source.write_text(text)
    with pytest.raises(JourneyError, match="scenario"):
        ScenarioSession(installation, source)


@pytest.mark.parametrize(
    "field", ["floor", "depth", "x", "y", "position", "facing", "placement"]
)
def test_unsupported_placement(installation: Path, field: str) -> None:
    source = installation / "expedition.json"
    source.write_text(f'{{"version": 1, "party": [], "{field}": 99}}')
    with pytest.raises(JourneyError, match=field):
        ScenarioSession(installation, source)


def test_no_desktop_fallback(
    installation: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = ScenarioSession(installation, installation / "expedition.json")
    monkeypatch.setattr(scenario, "private_display", lambda root: nullcontext({}))
    monkeypatch.setenv("DISPLAY", ":player")
    with (
        pytest.raises(JourneyError, match="private Xvfb"),
        session.prepare(automated=True),
    ):
        pytest.fail("Private display unavailable")


def test_startup_failure(installation: Path) -> None:
    session = ScenarioSession(installation, installation / "expedition.json")
    root: Path

    def fail() -> None:
        nonlocal root
        with session.prepare(automated=False) as prepared:
            root = prepared.root
            with process.launch(
                root,
                root / "game.log",
                prepared.environment,
                "-c",
                "raise SystemExit(7)",
            ) as child:
                child.finish()

    with pytest.raises(JourneyError, match="status 7"):
        fail()
    assert not root.exists()
    assert (installation / "dist/sav/sentinel").read_text() == "dist/sav"
