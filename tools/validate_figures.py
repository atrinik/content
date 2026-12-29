"""Check the pictures of people and creatures, and the figure files that put them together.

A client finds each frame by its place in a sheet, so a slip would show only in
the game. docs/FIGURES.md explains the files.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Callable, Collection, Iterator, Mapping, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.content_contracts.contracts import ContractError, load_json
from tools.figure_files import BOW, SMALLER_SETS, folders_of_people, is_playable, read_figure


FOLDER = Path("figures")
FORMAT = "tilewright.figure/1"
FACINGS = 8
SHARED_FILES = (
    "COPYING", "bodies.json", "choices.json", "choices_kept.json", "creatures.json", "credits.md", "dyes_kept.json",
    "looks.json", "outfits.json", "people.json",
)
# The figure files of each set of actions: the end of their name and their `pixels`.
SIZES = ((".figure.json", 2), (".half.figure.json", 1))
BOW_ACTIONS = {"idle", "walk", "draw", "shoot", "lower"}
# Besides the pieces, these have to be the same in both.
SAME = ("actions", "rest", "places")


def _png_size(path: Path) -> Optional[list[int]]:
    """Return the width and height of a PNG file, or nothing for anything else."""

    if path.is_symlink() or not path.is_file():
        return None
    data = path.read_bytes()[:24]
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return [int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")]


def _soft_endings(folder: Path) -> tuple[str, ...]:
    """Return how the names of soft layers end, such as `_streaks` for those over some hair."""

    try:
        options = load_json(folder / "choices.json")["options"]
        endings = [layer["ending"] for option in options for layer in option.get("layers", ())]
        return tuple(end + low for end in endings for low in ("", "_low"))
    except (ContractError, KeyError, TypeError, AttributeError):
        return ()  # validate_choices.py says what is wrong with the list.


def _arts(figure: Mapping[str, Any]) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """Yield the art of every body, and of every shape for each build."""

    for name, body in figure["bodies"].items():
        yield name, body["art"]
    for name, shape in figure["shapes"].items():
        for build, art in shape["art"].items():
            yield f"{name} of {build}", art


def _check_frames(figure: Mapping[str, Any]) -> Iterator[dict[str, Any]]:
    """Check that every frame lies in its sheet and in the box of the figure."""

    sheets = [sheet["size"] for sheet in figure["sheets"]]
    counts = {name: len(action["millis"]) for name, action in figure["actions"].items()}
    for art, parts in _arts(figure):
        for action, facings in parts["frames"].items():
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


def _soft_arts(figure: Mapping[str, Any], endings: tuple[str, ...]) -> set[str]:
    """Return which art is only colour on something else. Where it is missing, there is no hole."""

    return {
        f"{name} of {build}"
        for name, shape in figure["shapes"].items()
        if name.endswith(endings)
        for build in shape["art"]
    }


def _check_shown(figure: Mapping[str, Any], soft: Collection[str]) -> Iterator[dict[str, Any]]:
    """Check that every piece can be seen from every side in every action, or it would vanish there.

    A soft layer has to show from one side at least: nobody sees the tips of a fringe from behind.
    """

    for art, parts in _arts(figure):
        for action in figure["actions"]:
            facings = parts["frames"].get(action, [None])
            if art in soft:
                if not any(any(frames or ()) for frames in facings):
                    yield {"code": "nothing-to-see", "art": art, "action": action}
                continue
            for facing, frames in enumerate(facings):
                if not any(frames or ()):
                    yield {"code": "nothing-to-see", "art": art, "action": action, "facing": facing}


def _check_points(figure: Mapping[str, Any]) -> Iterator[dict[str, Any]]:
    """Check that every point has a place for each frame. It may lie outside the box."""

    counts = {name: len(action["millis"]) for name, action in figure["actions"].items()}
    for art, parts in _arts(figure):
        for point, actions in parts.get("points", {}).items():
            for action, facings in actions.items():
                where = {"art": art, "point": point, "action": action}
                if action not in counts or len(facings) != FACINGS:
                    yield {"code": "unknown-action-or-facings", **where}
                    continue
                for facing, frames in enumerate(facings):
                    if frames is None:
                        continue
                    if len(frames) != counts[action]:
                        yield {"code": "number-of-frames", "facing": facing, **where}
                    for entry in frames:
                        if entry is None:
                            continue
                        x, y, front = entry
                        if not all(type(value) in (int, float) for value in (x, y)) or (
                            type(front) is not int or front not in (0, 1)
                        ):
                            yield {"code": "bad-point", "facing": facing, "entry": entry, **where}


def _check_bow(figure: Mapping[str, Any]) -> Iterator[dict[str, Any]]:
    """Check a set with a bow. Its arrow flies off in the first picture of `shoot`, and in no other."""

    if not is_playable(figure):
        yield {"code": "bow-of-the-young"}
    if figure["actions"].keys() != BOW_ACTIONS:
        yield {"code": "other-actions-than-with-a-bow", "actions": sorted(figure["actions"])}
        return
    builds = {body["build"] for body in figure["bodies"].values()}
    if not builds <= figure["shapes"].get("bow", {"art": {}})["art"].keys():
        yield {"code": "no-bow"}
    away = [[True, *[False] * (len(figure["actions"]["shoot"]["millis"]) - 1)]] * FACINGS
    for art, parts in _arts(figure):
        arrow = parts.get("points", {}).get("arrow")
        if arrow is None:
            if art.startswith("bow of "):
                yield {"code": "arrow-at-another-time", "art": art}
            continue
        shown = {
            action: [[entry is not None for entry in frames or ()] for frames in facings]
            for action, facings in arrow.items()
        }
        if shown != {"shoot": away}:
            yield {"code": "arrow-at-another-time", "art": art}


def _check_names(figure: Mapping[str, Any]) -> Iterator[dict[str, Any]]:
    """Check that the pieces of a smaller set name no piece that it lacks."""

    named = {(name, piece) for name, body in figure["bodies"].items() for piece in body.get("wears", ())}
    named |= {(name, shape["instead"]) for name, shape in figure["shapes"].items() if "instead" in shape}
    for name, piece in sorted(named):
        if piece not in figure["shapes"]:
            yield {"code": "names-a-missing-piece", "of": name, "piece": piece}


def _shared(figure: Mapping[str, Any], soft: Collection[str]) -> dict[str, Any]:
    """Return what a whole and a half figure file have to share. Of `art`, that is who has some."""

    pieces = {
        kind: {
            name: {key: sorted(value) if key == "art" else value for key, value in item.items()}
            for name, item in figure[kind].items()
        }
        for kind in ("bodies", "shapes")
    }

    def entries(actions: Mapping[str, Any], read: Callable[[Any], Any]) -> dict[str, Any]:
        return {
            action: [frames and [None if entry is None else read(entry) for entry in frames] for frames in facings]
            for action, facings in actions.items()
        }

    frames = {art: entries(parts["frames"], lambda frame: True) for art, parts in _arts(figure) if art not in soft}
    points = {
        art: {point: entries(actions, lambda entry: True) for point, actions in parts.get("points", {}).items()}
        for art, parts in _arts(figure)
    }
    return {**{key: figure[key] for key in SAME}, **pieces, "shown": frames, "points": points}


def _hold_still(whole: dict[str, Any], half: Mapping[str, Any]) -> None:
    """Where the half size shows only the first frame of a loop, for as long, do so in the whole one."""

    for name, action in whole["actions"].items():
        millis = action["millis"]
        still = {**action, "millis": [sum(millis)]}
        if len(millis) == 1 or action.get("mode", "loop") != "loop" or half["actions"].get(name) != still:
            continue
        whole["actions"] = {**whole["actions"], name: still}
        for frames in (*whole["shown"].values(), *(point for art in whole["points"].values() for point in art.values())):
            if name in frames:
                frames[name] = [facing and facing[:1] for facing in frames[name]]


def _some_of(first: Mapping[str, Any], pieces: Mapping[str, Any]) -> dict[str, Any]:
    """Return how the pieces of a smaller set have to be: as in the first set of the body.

    Whoever wears something that a smaller set lacks is not drawn from it at all. But all places are
    there, since `takes` and `hides` name them, and only the `plain` of one can be missing. A body
    `wears` what the set has of the things that it wears in the first set, such as layers of skin.
    """

    shapes = {name: first["shapes"].get(name) for name in pieces["shapes"]}
    places = [
        {key: value for key, value in place.items() if key != "plain" or value in shapes}
        for place in first["places"]
    ]
    bodies = {
        name: {
            key: [piece for piece in value if piece in shapes] if key == "wears" else value
            for key, value in body.items()
        }
        for name, body in first["bodies"].items()
    }
    return {"places": places, "bodies": bodies, "shapes": shapes}


def _sets(folder: Path) -> list[str]:
    """Return the sets of actions that a body has: "" is the first one, ".sit" that for sitting."""

    names = (
        path.name[len(folder.name):].removesuffix(".figure.json")
        for path in folder.glob("*.figure.json")
        if path.name.startswith(folder.name + ".")
    )
    return sorted({"", *(name.removesuffix(".half") for name in names)})


def _one_size(folder: Path, name: str) -> bool:
    """Return whether a creature has the pictures of the half size for both, since it is so large."""

    whole, half = (folder / f"{name}{end}" for end, _ in SIZES)
    return whole.is_file() and half.is_file() and whole.read_bytes() == half.read_bytes()


def _check_figure(
    folder: Path, path: Path, pixels: int, endings: tuple[str, ...], actions: str = ""
) -> tuple[list[dict[str, Any]], set[str], Any]:
    """Check one figure file with its parts, as if it was whole.

    Return the findings, the files it names and what the other figure files share.
    """

    found: list[dict[str, Any]] = []
    files: set[str] = set()
    try:
        figure, parts = read_figure(path)
        if figure["format"] != FORMAT:
            return [{"code": "unknown-format"}], files, None
        files.update(parts)
        if figure["pixels"] != pixels:
            found.append({"code": "wrong-pixels", "pixels": figure["pixels"], "expected": pixels})
        for name, action in figure["actions"].items():
            if not all(type(millis) is int for millis in action["millis"]):
                raise ValueError(f"millis of {name}")
        for sheet in figure["sheets"]:
            for use in ("color", "guide"):
                name = sheet[use]
                files.add(name)
                if Path(name).name != name or _png_size(folder / name) != sheet["size"]:
                    found.append({"code": "sheet-missing-or-of-another-size", "picture": name})
        found.extend(_check_frames(figure))
        soft = _soft_arts(figure, endings)
        found.extend(_check_shown(figure, soft))
        found.extend(_check_points(figure))
        if actions in SMALLER_SETS:
            found.extend(_check_names(figure))
        if actions == BOW:
            found.extend(_check_bow(figure))
        return found, files, _shared(figure, soft)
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
    sets = {body: _sets(folder / body) for body in bodies}
    people = {path.name: sets[path.name] for path in folders_of_people(folder)}
    if len({tuple(name for name in names if name not in SMALLER_SETS) for names in people.values()}) > 1:
        diagnostics.append({"code": "bodies-with-other-sets-of-actions", "sets": people})
    endings = _soft_endings(folder)
    unread = set()
    for body in bodies:
        first = None
        for actions in sets[body]:
            both = []
            one_size = body not in people and _one_size(folder / body, f"{body}{actions}")
            for end, pixels in SIZES:
                pixels = 1 if one_size else pixels
                file = f"{body}{actions}{end}"
                expected.add(f"{body}/{file}")
                found, files, shared = _check_figure(
                    folder / body, folder / body / file, pixels, endings, actions
                )
                diagnostics += [{"file": f"{body}/{file}", **finding} for finding in found]
                expected |= {f"{body}/{name}" for name in files}
                both.append(shared)
            if None in both:
                unread.add(body)
                continue
            whole, half = both
            _hold_still(whole, half)
            if whole != half:
                diagnostics.append(
                    {"code": "half-size-differs", "file": f"{body}/{body}{actions}.half.figure.json"}
                )
            pieces = {key: whole[key] for key in ("places", "bodies", "shapes")}
            expected_pieces = _some_of(first, pieces) if first and actions in SMALLER_SETS else first
            if expected_pieces not in (None, pieces):
                diagnostics.append({"code": "other-pieces", "file": f"{body}/{body}{actions}.figure.json"})
            first = first or pieces
    for path in sorted(folder.rglob("*")):
        file = path.relative_to(folder).as_posix()
        # What belongs to a figure file that cannot be read is not known.
        if not path.is_dir() and file not in expected and file.split("/")[0] not in unread:
            diagnostics.append({"code": "file-of-no-figure", "file": file})
    return {
        "ok": not diagnostics,
        "diagnostics": diagnostics,
        "scan": {"bodies": len(bodies), "pictures": sum(name.endswith(".png") for name in expected)},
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
