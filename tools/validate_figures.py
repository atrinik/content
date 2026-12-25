"""Check the pictures of people and the figure files that put them together.

A client finds each frame by its place in a sheet, so a slip would show only in
the game. docs/FIGURES.md explains the files.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Iterator, Mapping, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.content_contracts.contracts import ContractError, load_json


FOLDER = Path("figures")
FORMAT = "tilewright.figure/1"
FACINGS = 8
SHARED_FILES = ("COPYING", "credits.md")
# Of a whole and a half figure file, these have to be the same.
SAME = ("actions", "rest", "places")


def _png_size(path: Path) -> Optional[list[int]]:
    """Return the width and height of a PNG file, or nothing for anything else."""

    if path.is_symlink() or not path.is_file():
        return None
    data = path.read_bytes()[:24]
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return [int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")]


def _arts(figure: Mapping[str, Any]) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """Yield the frames of every body, and of every shape for each build."""

    for name, body in figure["bodies"].items():
        yield name, body["art"]["frames"]
    for name, shape in figure["shapes"].items():
        for build, art in shape["art"].items():
            yield f"{name} of {build}", art["frames"]


def _check_frames(figure: Mapping[str, Any]) -> Iterator[dict[str, Any]]:
    """Check that every frame lies in its sheet and in the box of the figure."""

    sheets = [sheet["size"] for sheet in figure["sheets"]]
    counts = {name: len(action["millis"]) for name, action in figure["actions"].items()}
    for art, actions in _arts(figure):
        for action, facings in actions.items():
            where = {"art": art, "action": action}
            if action not in counts or len(facings) != FACINGS:
                yield {"code": "unknown-action-or-facings", **where}
                continue
            for facing, frames in enumerate(facings):
                if frames is None:
                    continue
                if len(frames) != counts[action]:
                    yield {"code": "number-of-frames", "facing": facing, **where}
                for frame in frames:
                    if frame is None:
                        continue
                    sheet, x, y, width, height, left, top = frame
                    if not (
                        0 <= sheet < len(sheets)
                        and min(x, y, left, top) >= 0
                        and min(width, height) > 0
                        and x + width <= sheets[sheet][0]
                        and y + height <= sheets[sheet][1]
                        and left + width <= figure["frame"][0]
                        and top + height <= figure["frame"][1]
                    ):
                        yield {"code": "frame-outside", "facing": facing, "frame": frame, **where}


def _names(figure: Mapping[str, Any]) -> dict[str, Any]:
    """Return what a whole and a half figure file have to share."""

    areas = {
        kind: {name: len(item.get("areas", ())) for name, item in figure[kind].items()}
        for kind in ("bodies", "shapes")
    }
    return {**{key: figure[key] for key in SAME}, **areas}


def _check_figure(folder: Path, path: Path) -> tuple[list[dict[str, Any]], set[str], Any]:
    """Check one figure file. Return the findings, its pictures and what it names."""

    found: list[dict[str, Any]] = []
    files: set[str] = set()
    try:
        figure = load_json(path)
        if figure["format"] != FORMAT:
            return [{"code": "unknown-format"}], files, None
        for sheet in figure["sheets"]:
            for use in ("color", "guide"):
                name = sheet[use]
                files.add(name)
                if Path(name).name != name or _png_size(folder / name) != sheet["size"]:
                    found.append({"code": "sheet-missing-or-of-another-size", "picture": name})
        found.extend(_check_frames(figure))
        return found, files, _names(figure)
    except (ContractError, KeyError, TypeError, ValueError, AttributeError, IndexError) as error:
        return [*found, {"code": "bad-figure-file", "message": f"{type(error).__name__}: {error}"}], files, None


def validate(root: Path) -> dict[str, Any]:
    diagnostics: list[dict[str, Any]] = []
    folder = root / FOLDER
    expected = set(SHARED_FILES)
    for name in SHARED_FILES:
        if not (folder / name).is_file():
            diagnostics.append({"code": "missing-file", "file": name})
    bodies = sorted(path.name for path in folder.glob("*") if path.is_dir())
    if not bodies:
        diagnostics.append({"code": "no-figures"})
    pictures = 0
    for body in bodies:
        names = []
        for file in (f"{body}.figure.json", f"{body}.half.figure.json"):
            expected.add(f"{body}/{file}")
            found, files, shared = _check_figure(folder / body, folder / body / file)
            diagnostics += [{"file": f"{body}/{file}", **finding} for finding in found]
            expected |= {f"{body}/{name}" for name in files}
            pictures += len(files)
            names.append(shared)
        if None not in names and names[0] != names[1]:
            diagnostics.append({"code": "half-size-differs", "file": f"{body}/{body}.half.figure.json"})
    for path in sorted(folder.rglob("*")):
        file = path.relative_to(folder).as_posix()
        if not path.is_dir() and file not in expected:
            diagnostics.append({"code": "file-of-no-figure", "file": file})
    return {
        "ok": not diagnostics,
        "diagnostics": diagnostics,
        "scan": {"bodies": len(bodies), "pictures": pictures},
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true", help="fail on findings")
    arguments = parser.parse_args(argv)
    report = validate(arguments.root.resolve())
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if arguments.check and not report["ok"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
