"""Compare stable regions of game screenshots with approved reference images."""

from __future__ import annotations

import subprocess
from pathlib import Path

from typer import echo

from sorcery_test.adapters.tools import run
from sorcery_test.domain.session import JourneyError

# Only compare bright text and borders, outside the animated backgrounds.
REGIONS = {
    "mainmenu": "650x132+189+425",
    "wide": "780x158+250+506",
    "confirm": "720x85+154+256",
    "town": "350x110+339+187",
    "tavern": "350x110+339+187",
    "INN": "320x29+354+185",
    "SHOP": "320x29+354+185",
    "TEMPLE": "520x110+254+148",
    "EDGEOFTOWN": "350x110+339+187",
    "training": "350x110+339+236",
    "maze": "150x36+439+25",
    "automap": "300x445+61+57",
    "camp": "380x152+324+222",
}


def region(out: Path, name: str, geometry: str) -> None:
    """Compare a crop and raise JourneyError for size or pixel differences."""
    image = out / f"{name}.png"
    size = b"1280x720" if name == "wide" else b"1028x600"
    if run(["magick", "identify", "-format", "%wx%h", image], capture=True) != size:
        raise JourneyError(f"Unexpected {name} dimensions (expected {size.decode()})")
    actual = out / "visual" / image.name
    reference = Path("automation/gameplay/visual") / image.name
    run(
        [
            "magick",
            image,
            "-crop",
            geometry,
            "+repage",
            "-colorspace",
            "Gray",
            "-threshold",
            "45%",
            "-strip",
            actual,
        ]
    )
    diff = actual.with_name(f"{name}-diff.png")
    result = subprocess.run(
        ["magick", "compare", "-metric", "AE", reference, actual, diff],
        stderr=subprocess.PIPE,
        timeout=30,
    )
    actual.with_suffix(".txt").write_bytes(result.stderr)
    if result.returncode:
        raise JourneyError(
            f"{name}: {result.stderr.decode().strip()} pixels differ; see {diff}"
        )


def compare(out: Path) -> None:
    """Check every reference and report all mismatches in one JourneyError."""
    (out / "visual").mkdir(parents=True, exist_ok=True)
    errors = []
    for name, geometry in REGIONS.items():
        try:
            region(out, name, geometry)
        except (JourneyError, subprocess.SubprocessError) as error:
            errors.append(str(error))
    if errors:
        raise JourneyError("\n".join(errors))
    echo(f"Passed {len(REGIONS)} visual comparisons in {out}")
