"""Check the table that says what old walls, rocks and roofs are made of.

Clients draw `materials/kinds.json` instead of the old pictures and leave a
picture alone that is not in it, so a gap or a slip would show only in the game.
docs/WALL_KINDS.md explains the table. `materials/ground-kinds.json` does the same for
floors, with the pictures in `materials/ground/`; docs/GROUND_MATERIALS.md explains
both, and they are checked here too. So are the plants, leaves and stones on some floors, in
`materials/thing-kinds.json` and `materials/things/`; docs/GROUND_THINGS.md explains these.
The pictures of furniture, plants, rocks, lamps, ships and more in `materials/objects/` and their tables
`materials/object-kinds.json` and `materials/object-mixes.json` are checked as well;
docs/OBJECT_PICTURES.md explains them.
So are those of items, `materials/items/` and `materials/item-kinds.json`; docs/ITEM_PICTURES.md
explains these.
The pictures of water in `materials/water/` have no table; docs/WATER_PICTURES.md explains them.
docs/LAVA_AND_SLABS.md explains `materials/lava/` and `materials/slabs/`.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any, Iterable, Iterator, Mapping, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.content_contracts.contracts import (
    SUPPORTED_SCHEMA_KEYS,
    ContractError,
    load_json,
    validate_instance,
)
from tools.world_conversion.source import Thing, Values, load_maps, load_prototypes


TABLE = Path("materials/kinds.json")
SCHEMA = Path("schemas/wall-kinds-v1/kinds.schema.json")
MATERIAL_SCHEMA = Path("schemas/wall-kinds-v1/material.schema.json")
GROUND_TABLE = Path("materials/ground-kinds.json")
GROUND_SCHEMA = Path("schemas/ground-kinds-v1/ground-kinds.schema.json")
THING_TABLE = Path("materials/thing-kinds.json")
THING_SCHEMA = Path("schemas/thing-kinds-v1/thing-kinds.schema.json")
SHEET_SCHEMA = Path("schemas/thing-kinds-v1/things.schema.json")
OBJECT_TABLE = Path("materials/object-kinds.json")
OBJECT_SCHEMA = Path("schemas/object-kinds-v1/object-kinds.schema.json")
MIX_TABLE = Path("materials/object-mixes.json")
MIX_SCHEMA = Path("schemas/object-mixes-v1/object-mixes.schema.json")
ICON_TABLE = Path("materials/item-kinds.json")
ICON_SCHEMA = Path("schemas/item-kinds-v1/item-kinds.schema.json")
ITEM_SCHEMA = Path("schemas/item-pictures-v1/items.schema.json")
# Folders whose list has the name of the folder and the hashes of the pictures.
WATER, LAVA, SLABS = "water", "lava", "slabs"
LISTED: Mapping[str, Path] = {
    WATER: Path("schemas/water-pictures-v1/water.schema.json"),
    LAVA: Path("schemas/lava-pictures-v1/lava.schema.json"),
    SLABS: Path("schemas/loose-slabs-v1/slabs.schema.json"),
}
# Files beside the table that belong to all materials.
CREDITS = "credits.md"
RECORD = "materials.provenance.json"
SHARED_FILES = ("COPYING", CREDITS, RECORD)
# The folder beside the table with the materials of ground, which share some names.
GROUND = "ground"
# The folder with the pictures of things on the ground, and the file that describes them.
THINGS = "things"
SHEET = "ground-things.json"
# The folder with the pictures of furniture, plants, lamps, ships, stairs and more. Every list in it but the
# record describes a sheet.
OBJECTS = "objects"
# The folder with the new pictures of items, and the file that describes them.
ITEMS = "items"
ITEM_LIST = "items.json"
# Folders below arch/ with walls, rocks and roofs. The table has to name every
# picture in them that a map uses, also those that stay pictures.
FOLDERS = (
    "floors/fmasks/flagwall",
    "landscape/crystals",
    "landscape/rocks",
    "magic/forcefield",
    "ship/prow",
    "ship/rail",
    "structures/cave",
    "structures/ruin",
    "walls",
)
NAME = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
# "131", "131-03" with a dye, "131-c-01-03" from one dye to another.
ENDING = re.compile(r"(\d{3})(?:-(\d\d)|-c-(\d\d)-(\d\d))?")
UNDYED = "00"
# What each shape needs, and the kind of placement that its sides give.
NEEDS: Mapping[str, tuple[str, ...]] = {
    "wall": ("material", "height", "sides", "thickness"),
    "upper-wall": ("material", "height", "sides", "thickness", "bottom"),
    "block": ("material", "height"),
    "cut": ("material", "height", "sides"),
    "round": ("material", "height", "sides"),
    "rock": ("material", "height"),
    "slope": ("material", "height", "sides"),
    "roof": ("material", "height", "sides", "eave"),
    "picture": ("why",),
}
PLACEMENTS = {
    "wall": "edges", "upper-wall": "edges", "cut": "without", "round": "without", "slope": "high", "roof": "fall",
}
WALLS = ("wall", "upper-wall")
ONLY_FOR: Mapping[str, tuple[str, ...]] = {
    "thickness": WALLS, "top": WALLS, "opening": ("wall",), "bottom": ("upper-wall",), "eave": ("roof",),
    "why": ("picture",),
}
CAPS = ("own", "none")
# Bits and colour type of a PNG file with red, green, blue and alpha.
RGBA = bytes((8, 6))
RGB = bytes((8, 2))


class Report:
    def __init__(self) -> None:
        self.diagnostics: list[dict[str, Any]] = []

    def add(self, code: str, **where: Any) -> None:
        self.diagnostics.append({"code": code, **where})


def split(picture: str) -> tuple[str, str]:
    """Split a picture's name into the name in the table and its ending."""

    name, _, ending = picture.rpartition(".")
    return name, ending


