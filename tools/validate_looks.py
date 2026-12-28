"""Check what people look like: the gear for each item and the clothes for each name.

docs/FIGURES.md explains figures/looks.json and figures/outfits.json. The figure files
themselves are the work of tools/validate_figures.py.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from typing import Any, Iterable, Iterator, Mapping, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.content_contracts.contracts import ContractError, load_json
from tools.figure_files import is_playable, read_figure
from tools.validate_wall_kinds import load_animations
from tools.world_conversion.source import Thing, Values, load_maps, load_prototypes


FOLDER = Path("figures")
LOOKS = "looks.json"
OUTFITS = "outfits.json"
VERSION = 1
COLOUR = re.compile(r"#[0-9a-f]{6}")
# The types of what somebody wears or holds, as in the server. Arrows and things to
# throw (13), rods and horns (3), wands (109) and quivers (122) are left out on purpose.
WORN = {
    14: "bow", 15: "weapon", 16: "armour", 33: "shield", 34: "helmet", 35: "legs",
    39: "amulet", 45: "talisman", 52: "tool", 70: "ring", 74: "light", 87: "cloak",
    99: "boots", 100: "gloves", 104: "bracers", 113: "belt",
}
# Monsters throw stones and the like with a bow that has this picture. Nobody can wear it.
FORCE = "force"
SHOWN = ("face", "animation", "inv_face", "inv_animation")

Finding = dict[str, Any]


def without_number(picture: str) -> str:
    return re.sub(r"\.\d+$", "", picture)


def _with_children(things: tuple[Thing, ...]) -> Iterator[Thing]:
    for thing in things:
        yield thing
        yield from _with_children(thing.children)


def wearable(root: Path) -> dict[str, str]:
    """Return the pictures of all items that can be worn, without number, and who has them."""

    prototypes = load_prototypes(root)
    values = Values(prototypes)
    animations = load_animations(root)
    found: dict[str, str] = {}

    def add(fields: Mapping[str, str], where: str) -> None:
        if (
            int(fields.get("type", 0)) not in WORN
            or fields.get("no_pick") == "1"
            or without_number(fields.get("face", "")) == FORCE
        ):
            return
        pictures = [fields[key] for key in ("face", "inv_face") if key in fields]
        for key in ("animation", "inv_animation"):
            pictures += animations.get(fields.get(key, ""), (1, []))[1]
        for picture in pictures:
            found.setdefault(without_number(picture), where)

    for name in sorted(prototypes):
        add(values.fields(Thing(name, (), None, ())), name)
    for path, authored in sorted(load_maps(root).items()):
        for thing in _with_children(authored.things):
            own = dict(thing.fields)
            if own.keys() & {"type", *SHOWN}:
                fields = values.fields(thing)
                if "face" in own and "animation" not in own:
                    fields.pop("animation", None)
                add(fields, path)
    return found


class Body:
    """The pieces of one body that a list may name."""

    def __init__(self, figure: Mapping[str, Any]):
        shapes = figure["shapes"]
        self.stand_ins = {shape["instead"] for shape in shapes.values() if "instead" in shape}
        self.pieces = {
            name: (
                shape["place"],
                [area if isinstance(area, str) else area["material"] for area in shape["areas"]],
            )
            for name, shape in shapes.items()
        }

    def places(self, pieces: Iterable[str]) -> list[str]:
        return [self.pieces[piece][0] for piece in pieces if piece in self.pieces]

    def check(self, piece: str, colours: int) -> Iterator[Finding]:
        """Check that a piece can be named and has as many areas as colours."""

        if piece not in self.pieces:
            yield {"code": "unknown-piece", "piece": piece}
        elif piece in self.stand_ins:
            yield {"code": "stand-in", "piece": piece}
        elif len(self.pieces[piece][1]) != colours:
            areas = len(self.pieces[piece][1])
            yield {"code": "number-of-colours", "piece": piece, "colours": colours, "areas": areas}


def _check_colours(groups: Mapping[str, Mapping[str, str]]) -> Iterator[Finding]:
    names = Counter(name for colours in groups.values() for name in colours)
    for name, times in names.items():
        if times > 1:
            yield {"code": "colour-twice", "colour": name}
    for colours in groups.values():
        for name, value in colours.items():
            if not COLOUR.fullmatch(value):
                yield {"code": "bad-colour", "colour": name, "value": value}


def _check_looks(
    looks: Mapping[str, Any], bodies: Mapping[str, Body], items: Mapping[str, str]
) -> Iterator[Finding]:
    """Check which pieces and colours each item gets."""

    if looks.keys() != {"version", "colours", "bodies", "items"} or looks["version"] != VERSION:
        yield {"code": "unknown-form"}
        return
    yield from _check_colours(looks["colours"])
    known = {name for colours in looks["colours"].values() for name in colours}
    tables = looks["bodies"]
    if tables.keys() != bodies.keys():
        yield {"code": "other-bodies", "bodies": sorted(tables)}
        return

    # How many colours a role takes. Each body turns them into its own pieces.
    takes: dict[str, int] = {}
    for role in sorted(set().union(*tables.values())):
        counts = set()
        for body, table in tables.items():
            used: set[int] = set()
            for piece, *order in table.get(role, []):
                used.update(order)
                for finding in bodies[body].check(piece, len(order)):
                    yield {**finding, "body": body, "role": role}
            counts.add(len(used) if used and used == set(range(len(used))) else None)
        if len(counts) != 1 or None in counts:
            yield {"code": "roles-differ", "role": role}
        else:
            takes[role] = counts.pop()

    for item, parts in looks["items"].items():
        for body, table in tables.items():
            places: list[str] = []
            for name, *colours in parts:
                if name in table:
                    places += bodies[body].places(piece for piece, *_ in table[name])
                    if takes.get(name, len(colours)) != len(colours):
                        yield {"code": "number-of-colours", "item": item, "role": name, "body": body}
                    continue
                findings = list(bodies[body].check(name, len(colours)))
                yield from ({**finding, "item": item, "body": body} for finding in findings)
                if not findings:
                    places.append(bodies[body].pieces[name][0])
                    piece = bodies[body].pieces[name]
                    if any(other.pieces.get(name, piece) != piece for other in bodies.values()):
                        yield {"code": "pieces-differ", "item": item, "piece": name, "body": body}
            if len(set(places)) != len(places):
                yield {"code": "place-twice", "item": item, "body": body}
        for colour in {colour for _, *colours in parts for colour in colours} - known:
            yield {"code": "unknown-colour", "item": item, "colour": colour}
    for item in sorted(items.keys() - looks["items"].keys()):
        yield {"code": "item-without-look", "item": item, "of": items[item]}
    for item in sorted(looks["items"].keys() - items.keys()):
        yield {"code": "look-of-no-item", "item": item}


def _check_outfits(
    outfits: Mapping[str, Any], bodies: Mapping[str, Body], dyes: Mapping[str, str]
) -> Iterator[Finding]:
    """Check the skins, hair and plain clothes that a name can get."""

    needed = {"version", "dyes", "hair", "skins", "areas", "outfits"}
    if outfits.keys() - {"bodies"} != needed or outfits["version"] != VERSION:
        yield {"code": "unknown-form"}
        return
    for colours in (outfits["dyes"], outfits["hair"], {skin["name"]: skin["colour"] for skin in outfits["skins"]}):
        yield from _check_colours({"": colours})
    # Dyes that only players use are not in the outfits.
    if not outfits["dyes"].items() <= dyes.items():
        yield {"code": "dyes-differ"}
    for skin in outfits["skins"]:
        if not skin["hair"] or set(skin["hair"]) - outfits["hair"].keys():
            yield {"code": "unknown-hair", "skin": skin["name"]}
    later = outfits.get("bodies", {})
    # A body that shares the list of another one says so with its name, and that one has a list itself.
    lists = {
        **outfits["outfits"], **{body: row["outfits"] for body, row in later.items() if "areas" in row}
    }
    listed = {**outfits["areas"], **{body: row["areas"] for body, row in later.items() if "areas" in row}}
    for body, row in later.items():
        if not {"outfits"} <= row.keys() <= {"outfits", "areas"}:
            yield {"code": "unknown-form", "body": body}
            return
        if "areas" not in row:
            if not isinstance(row["outfits"], str) or row["outfits"] not in lists:
                yield {"code": "no-list-to-share", "body": body}
                return
            listed[body] = listed[row["outfits"]]
    if (
        not outfits["skins"]
        or outfits["areas"].keys() != outfits["outfits"].keys()
        or outfits["areas"].keys() & later.keys()
        or bodies.keys() != listed.keys()
    ):
        yield {"code": "other-bodies"}
        return
    for body, areas in listed.items():
        for piece, names in areas.items():
            for finding in bodies[body].check(piece, len(names)):
                yield {**finding, "body": body}
        places = bodies[body].places(areas)
        if len(set(places)) != len(places):
            yield {"code": "place-twice", "body": body}
        if body not in lists:
            continue  # The list itself was checked with the body that has it.
        wanted = {piece: len(names) for piece, names in areas.items()}
        if not lists[body]:
            yield {"code": "no-outfits", "body": body}
        for number, outfit in enumerate(lists[body]):
            where = {"body": body, "outfit": number}
            if {piece: len(colours) for piece, colours in outfit.items()} != wanted:
                yield {"code": "bad-outfit", **where}
            for colour in {colour for colours in outfit.values() for colour in colours} - outfits["dyes"].keys():
                yield {"code": "unknown-colour", "colour": colour, **where}


def validate(root: Path) -> dict[str, Any]:
    diagnostics: list[Finding] = []
    folder = root / FOLDER
    items = wearable(root)
    scan = {"items": len(items), "outfits": 0}
    file = "the figure files"
    try:
        # The half size has the same pieces; tools/validate_figures.py checks that.
        figures = {
            path.name: read_figure(path / f"{path.name}.figure.json")[0]
            for path in sorted(folder.glob("*"))
            if path.is_dir()
        }
        # Children and teens wear no items; tools/validate_people.py checks their clothes.
        bodies = {name: Body(figure) for name, figure in figures.items() if is_playable(figure)}
        file = LOOKS
        looks = load_json(folder / LOOKS)
        diagnostics += [{"file": file, **found} for found in _check_looks(looks, bodies, items)]
        dyes = looks["colours"]["dyes"]
        file = OUTFITS
        outfits = load_json(folder / OUTFITS)
        diagnostics += [{"file": file, **found} for found in _check_outfits(outfits, bodies, dyes)]
        scan["outfits"] = sum(map(len, outfits["outfits"].values()))
    except (ContractError, KeyError, TypeError, ValueError, AttributeError) as error:
        diagnostics.append({"code": "bad-file", "file": file, "message": f"{type(error).__name__}: {error}"})
    return {"ok": not diagnostics, "diagnostics": diagnostics, "scan": scan}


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
