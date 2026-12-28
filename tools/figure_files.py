#!/usr/bin/env python3
"""Read figure files with their parts, and split whole ones into parts.

A page loads the figure file of a body, and a part only when somebody wears what is in it.
docs/FIGURES.md explains the files and the rule for what goes where.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile
from typing import Any, Iterator, Mapping, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.content_contracts.contracts import ContractError, load_json


PART_FORMAT = "tilewright.figure-part/1"
# What a part repeats of its figure file.
SAME = ("pixels", "frame", "feet")
PART_FIELDS = {"format", *SAME, "sheets", "shapes"}

# Plain clothes and plain hair, which most people have on, stay in the figure file.
PLAIN = frozenset(
    {"forearms", "hands", "sleeves", "shirt", "trousers", "boots", "hair", "hair_low"}
)
CHOICES = "choices.json"  # Beside the folders of the bodies.
CREATURES = "creatures.json"  # There too.
# Sets of actions that may lack pieces: somebody on a seat, and with a bow ready.
SEAT, BOW = SMALLER_SETS = (".seat", ".shoot")
# `hair_braid_tips` belongs to `hair_braid`. All other names are pieces of their own.
STYLES = ("hair_",)

Json = dict[str, Any]


def _fail(message: str) -> None:
    raise ContractError(message)


def _rows(art: Mapping[str, Any]) -> Iterator[list[int]]:
    """Yield every frame of an art that shows something."""

    for facings in art.get("frames", {}).values():
        for frames in facings:
            yield from (frame for frame in frames or () if frame)


def _moved(art: Mapping[str, Any], sheets: Mapping[int, int]) -> Json:
    """Return an art with other numbers for its sheets, and -1 for one that is not there."""

    return {
        **art,
        "frames": {
            action: [
                frames and [frame and [sheets.get(frame[0], -1), *frame[1:]] for frame in frames]
                for frames in facings
            ]
            for action, facings in art.get("frames", {}).items()
        },
    }


# Reading


def _own_arts(shapes: Mapping[str, Any], sheets: list[Json]) -> Json:
    """Return the shapes of one file with the frames and points that `like` leaves out."""

    whole = {}
    for name, shape in shapes.items():
        arts = {}
        for build, art in shape.get("art", {}).items():
            if "like" not in art:
                arts[build] = art
                continue
            other = shapes.get(art["like"], {}).get("art", {}).get(build)
            if set(art) != {"like", "sheets"} or other is None or "like" in other:
                _fail(f"{name}: like {art['like']}, which has no art of its own in this file")
            numbers = {int(key): value for key, value in art["sheets"].items()}
            if {str(number) for number in numbers} != set(art["sheets"]) or set(numbers) != {frame[0] for frame in _rows(other)}:
                _fail(f"{name}: other sheets than those of {art['like']}")
            for old, new in numbers.items():
                if not (type(new) is int and 0 <= new < len(sheets)):
                    _fail(f"{name}: no sheet {new}")
                if sheets[old]["size"] != sheets[new]["size"]:
                    _fail(f"{name}: sheet {new} has another size than sheet {old}")
            arts[build] = _moved(other, numbers)
        whole[name] = {**shape, "art": arts} if arts else shape
    return whole


def _pairs(sheets: list[Json]) -> set[tuple[str, str]]:
    """Two sheets may share one of their pictures, as hair of the same form does."""

    return {(sheet["color"], sheet["guide"]) for sheet in sheets}


def _read_part(path: Path, figure: Json, listed: Mapping[str, str]) -> Json:
    part = load_json(path)
    if part.get("format") != PART_FORMAT or set(part) - PART_FIELDS:
        _fail(f"{path.name}: not a part of a figure file")
    if any(part.get(key) != figure.get(key) for key in SAME):
        _fail(f"{path.name}: other pixels, frame or feet than its figure file")
    if {name: shape["place"] for name, shape in part["shapes"].items()} != dict(listed):
        _fail(f"{path.name}: other shapes or places than its figure file lists")
    for name, shape in part["shapes"].items():
        if not {shape.get("instead", name)} <= {*part["shapes"], *figure["shapes"]}:
            _fail(f"{path.name}: the instead of {name} is in another part")
    return part


def read_figure(path: Path) -> tuple[Json, list[str]]:
    """Return a figure file as if it had never been split, and the names of its parts.

    It raises a ContractError if the parts do not fit. What is wrong with the pieces themselves
    is for tools/validate_figures.py to find.
    """

    try:
        return _read(path)
    except ContractError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as error:
        raise ContractError(f"{path.name}: {type(error).__name__}: {error}") from error


def _read(path: Path) -> tuple[Json, list[str]]:
    figure = load_json(path)
    parts = figure.pop("parts", {})
    if not parts:
        if "shapes" in figure:
            figure["shapes"] = _own_arts(figure["shapes"], figure.get("sheets", []))
        return figure, []
    if any(set(part) != {"file", "shapes"} for part in parts.values()):
        _fail("a part is listed with other fields than file and shapes")
    files = [part["file"] for part in parts.values()]
    if len(set(files)) != len(files) or any(Path(file).name != file for file in files):
        _fail("each part needs a file of its own beside the figure file")
    own = figure["shapes"]
    names = [*own, *(name for part in parts.values() for name in part["shapes"])]
    if len(set(names)) != len(names):
        _fail("a shape is in two files")
    worn = [name for body in figure["bodies"].values() for name in body.get("wears", ())]
    if not {*worn, *(shape["instead"] for shape in own.values() if "instead" in shape)} <= set(own):
        _fail("a body wears a shape of a part, or it is the instead of one in the figure file")

    sheets, shapes = list(figure["sheets"]), _own_arts(own, figure["sheets"])
    # A sheet that is not in the file itself must not turn into one of a part.
    here = {number: number for number in range(len(sheets))}
    figure["bodies"] = {
        name: {**body, "art": _moved(body["art"], here)} for name, body in figure["bodies"].items()
    }
    shapes = _with_sheets(shapes, here)
    for part in parts.values():
        loaded = _read_part(path.with_name(part["file"]), figure, part["shapes"])
        if _pairs(loaded["sheets"]) & _pairs(sheets):
            _fail(f"{part['file']}: a sheet of another file, which would be loaded twice")
        there = {number: number + len(sheets) for number in range(len(loaded["sheets"]))}
        shapes |= _with_sheets(_own_arts(loaded["shapes"], loaded["sheets"]), there)
        sheets += loaded["sheets"]
    return {**figure, "sheets": sheets, "shapes": shapes}, files


def _with_sheets(shapes: Mapping[str, Any], sheets: Mapping[int, int]) -> Json:
    return {
        name: {**shape, "art": {build: _moved(art, sheets) for build, art in shape["art"].items()}}
        for name, shape in shapes.items()
    }


# Splitting


def _likeness(art: Json, other: Json, sheets: list[Json]) -> Optional[dict[int, int]]:
    """Return the sheets for `like`, if an art lies on the same places as another one.

    Where the other one shows something and this one nothing, `like` gives it a place. That
    changes nothing if its sheet is clear there, which `added_places` lists to be checked. But
    both have to show from the same sides, or `like` would hide that a side was never drawn.
    """

    if art.get("points", {}) != other.get("points", {}) or set(art["frames"]) - set(other["frames"]):
        return None
    found: dict[int, int] = {}
    for action, facings in other["frames"].items():
        ours = art["frames"].get(action) or [None] * len(facings)
        for mine, theirs in zip(ours, facings, strict=True):
            if any(mine or ()) != any(theirs or ()):
                return None
            for frame, model in zip(mine or (), theirs or (), strict=bool(mine and theirs)):
                if frame is None:
                    continue
                if model is None or frame[1:] != model[1:]:
                    return None
                if found.setdefault(model[0], frame[0]) != frame[0]:
                    return None
    if not found or {frame[0] for frame in _rows(other)} != set(found):
        return None
    if any(sheets[old]["size"] != sheets[new]["size"] for old, new in found.items()):
        return None
    return found


def is_playable(figure: Mapping[str, Any]) -> bool:
    """Whether somebody who plays can have the bodies of a figure file. Those of the young say no."""

    return all(body.get("playable", True) for body in figure.get("bodies", {}).values())


def folders_of_people(figures: Path) -> list[Path]:
    """Return the folders of adults, children and teens. Creatures follow other rules.

    tools/validate_creatures.py says what is wrong with a list that cannot be read.
    """

    try:
        creatures = set(load_json(figures / CREATURES)["figures"])
    except (ContractError, OSError, KeyError, TypeError):
        creatures = set()
    return sorted(path for path in figures.glob("*") if path.is_dir() and path.name not in creatures)


def is_smaller_set(path: Path) -> bool:
    """Whether a figure file may lack pieces that the other ones of its body have."""

    actions = path.name.removeprefix(path.parent.name).removesuffix(".figure.json").removesuffix(".half")
    return actions in SMALLER_SETS


def own_shapes(figures: Path, body: str) -> frozenset[str]:
    """Return what a body has where nothing was chosen, in any people that has it."""

    path = figures / CHOICES
    peoples = load_json(path)["peoples"] if path.exists() else []
    return frozenset(
        own["shape"]
        for people in peoples
        for row in people["bodies"]
        if row["figure"] == body
        for own in row["own"]
    )


def _places(figure: Json, own: frozenset[str]) -> dict[str, str]:
    """Return the part that each shape belongs to, or "" for the figure file."""

    shapes = figure["shapes"]
    worn = {name for body in figure["bodies"].values() for name in body.get("wears", ())}
    part = {}
    for name in shapes:
        style = next((start for start in STYLES if name.startswith(start)), None)
        kind = name if style is None else style + name[len(style):].split("_")[0]
        part[name] = "" if name in PLAIN | own or name in worn else kind

    used = {
        name: {frame[0] for art in shape["art"].values() for frame in _rows(art)}
        for name, shape in shapes.items()
    }
    of_bodies = {frame[0] for body in figure["bodies"].values() for frame in _rows(body["art"])}

    def join(one: str, other: str) -> bool:
        """Put two shapes into one file. Only the shape itself goes into the figure file."""

        if part[one] == part[other]:
            return False
        if "" in (part[one], part[other]):
            part[one] = part[other] = ""
            return True
        old, new = part[other], part[one]
        part.update({name: new for name, label in part.items() if label == old})
        return True

    changed = True
    while changed:
        changed = False
        first: dict[int, str] = {}
        for name, shape in shapes.items():
            # The instead of a shape is in the same file, or in the figure file.
            if "instead" in shape and part[shape["instead"]]:
                changed |= join(name, shape["instead"])
            if part[name] and used[name] & of_bodies:
                part[name], changed = "", True
            # Shapes on one sheet are in one file, or it would be loaded twice.
            for sheet in used[name]:
                changed |= join(first.setdefault(sheet, name), name)
    return part


def split(figure: Json, name: str, own: frozenset[str] = frozenset()) -> tuple[Json, dict[str, Json]]:
    """Return the figure file and its parts by the name of their file.

    `name` begins the names of the parts, such as `man.sit.half`. What is in `own` stays in the
    figure file.
    """

    part_of = _places(figure, own)

    def write(owner: str) -> Json:
        used: dict[int, int] = {}

        def moved(art: Json) -> Json:
            for sheet in (frame[0] for frame in _rows(art)):
                used.setdefault(sheet, len(used))
            return _moved(art, used)

        out: Json = {}
        if owner == "":
            out["bodies"] = {
                body: {**about, "art": moved(about["art"])} for body, about in figure["bodies"].items()
            }
        originals: list[tuple[str, str, Json]] = []
        shapes = {}
        for shape, about in figure["shapes"].items():
            if part_of[shape] != owner:
                continue
            arts = {}
            for build, art in about["art"].items():
                for other, of, theirs in originals:
                    found = _likeness(art, theirs, figure["sheets"]) if of == build else None
                    if found:
                        for sheet in found.values():
                            used.setdefault(sheet, len(used))
                        numbers = {str(used[old]): used[new] for old, new in found.items()}
                        arts[build] = {"like": other, "sheets": numbers}
                        break
                else:
                    originals.append((shape, build, art))
                    arts[build] = moved(art)
            shapes[shape] = {**about, "art": arts}
        return {"sheets": [figure["sheets"][sheet] for sheet in used], **out, "shapes": shapes}

    parts = {
        label: {"format": PART_FORMAT, **{key: figure[key] for key in SAME}, **write(label)}
        for label in sorted({label for label in part_of.values() if label})
    }
    listed = {
        label: {
            "file": f"{name}.{label}.json",
            "shapes": {shape: about["place"] for shape, about in part["shapes"].items()},
        }
        for label, part in parts.items()
    }
    small = {**figure, **write("")}
    if listed:
        small["parts"] = listed
    return small, {listed[label]["file"]: part for label, part in parts.items()}


def added_places(figure: Json, whole: Json) -> list[tuple[str, list[int]]]:
    """Return the picture and frame of all that `like` shows where nothing was before.

    It raises an error if anything else differs between a figure file and the same one that was
    split and read again.
    """

    def named(one: Json, art: Json) -> Json:
        sheets = {number: json.dumps(sheet) for number, sheet in enumerate(one["sheets"])}
        return {**art, "frames": _moved(art, sheets)["frames"]}

    if {k: v for k, v in figure.items() if k not in ("sheets", "bodies", "shapes")} != {
        k: v for k, v in whole.items() if k not in ("sheets", "bodies", "shapes")
    }:
        _fail("something besides the pieces differs")
    added = []
    for kind in ("bodies", "shapes"):
        if set(figure[kind]) != set(whole[kind]):
            _fail(f"other {kind}")
        for name, about in figure[kind].items():
            other = whole[kind][name]
            if {**about, "art": 0} != {**other, "art": 0}:
                _fail(f"{name}: something besides its art differs")
            arts = [("", about["art"], other["art"])] if kind == "bodies" else [
                (build, art, other["art"].get(build, {})) for build, art in about["art"].items()
            ]
            if kind == "shapes" and set(about["art"]) != set(other["art"]):
                _fail(f"{name}: other builds")
            for _, before, after in arts:
                before, after = named(figure, before), named(whole, after)
                if before.get("points", {}) != after.get("points", {}):
                    _fail(f"{name}: other points")
                if set(before["frames"]) - set(after["frames"]):
                    _fail(f"{name}: an action is gone")
                for action, facings in after["frames"].items():
                    old = before["frames"].get(action) or [None] * len(facings)
                    for mine, theirs in zip(old, facings, strict=True):
                        theirs = theirs or [None] * len(mine or ())
                        for frame, now in zip(mine or [None] * len(theirs), theirs, strict=True):
                            if frame is None and now is not None:
                                added.append((json.loads(now[0])["color"], now[1:]))
                            elif frame != now:
                                _fail(f"{name}: another frame in {action}")
    return added


def _hidden(path: Path, places: list[list[int]]) -> bool:
    """Tell whether a picture shows nothing at all in these places."""

    from PIL import Image  # Only splitting needs it, which nothing in CI does.

    with Image.open(path) as picture:
        alpha = picture.convert("RGBA").getchannel("A")
    return all(
        alpha.crop((x, y, x + width, y + height)).getbbox() is None
        for x, y, width, height, *_ in places
    )


def split_file(path: Path) -> tuple[int, int]:
    """Split a figure file where it lies. Return the number of parts and of checked places.

    It writes nothing unless the split file reads just like the whole one.
    """

    figure, old = read_figure(path)
    own = own_shapes(path.parent.parent, path.parent.name)
    small, parts = split(figure, path.name.removesuffix(".figure.json"), own)
    texts = {
        file: json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        for file, value in {path.name: small, **parts}.items()
    }
    with tempfile.TemporaryDirectory() as folder:
        for file, text in texts.items():
            (Path(folder) / file).write_text(text, encoding="utf-8")
        added = added_places(figure, read_figure(Path(folder) / path.name)[0])
    places: dict[str, list[list[int]]] = {}
    for picture, place in added:
        places.setdefault(picture, []).append(place)
    for picture, these in places.items():
        if not _hidden(path.with_name(picture), these):
            _fail(f"{picture} is not clear where `like` would show it")
    # All are on the disk before the first one is replaced, so that a full disk loses nothing.
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        for file, text in texts.items():
            (Path(folder) / file).write_text(text, encoding="utf-8")
        for file in (*parts, path.name):
            (Path(folder) / file).replace(path.with_name(file))
    for file in set(old) - set(parts):
        path.with_name(file).unlink()
    return len(parts), len(added)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Split figure files into parts, where they lie.")
    parser.add_argument("files", nargs="+", type=Path, help="figures/<body>/<body>*.figure.json")
    for path in parser.parse_args(argv).files:
        parts, places = split_file(path)
        print(f"{path.name}: {parts} parts, the same as before, {places} added places are clear")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
