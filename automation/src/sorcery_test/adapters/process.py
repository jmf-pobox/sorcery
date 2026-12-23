"""Stage Sorcery with private configuration and empty saves."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from sorcery_test.gamekit import process
from sorcery_test.gamekit.process import GameProcess

__all__ = ["GameProcess", "isolated_game", "launch"]


@contextmanager
def isolated_game(out: Path) -> Iterator[Path]:
    """Yield a disposable game copy with private configuration and empty saves."""
    dist = out.resolve() / "dist"
    with TemporaryDirectory(prefix="sorcery-") as directory:
        root = Path(directory)
        shutil.copy2(dist / "sorcery", root / "sorcery")
        for name in ("cfg", "dat"):
            shutil.copytree(name, root / name)
        for name in ("doc", "gfx", "sfx", "vfx"):
            (root / name).symlink_to(dist / name, target_is_directory=True)
        for name in ("characters", "states"):
            (root / "sav" / name).mkdir(parents=True)
        yield root


def launch(
    root: Path, log: Path, environment: dict[str, str], *args: str
) -> AbstractContextManager[GameProcess]:
    """Launch Sorcery from its isolated game directory."""
    return process.launch(root / "sorcery", log, environment, *args)