def looks(table: Mapping[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield each picture name of the table with all fields that hold for it."""

    for family in table["families"]:
        own = {key: value for key, value in family.items() if key not in ("pictures", "except")}
        for name in family["pictures"]:
            yield name, own
        for exception in family.get("except", ()):
            changed = {key: value for key, value in exception.items() if key != "pictures"}
            for name in exception["pictures"]:
                yield name, {**own, **changed}


def _art(root: Path) -> dict[str, tuple[str, set[str]]]:
    """Return the folder and the endings of every picture name."""

    art: dict[str, tuple[str, set[str]]] = {}
    for path in sorted((root / "arch").rglob("*.png")):
        name, ending = split(path.stem)
        folder = path.parent.relative_to(root / "arch").as_posix()
        art.setdefault(name, (folder, set()))[1].add(ending)
    return art


def load_animations(root: Path) -> dict[str, tuple[int, list[str]]]:
    """Return the number of facings and the pictures of every animation."""

    animations: dict[str, tuple[int, list[str]]] = {}
    for path in sorted((root / "arch").rglob("*.anim")):
        name, facings, pictures = "", 1, []
        for line in path.read_text(encoding="utf-8").splitlines():
            word, _, value = line.strip().partition(" ")
            if word == "anim":
                name, facings, pictures = value, 1, []
            elif word == "facings":
                facings = int(value)
            elif word == "mina":
                animations[name] = facings, pictures
            elif word and not value:
                pictures.append(word)
    return animations


def _shown(
    thing: Thing, values: Values, animations: Mapping[str, tuple[int, list[str]]]
) -> Iterator[str]:
    """Yield the pictures that a thing on a map can show."""

    face = values.get(thing, "face")
    if face:
        yield face
    facings, pictures = animations.get(values.get(thing, "animation") or "", (1, []))
    direction = values.integer(thing, "direction")
    if facings > 1 and 0 <= direction < facings:
        each = len(pictures) // facings
        pictures = pictures[direction * each : (direction + 1) * each]
    yield from pictures


def _check_references(table: Mapping[str, Any], report: Report) -> None:
    """Check every name that points to another part of the table."""

    materials, dyes, sides = table["materials"], table["dyes"], table["sides"]
    used: dict[str, set[str]] = {"material": set(), "dye": set(), "sides": set()}
    tables = {"material": materials, "dye": dyes, "sides": sides}

    def use(kind: str, name: str, where: str) -> None:
        used[kind].add(name)
        if name not in tables[kind]:
            report.add(f"unknown-{kind}", name=name, where=where)

    for kind, known in tables.items():
        for name in known:
            if not NAME.fullmatch(name) or (kind == "material" and name in CAPS):
                report.add("bad-name", kind=kind, name=name)
    for name, material in materials.items():
        if material["cap"] not in CAPS:
            use("material", material["cap"], f"cap of {name}")
        if "worn" in material:
            use("material", material["worn"], f"worn of {name}")
    for name, table_of_sides in sides.items():
        kinds = {next(iter(placement)) for placement in table_of_sides.values()}
        lists = [value for placement in table_of_sides.values() for value in placement.values() if isinstance(value, list)]
        if (
            len(kinds) != 1
            or any(not re.fullmatch(r"[0-9]{3}", number) for number in table_of_sides)
            or any(len(set(value)) != len(value) for value in lists)
        ):
            report.add("bad-sides", name=name)

    families = set()
    for family in table["families"]:
        name = family["family"]
        if name in families:
            report.add("family-twice", family=name)
        families.add(name)
        for code, dye in family.get("colours", {}).items():
            if not re.fullmatch(r"\d\d", code) or code == UNDYED:
                report.add("bad-colour", family=name, colour=code)
            use("dye", dye, name)

    for picture, look in looks(table):
        shape = look["shape"]
        for field in NEEDS[shape]:
            if field not in look:
                report.add("missing-field", picture=picture, shape=shape, field=field)
        for kind in used:
            if kind in look:
                use(kind, look[kind], picture)
        if shape == "picture":
            # What it inherits does not matter, but clients refuse a table with this.
            if "bottom" in look:
                report.add("field-of-another-shape", picture=picture, shape=shape, field="bottom")
            continue
        for field, shapes in ONLY_FOR.items():
            if field in look and shape not in shapes:
                report.add("field-of-another-shape", picture=picture, shape=shape, field=field)
        if "eave" in look and look["eave"] > look.get("height", look["eave"]):
            report.add("eave-above-height", picture=picture)
        if "bottom" in look and look["bottom"] >= look.get("height", look["bottom"] + 1):
            report.add("bottom-not-below-height", picture=picture)
        placements = sides.get(look.get("sides"), {}).values()
        if any(PLACEMENTS.get(shape) not in placement for placement in placements):
            report.add("sides-of-another-shape", picture=picture, shape=shape, sides=look["sides"])

    for kind, known in tables.items():
        for name in sorted(set(known) - used[kind]):
            report.add("unused", kind=kind, name=name)


def _check_pictures(
    root: Path, table: Mapping[str, Any], report: Report
) -> dict[str, int]:
    """Check the names of pictures against the art and the maps."""

    art = _art(root)
    known: dict[str, dict[str, Any]] = {}
    for name, look in looks(table):
        if name in known:
            report.add("picture-twice", picture=name)
        elif name not in art:
            report.add("no-such-picture", picture=name)
        known[name] = look

    values = Values(load_prototypes(root))
    animations = load_animations(root)
    maps = load_maps(root)
    first: dict[str, str] = {}
    counts: dict[str, int] = defaultdict(int)
    for path, authored in sorted(maps.items()):
        for thing in authored.things:
            shown = set(_shown(thing, values, animations))
            for picture in shown:
                first.setdefault(picture, path)
            shapes = {known[name]["shape"] for name, _ in map(split, shown) if name in known}
            if shapes:
                counts["pictures" if shapes == {"picture"} else "shapes"] += 1

    missing: dict[str, str] = {}
    for picture, path in sorted(first.items()):
        name, ending = split(picture)
        look = known.get(name)
        if look is None:
            if art.get(name, ("",))[0].startswith(tuple(f"{folder}/" for folder in FOLDERS)) or (
                art.get(name, ("",))[0] in FOLDERS
            ):
                missing.setdefault(name, path)
            continue
        if look["shape"] == "picture":
            continue
        match = ENDING.fullmatch(ending)
        if match is None:
            report.add("unknown-ending", picture=picture, map=path)
            continue
        number, *colours = match.groups()
        if "sides" in look and number not in table["sides"].get(look["sides"], {number: None}):
            report.add("unknown-number", picture=picture, sides=look["sides"], map=path)
        for colour in colours:
            if colour not in (None, UNDYED) and colour not in look.get("colours", {}):
                report.add("unknown-colour", picture=picture, map=path)
    for name, path in missing.items():
        report.add("not-in-table", picture=name, map=path)
    return {"maps": len(maps), "names": len(known), **counts}


def _check_floors(
    root: Path, walls: Mapping[str, Any], schema: Mapping[str, Any], report: Report
) -> Optional[Mapping[str, Any]]:
    """Check the table of floors against the art, the kinds of ground and the other table.

    Return its floors, or None if the table does not have its form.
    """

    try:
        table = load_json(root / GROUND_TABLE)
        validate_instance(table, schema)
    except ContractError as error:
        report.add("ground-schema", message=str(error))
        return None
    pictures = {path.stem for path in (root / "arch").rglob("*.png")}
    named = {name for name, _ in looks(walls)}
    for floor, look in table["floors"].items():
        if floor not in pictures:
            report.add("no-such-floor", picture=floor)
        if split(floor)[0] in named:
            report.add("floor-in-both-tables", picture=floor)
        if not (root / TABLE.parent / GROUND / f"{look['kind']}.json").is_file():
            report.add("unknown-ground", picture=floor, kind=look["kind"])
    return table["floors"]


def _check_things(
    root: Path, sheet: Mapping[str, Any], grounds: Optional[Mapping[str, Any]], schema: Mapping[str, Any], report: Report
) -> int:
    """Check the table of things on floors against the art, the ground and the pictures.

    `grounds` has the floors of the other table, or is None if that table is already a finding.
    """

    try:
        table = load_json(root / THING_TABLE)
        validate_instance(table, schema)
    except ContractError as error:
        report.add("thing-schema", message=str(error))
        return 0
    sets, floors = table["sets"], table["floors"]
    used = set()
    for name, look in sets.items():
        if not NAME.fullmatch(name):
            report.add("bad-name", kind="set", name=name)
        # A share for `chance`, a count for all others.
        needed, other = ("share", "count") if look["way"] == "chance" else ("count", "share")
        if needed not in look:
            report.add("missing-field", set=name, field=needed)
        if other in look:
            report.add("field-of-another-way", set=name, field=other)
        if not look["mix"]:
            report.add("empty-mix", set=name)
        for kind in look["mix"]:
            if kind not in sheet.get("kinds", {}):
                report.add("unknown-thing", set=name, kind=kind)
        if "fewer" in look:
            other_set = sets.get(look["fewer"])
            if other_set is None or look["fewer"] == name:
                report.add("unknown-set", name=look["fewer"], where=name)
            elif other_set["way"] != look["way"]:
                report.add("fewer-of-another-way", set=name, fewer=look["fewer"])
    pictures = {path.stem for path in (root / "arch").rglob("*.png")}
    for floor, look in floors.items():
        if floor not in pictures:
            report.add("no-such-floor", picture=floor)
        # The ground below stands in one of the two tables, never in both.
        if grounds is not None and ("kind" in look) == (floor in grounds):
            report.add("ground-not-in-one-table", picture=floor)
        if "turn" in look and "kind" not in look:
            report.add("turn-without-ground", picture=floor)
        if "kind" in look and not (root / TABLE.parent / GROUND / f"{look['kind']}.json").is_file():
            report.add("unknown-ground", picture=floor, kind=look["kind"])
        if "set" in look:
            used.add(look["set"])
            if look["set"] not in sets:
                report.add("unknown-set", name=look["set"], where=floor)
            elif sets[look["set"]]["way"] == "rows" and "turn" not in look:
                report.add("rows-without-turn", picture=floor)
        elif "kind" not in look:
            report.add("floor-without-anything", picture=floor)
    reached = list(used)
    while reached:
        fewer = sets.get(reached.pop(), {}).get("fewer")
        if fewer is not None and fewer not in used:
            used.add(fewer)
            reached.append(fewer)
    for name in sorted(set(sets) - used):
        report.add("unused", kind="set", name=name)
    return len(floors)


def _check_objects(
    root: Path, sheets: Mapping[str, Mapping[str, Any]], schema: Mapping[str, Any],
    mix_schema: Mapping[str, Any], report: Report,
) -> tuple[int, int]:
    """Check the tables of furniture, plants, lamps, ships and more against the art and the pictures.

    Return how many old pictures get a new one, and how many get several.
    """

    tables = []
    for path, form in ((OBJECT_TABLE, schema), (MIX_TABLE, mix_schema)):
        try:
            loaded = load_json(root / path)
            validate_instance(loaded, form)
            tables.append(loaded)
        except ContractError as error:
            report.add("object-schema", file=path.name, message=str(error))
    if len(tables) < 2:
        return 0, 0
    table, mixes = tables
    kinds = [kind for sheet in sheets.values() for kind in sheet["kinds"]]
    lies = {kind: about["lies"] for sheet in sheets.values() for kind, about in sheet["kinds"].items()}
    for kind in sorted({kind for kind in kinds if kinds.count(kind) > 1}):
        report.add("object-in-two-sheets", kind=kind)
    pictures = {path.stem for path in (root / "arch").rglob("*.png")}
    used = set()
    for picture, look in table["pictures"].items():
        if picture not in pictures:
            report.add("no-such-picture", picture=picture)
        if "raised" in look and "doubled" in look:
            report.add("raised-and-doubled", picture=picture)
        for kind in (look[field] for field in ("kind", "raised", "doubled") if field in look):
            used.add(kind)
            if kind not in kinds:
                report.add("unknown-object", picture=picture, kind=kind)
    for picture in table.get("shows_nothing", ()):
        if picture not in pictures:
            report.add("no-such-picture", picture=picture)
        if picture in table["pictures"]:
            report.add("shows-something", picture=picture)
    for picture, mix in mixes["pictures"].items():
        if picture not in pictures:
            report.add("no-such-picture", picture=picture)
        if picture in table["pictures"] or picture in table.get("shows_nothing", ()):
            report.add("picture-in-two-tables", picture=picture)
        if sum(part["weight"] for part in mix["of"]) != 100:
            report.add("weights-not-100", picture=picture)
        looks = [part["look"] for part in mix["of"]]
        for look in sorted(set(looks)):
            used.add(look)
            if look not in kinds:
                report.add("unknown-object", picture=picture, kind=look)
            if looks.count(look) > 1:
                report.add("look-twice", picture=picture, kind=look)
        if len({lies[look] for look in looks if look in lies}) > 1:
            report.add("some-looks-lie", picture=picture)
    for kind in sorted(set(kinds) - used):
        report.add("unused", kind="object", name=kind)
    return len(table["pictures"]), len(mixes["pictures"])


def _object_lists(root: Path) -> list[str]:
    """Return the names of the lists that describe the sheets of objects."""

    folder = root / TABLE.parent / OBJECTS
    return sorted(path.name for path in folder.glob("*.json") if path.name != RECORD)


def _check_sheets(folder: Path, about: str, sheet: Mapping[str, Any], report: Report) -> set[str]:
    """Check the pictures of things and where they are, and return the names of the files."""

    files = {about}
    for size, facts in sheet.get("sheets", {}).items():
        for use in ("color", "relief"):
            file = facts[use]
            files.add(file)
            path = folder / file
            if Path(file).name != file or path.is_symlink() or not path.is_file():
                report.add("missing-file", file=f"{folder.name}/{file}")
                continue
            data = path.read_bytes()
            if _png_size(data) != tuple(facts["size"]):
                report.add("size-of-picture", file=f"{folder.name}/{file}")
            elif use == "color" and data[24:26] != RGBA:
                report.add("picture-without-alpha", file=f"{folder.name}/{file}")
        for kind, look in sheet["kinds"].items():
            for number, variant in enumerate(look["variants"]):
                x, y, width, height, foot_x, foot_y = variant[size]
                whole = all(isinstance(value, int) for value in variant[size][:4])
                if (
                    not whole or min(width, height) < 1
                    or x + width > facts["size"][0] or y + height > facts["size"][1]
                    or foot_x > width or foot_y > height
                ):
                    report.add("place-of-thing", kind=kind, variant=number, size=size)
    return files


def _check_items(folder: Path, schema: Mapping[str, Any], report: Report) -> set[str]:
    """Check the new pictures of items, and return the names of the files."""

    try:
        described = load_json(folder / ITEM_LIST)
        validate_instance(described, schema)
    except ContractError as error:
        report.add("items-schema", message=str(error))
        # Which files belong to it is not known.
        return {path.name for path in folder.iterdir()} - set(SHARED_FILES)
    files = {ITEM_LIST}
    for name, picture in described["pictures"].items():
        in_bag = picture.get("in_bag")
        if in_bag is not None and "in_bag" in described["pictures"].get(in_bag, {"in_bag": None}):
            report.add("bad-picture-in-bag", picture=name, in_bag=in_bag)
    for group, ends in (("pictures", ("",)), ("undyed", ("", "-guide"))):
        for name, sizes in described[group].items():
            for size, part in (("full", ""), ("half", "-half")):
                width, height, foot_x, foot_y = sizes[size]
                if foot_x > width or foot_y > height:
                    report.add("foot-outside-the-picture", picture=name, size=size)
                for end in ends:
                    file = f"{name}{part}{end}.png"
                    files.add(file)
                    path = folder / file
                    if path.is_symlink() or not path.is_file():
                        report.add("missing-file", file=f"{ITEMS}/{file}")
                        continue
                    data = path.read_bytes()
                    if _png_size(data) != (width, height):
                        report.add("size-of-picture", file=f"{ITEMS}/{file}")
                    elif not end and data[24:26] != RGBA:
                        report.add("picture-without-alpha", file=f"{ITEMS}/{file}")
    return files


def _open_list(
    folder: Path, about: str, schema: Mapping[str, Any], report: Report
) -> Optional[dict[str, Any]]:
    """Read a list of pictures that has their hashes itself. Return None if it does not have its form."""

    for file in ("COPYING", CREDITS):
        if not (folder / file).is_file():
            report.add("missing-file", file=f"{folder.name}/{file}")
    try:
        described = load_json(folder / about)
        validate_instance(described, schema)
    except ContractError as error:
        report.add(f"{folder.name}-schema", message=str(error))
        return None
    return described


def _check_listed(
    folder: Path, about: str, pictures: Iterable[tuple[Mapping[str, Any], bytes]], report: Report
) -> set[str]:
    """Check pictures against size and hash in their list, and return the names of all files of the folder."""

    files = {"COPYING", CREDITS, about}
    for picture, colours in pictures:
        file = picture["file"]
        if file in files:
            report.add("picture-twice", file=f"{folder.name}/{file}")
        files.add(file)
        path = folder / file
        if path.is_symlink() or not path.is_file():
            report.add("missing-file", file=f"{folder.name}/{file}")
            continue
        data = path.read_bytes()
        if len(data) != picture["bytes"] or hashlib.sha256(data).hexdigest() != picture["sha256"]:
            report.add("changed-file", file=f"{folder.name}/{file}")
        elif list(_png_size(data)) != picture["size"]:
            report.add("size-of-picture", file=f"{folder.name}/{file}")
        elif data[24:26] != colours:
            report.add("picture-with-other-colours", file=f"{folder.name}/{file}")
    return files


def _check_liquid(folder: Path, schema: Mapping[str, Any], report: Report) -> set[str]:
    """Check the pictures of water or lava, and return the names of the files."""

    about = f"{folder.name}.json"
    described = _open_list(folder, about, schema, report)
    if described is None:  # Which files belong to it is not known.
        return {path.name for path in folder.iterdir()}
    pictures = []
    pairs = [(depth, RGB) for depths in described["kinds"].values() for depth in depths]
    # What shines on ground and walls lies exactly over their pictures.
    for place, lights in described.get("light", {}).items():
        if not lights:
            report.add("empty-list", file=f"{folder.name}/{about}", list=place)
        for name, light in lights.items():
            pairs.append((light, RGBA))
            if not NAME.fullmatch(name):
                report.add("bad-name", file=f"{folder.name}/{about}", name=name)
                continue
            material = folder.parent / (GROUND if place == "ground" else "") / f"{name}.json"
            if light["full"]["size"] != _size_of_material(material):
                report.add("light-that-fits-no-picture", file=f"{folder.name}/{light['full']['file']}", material=name)
    for pair, colours in pairs:
        full, half = pair["full"], pair["half"]
        pictures += [(full, colours), (half, colours)]
        if full["size"] != [2 * side for side in half["size"]]:
            report.add("half-of-another-size", file=f"{folder.name}/{half['file']}")
    for name in ("waves", "rings"):
        if name not in described:
            continue
        moving = described[name]
        pictures.append((moving, RGBA))
        (width, height), columns = moving["moment"], moving["columns"]
        rows, left = divmod(moving["moments"], columns)
        if left or moving["size"] != [width * columns, height * rows]:
            report.add("moments-outside-the-picture", file=f"{folder.name}/{moving['file']}")
    return _check_listed(folder, about, pictures, report)


def _check_slabs(root: Path, folder: Path, schema: Mapping[str, Any], report: Report) -> set[str]:
    """Check where roads fray out in loose slabs, and return the names of the files."""

    about = f"{folder.name}.json"
    described = _open_list(folder, about, schema, report)
    if described is None:
        return {path.name for path in folder.iterdir()}
    stones = described["stones"]
    for name in ("stones", "frays"):
        if not described[name]:
            report.add("empty-list", file=f"{folder.name}/{about}", list=name)
    for ground, picture in stones.items():
        if not NAME.fullmatch(ground):
            report.add("bad-name", file=f"{folder.name}/{about}", name=ground)
        elif picture["size"] != _size_of_material(folder.parent / GROUND / f"{ground}.json"):
            report.add("stones-that-fit-no-ground", ground=ground)
    pictures = {path.stem for path in (root / "arch").rglob("*.png")}
    for name, fray in described["frays"].items():
        if name not in pictures:
            report.add("no-such-picture", picture=name)
        if fray["of"] not in stones:
            report.add("ground-without-stones", picture=name, ground=fray["of"])
        if set(fray.get("edges", ())) in ({"north", "south"}, {"east", "west"}) or (
            len(set(fray.get("edges", ()))) < len(fray.get("edges", ()))
        ):
            report.add("edges-that-do-not-meet", picture=name)
    for ground in sorted(set(stones) - {fray["of"] for fray in described["frays"].values()}):
        report.add("unused-stones", ground=ground)
    return _check_listed(folder, about, [(picture, RGBA) for picture in stones.values()], report)


def _size_of_material(path: Path) -> Optional[list[int]]:
    """Return width and height of the full picture of a material, or None if there is none that can be read."""

    try:
        files = load_json(path)["files"].values()
        return next([file["width"], file["height"]] for file in files if (file["use"], file["scale"]) == ("color", 1))
    except (ContractError, LookupError, TypeError, AttributeError, StopIteration):
        return None  # The check of the material says why.


def _check_icons(root: Path, schema: Mapping[str, Any], report: Report) -> int:
    """Check which new picture each old one of an item gets."""

    try:
        table = load_json(root / ICON_TABLE)
        validate_instance(table, schema)
        there = load_json(root / TABLE.parent / ITEMS / ITEM_LIST)["pictures"].keys()
    except (AttributeError, ContractError, KeyError, TypeError) as error:
        report.add("icon-schema", message=str(error))
        return 0
    old = {path.stem for path in (root / "arch").rglob("*.png")}
    for picture, new in table["pictures"].items():
        if picture not in old:
            report.add("no-such-picture", picture=picture)
        if new not in there:
            report.add("unknown-item", picture=picture, item=new)
    for picture in table.get("only_in_bags", ()):
        if picture not in table["pictures"]:
            report.add("no-icon-for-the-bag", picture=picture)
    return len(table["pictures"])


def _check_files(
    root: Path, table: Mapping[str, Any], sheet: Mapping[str, Any],
    objects: Mapping[str, Mapping[str, Any]], schema: Mapping[str, Any],
    item_schema: Mapping[str, Any], listed: Mapping[str, Mapping[str, Any]], report: Report,
) -> tuple[int, int]:
    """Check that materials are there, or planned, and that all files are whole. A planned one may have files.

    Return how many materials of walls and of ground have files.
    """

    folder = root / TABLE.parent
    expected = {TABLE.name, *SHARED_FILES}
    ready = 0
    for name, material in table["materials"].items():
        if not (folder / f"{name}.json").is_file():
            if "planned" not in material:
                report.add("material-without-files", material=name)
            continue
        ready += 1
        expected |= _check_material(folder, name, schema, report)
    if ready:
        _check_record(folder, "", expected - {TABLE.name, "COPYING", RECORD}, report)

    ground = folder / GROUND
    kinds = sorted(path.stem for path in ground.glob("*.json") if path.name != RECORD)
    if ground.is_dir():
        files = {CREDITS}
        for name in kinds:
            files |= _check_material(folder, f"{GROUND}/{name}", schema, report)
        _check_record(ground, f"{GROUND}/", {Path(file).name for file in files}, report)
        expected |= {f"{GROUND}/{file}" for file in SHARED_FILES} | (files - {CREDITS})
        expected.add(GROUND_TABLE.name)

    things = folder / THINGS
    if things.is_dir():
        if sheet:
            files = _check_sheets(things, SHEET, sheet, report)
            _check_record(things, f"{THINGS}/", files | {CREDITS}, report)
        else:  # Already a finding; which files belong to it is not known.
            files = {path.name for path in things.iterdir()}
        expected |= {f"{THINGS}/{file}" for file in files | set(SHARED_FILES)}
        expected.add(THING_TABLE.name)

    pictured = folder / OBJECTS
    if pictured.is_dir():
        files = set()
        for about, described in objects.items():
            files |= _check_sheets(pictured, about, described, report)
        if len(objects) < len(_object_lists(root)):  # Already a finding, as above.
            files = {path.name for path in pictured.iterdir()} - set(SHARED_FILES)
        else:
            _check_record(pictured, f"{OBJECTS}/", files | {CREDITS}, report)
        expected |= {f"{OBJECTS}/{file}" for file in files | set(SHARED_FILES)}
        expected |= {OBJECT_TABLE.name, MIX_TABLE.name}

    items = folder / ITEMS
    if items.is_dir():
        files = _check_items(items, item_schema, report)
        _check_record(items, f"{ITEMS}/", files | {CREDITS}, report)
        expected |= {f"{ITEMS}/{file}" for file in files | set(SHARED_FILES)}
        expected.add(ICON_TABLE.name)

    for name, form in listed.items():
        if (folder / name).is_dir():
            files = _check_slabs(root, folder / name, form, report) if name == SLABS else (
                _check_liquid(folder / name, form, report)
            )
            expected |= {f"{name}/{file}" for file in files}

    for path in sorted(folder.rglob("*")):
        file = path.relative_to(folder).as_posix()
        if not path.is_dir() and file not in expected:
            report.add("file-of-no-material", file=file)
    return ready, len(kinds)


def _check_material(
    folder: Path, material: str, schema: Mapping[str, Any], report: Report
) -> set[str]:
    """Check the files of one material and return them, as paths below the folder."""

    place, slash, name = material.rpartition("/")
    place += slash
    about = f"{material}.json"
    try:
        described = load_json(folder / about)
        validate_instance(described, schema)
    except ContractError as error:
        report.add("material-schema", material=material, message=str(error))
        pictures = (folder / place).glob(f"{name}*.png")
        return {about, *(path.relative_to(folder).as_posix() for path in pictures)}
    if described["name"] != name:
        report.add("material-of-another-name", material=material)
    if not any(file["use"] == "color" and file["scale"] == 1 for file in described["files"].values()):
        report.add("material-without-picture", material=material)
    if place and not {"tile", "height"} <= described.keys():
        report.add("ground-without-tile-or-height", material=material)
    if "height" in described and not any(
        file["use"] == "relief" and file["scale"] == 1 for file in described["files"].values()
    ):
        report.add("height-without-relief", material=material)
    if any(described["repeat"][side] % size for side, size in described.get("tile", {}).items()):
        report.add("repeat-within-a-tile", material=material)

    expected = {about}
    for file, facts in described["files"].items():
        expected.add(place + file)
        path = folder / place / file
        if Path(file).name != file or path.is_symlink() or not path.is_file():
            report.add("missing-file", material=material, file=file)
            continue
        data = path.read_bytes()
        if len(data) != facts["bytes"] or hashlib.sha256(data).hexdigest() != facts["sha256"]:
            report.add("changed-file", material=material, file=file)
            continue
        margin = described.get("margin", 0)
        sizes = tuple((described["repeat"][side] + margin) * facts["scale"] for side in ("width", "height"))
        if not _png_size(data) == (facts["width"], facts["height"]) == sizes:
            report.add("size-of-picture", material=material, file=file)
        elif "height" in described and facts["use"] == "relief" and data[24:26] != RGBA:
            report.add("relief-without-height", material=material, file=file)
    return expected


def _check_record(folder: Path, place: str, files: set[str], report: Report) -> None:
    """Check that the record of how the pictures were made has the hashes of the files.

    Findings name a file with its place below the folder of the table.
    """

    for file in SHARED_FILES:
        if not (folder / file).is_file():
            report.add("missing-file", file=place + file)
    if not (folder / RECORD).is_file():
        return
    try:
        recorded = load_json(folder / RECORD)
        outputs = recorded.get("outputs") if isinstance(recorded, dict) else None
    except ContractError as error:
        report.add("bad-record", file=place + RECORD, message=str(error))
        return
    if not isinstance(outputs, dict):
        report.add("bad-record", file=place + RECORD, message="outputs is not an object")
        return
    for file in sorted(files | set(outputs)):
        path = folder / file
        found = hashlib.sha256(path.read_bytes()).hexdigest() if file in files and path.is_file() else None
        if found is None or outputs.get(file) != found:
            report.add("record-of-another-file", file=place + file)


def _png_size(data: bytes) -> tuple[int, int]:
    """Return the width and height of a PNG file, or zeros for anything else."""

    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return 0, 0
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def _unsupported(schema: Any) -> set[str]:
    """Return keywords that the schema checker of this repository would ignore."""

    found = set(schema) - SUPPORTED_SCHEMA_KEYS
    children = [*schema.get("properties", {}).values(), *schema.get("$defs", {}).values()]
    children += [schema[key] for key in ("items", "additionalProperties") if isinstance(schema.get(key), dict)]
    for child in [*children, *schema.get("oneOf", ())]:
        found |= _unsupported(child)
    return found


def validate(root: Path, schema_root: Path = ROOT) -> dict[str, Any]:
    report = Report()
    scan: dict[str, int] = {}
    try:
        schemas = [load_json(schema_root / path) for path in (
            SCHEMA, MATERIAL_SCHEMA, GROUND_SCHEMA, THING_SCHEMA, SHEET_SCHEMA, ITEM_SCHEMA, OBJECT_SCHEMA,
            ICON_SCHEMA, MIX_SCHEMA, *LISTED.values(),
        )]
        (
            schema, material_schema, ground_schema, thing_schema, sheet_schema, item_schema, object_schema,
            icon_schema, mix_schema, *listed_schemas,
        ) = schemas
        unsupported = set().union(*map(_unsupported, schemas))
        if unsupported:
            raise ContractError(f"unsupported schema keywords: {sorted(unsupported)}")
        table = load_json(root / TABLE)
        validate_instance(table, schema)
    except ContractError as error:
        report.add("schema", message=str(error))
    else:
        _check_references(table, report)
        scan = _check_pictures(root, table, report)
        scan["families"] = len(table["families"])
        scan["materials"] = len(table["materials"])
        sheet: dict[str, Any] = {}
        things = root / TABLE.parent / THINGS
        if things.is_dir():
            try:
                described = load_json(things / SHEET)
                validate_instance(described, sheet_schema)
                sheet = described
            except ContractError as error:
                report.add("sheet-schema", message=str(error))
        objects: dict[str, dict[str, Any]] = {}
        pictured = root / TABLE.parent / OBJECTS
        for about in _object_lists(root):
            try:
                described = load_json(pictured / about)
                validate_instance(described, sheet_schema)
                objects[about] = described
            except ContractError as error:
                report.add("sheet-schema", file=f"{OBJECTS}/{about}", message=str(error))
        scan["materials_ready"], scan["ground"] = _check_files(
            root, table, sheet, objects, material_schema, item_schema, dict(zip(LISTED, listed_schemas)), report
        )
        if pictured.is_dir() and len(objects) == len(_object_lists(root)):
            scan["objects"], scan["mixes"] = _check_objects(root, objects, object_schema, mix_schema, report)
        if (root / TABLE.parent / ITEMS).is_dir():
            scan["icons"] = _check_icons(root, icon_schema, report)
        if (root / TABLE.parent / GROUND).is_dir():
            grounds = _check_floors(root, table, ground_schema, report)
            scan["floors"] = len(grounds or {})
            if sheet:
                scan["thing_floors"] = _check_things(root, sheet, grounds, thing_schema, report)
    return {"ok": not report.diagnostics, "diagnostics": report.diagnostics, "scan": scan}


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
