#!/usr/bin/env python3
"""Count the old pictures that players of the new game still see.

It reads a converted world, asks of everything in it which picture shows it, and sorts these
into three groups: drawn new, replaced but not drawn yet, and without a replacement.
docs/OLD_PICTURES.md explains the groups, the list and what makes the check fail.
"""

from __future__ import annotations

import argparse
from collections import Counter
from functools import cached_property
import json
from pathlib import Path
import re
import sys
from typing import Any, Iterator, Mapping, NamedTuple, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.validate_wall_kinds import load_animations, looks, split
from tools.world_conversion.water import plain


LIST = Path("tools/old_pictures.tsv")
HEADER = ("picture", "kind", "state", "all maps", "first area")
# Brynknot and the island where new characters begin.
FIRST_AREA = frozenset({"brynknot", "deserted_tutorial_island"})
NEW, WAITS, OLD = "new", "waits", "old"

DIRECTIONS = (
    "none", "north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest",
)
# The web client draws walls and blocks of these layers, and has stone of its own for two walls
# whose material has no picture yet.
MASONRY = ("item", "item2", "wall")
OWN_STONE = re.compile(r"wall_stone(?:2|17)(?!\d)")
STANDING = ("wall", "upper-wall", "block", "cut", "round")

# The first that fits. The words are looked for anywhere in the name, `^` only at its start.
KINDS = (
    ("Black squares", "^blocked"),
    ("Water and lava", "^water ^lake ^lava ^floor_lava ^swamp ^stream ^pool"),
    ("Roofs", "^roof ^chimney"),
    ("Plants and litter", "tree_branch tree_cut"),
    ("Trees", "tree cactus"),
    ("Ships and wagons", "ship_ ^sail ^tackelage ^wagon ^mast ^bollard rudder"),
    ("Flags and hangings", "flag fmask_rockforge wmask_ chains"),
    ("Bones and graves", "bone skel corpse grave tomb coffin sarcoph"),
    ("Stairs, ladders and bridges", "stair ladder ^exit ^hole portal bridge"),
    ("Lamps, fences, doors and signs", "door gate fence sign lantern lamp torch candle brazier"
     " curtain announcement grate"),
    ("Carpets and wall pictures", "carpet ^picture"),
    ("Furniture, chests and pottery", "bed chair bench table chest barrel shelf cupboard drawer"
     " couch throne ^bank locker ^box basket ^keg ^urn amphora pottery bucket desk bowl anvil"
     " kitchen cauld bath basin luggage crate weapon_rack stool loom mirror bar1 fireplace clock"),
    ("Statues, altars and pillars", "statue altar shrine fountain obelisk pillar stonehenge dolmen"
     " pedestal"),
    ("Rock and slopes", "^fwall_rock ^fwall_grit ^fwall_sand ^fwall_lava ^fwall_fire ^fwall_ice"
     " ^fwall_cave ^cave ^mountain"),
    ("Loose rock and crystals", "rock boulder ^crystal ^stone ^small_stones ^fstone1_m"),
    ("Walls", "^wall ^fwall ^ring_wall ^forcefield ^seethrough_wall"),
    ("Plants and litter", "plant grass flower mushroom grain straw thorn bush lily ivy"
     " spider_web reed trash wood_pile seashell starfish pumpkin"),
)


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class Shown(NamedTuple):
    """What shows a thing: its picture, or the animation of somebody who moves."""

    picture: str
    state: str
    kind: str


class Pictures:
    """What replaces an old picture, and whether the new game draws that."""

    def __init__(self, root: Path) -> None:
        materials = root / "materials"
        table = _load(materials / "kinds.json")
        self.sides, self.materials = table["sides"], table["materials"]
        self.walls = dict(looks(table))
        self.floors = {
            name
            for file in ("ground-kinds.json", "thing-kinds.json")
            for name in _load(materials / file)["floors"]
        }
        self.items = set(_load(materials / "items" / "items.json")["pictures"])
        lines = (root / "models3d" / "models.tsv").read_text(encoding="utf-8").splitlines()
        self.replaced = {line.split("\t")[0] for line in lines[1:]}
        icons = _load(materials / "item-kinds.json")
        self.replaced |= icons["pictures"].keys() - set(icons.get("only_in_bags", ()))
        for table in ("object-kinds.json", "object-mixes.json"):
            self.replaced |= _load(materials / table)["pictures"].keys()
        # Players, and people of the world.
        self.people = {
            look["animation"]
            for people in _load(root / "figures" / "choices.json")["peoples"]
            for look in people["animations"]
        }
        world = _load(root / "figures" / "people.json")
        self.people |= world["people"].keys() | world.get("adults", {}).keys()
        self.creatures = _load(root / "figures" / "creatures.json")["creatures"].keys()
        self.animations = load_animations(root)

    def wall(self, picture: str) -> Optional[str]:
        """Return the shape of a wall, roof or rock whose material has a picture."""

        name, ending = split(picture)
        family = self.walls.get(name)
        match = re.fullmatch(r"(\d{3})(?:-c)?(?:-(\d\d))?(?:-\d\d)*", ending)
        if family is None or match is None or family["shape"] == "picture":
            return None
        shape, (number, colour) = family["shape"], match.groups()
        if "sides" in family and number not in self.sides[family["sides"]]:
            return None
        if colour not in (None, "00") and colour not in family.get("colours", {}):
            return None
        # The page draws slopes by itself.
        if shape != "slope" and self.materials[family["material"]].get("planned"):
            if shape == "roof" or not OWN_STONE.match(name):
                return None
        return shape if family.get("top") in (None, "battlements") else None

    def frames(self, animation: str, direction: int) -> list[str]:
        facings, pictures = self.animations.get(animation, (1, []))
        each = len(pictures) // facings
        block = {9: direction, 25: direction or 4}.get(facings, 0)
        return pictures[block * each : (block + 1) * each]


def _kind(picture: str, layer: str) -> str:
    if layer == "living":
        return "Creatures and people"
    if layer == "floor" and not picture.startswith(("blocked", "water", "lake", "lava", "swamp")):
        return "Water and lava" if picture.startswith("floor_lava") else "Ground"
    for kind, words in KINDS:
        if any(
            picture.startswith(word[1:]) if word[0] == "^" else word in picture
            for word in words.split()
        ):
            return kind
    if layer == "mask":
        return "Edges and stains on the ground"
    return "Effects" if layer == "effect" else "All else"


def _drawn_as(shape: str, fields: Mapping[str, Any], layer: str) -> bool:
    """Whether the web client draws a thing as the wall, roof or rock that its picture shows.

    It keeps the old picture of everything that is more than that, such as a wall that shines.
    """

    part = fields.get("part") or {}
    if (
        fields.get("animation_step_seconds") or part.get("shape")
        or (fields.get("light") or {}).get("strength")
        or fields.get("rotation_degrees") or fields.get("scale", 1) != 1
        or fields.get("scale_x") or fields.get("scale_y")
        or fields.get("kind") in ("door", "gate")
    ):
        return False
    moved, double = bool(fields.get("offset_x")), bool(fields.get("is_drawn_double"))
    if fields.get("is_roof"):
        plain = layer == "wall" and not moved and not double
        return plain and shape in ("roof", "block", "cut", "round")
    if shape == "slope":
        return layer == "wall" and not moved
    if shape not in STANDING or (shape == "upper-wall" and double):
        return False
    return shape in ("wall", "upper-wall") if moved else layer in MASONRY


def shown(fields: Mapping[str, Any], layer: str, art: Pictures) -> Optional[Shown]:
    """Return what shows a thing, or nothing if players do not see it."""

    if layer == "sys" or any(
        fields.get(name) for name in ("is_invisible", "is_hidden_from_players", "is_secret")
    ):
        return None
    part = fields.get("part") or {}
    if part.get("shape") and part.get("number"):
        return None  # The first tile of a large thing has the picture of all.
    # The kinds of water have names of their own, but no pictures.
    animation, image = plain(fields.get("animation", "")), plain(fields.get("image", ""))
    if layer == "living":
        if animation and (fields.get("is_animated") or not image):
            state = NEW if animation in art.people else WAITS if animation in art.creatures else OLD
            return Shown(animation, state, _kind(animation, layer))
        # Somebody who does not move, or a thing with a will of its own, such as branches in the way.
        return _seen(image, fields, "item", art)
    # A lamp that is out has an animation too, for when it burns. Players see its picture until then.
    moves = fields.get("is_animated") or fields.get("has_directions") or not image
    frames = art.frames(animation, DIRECTIONS.index(fields.get("direction", "none"))) if moves else []
    if frames:
        # The pictures of a gate go from open to shut.
        picture = frames[-1 if fields.get("kind") == "gate" else 0]
    else:
        picture = image or animation
    return _seen(picture, fields, layer, art)


def _seen(picture: str, fields: Mapping[str, Any], layer: str, art: Pictures) -> Optional[Shown]:
    if not picture or picture.startswith("trans."):
        return None
    kind, shape = _kind(picture, layer), art.wall(picture)
    if picture in art.items or (shape and _drawn_as(shape, fields, layer)):
        state = NEW
    elif shape == "rock" or picture in art.replaced or (layer == "floor" and picture in art.floors):
        state = WAITS
    else:
        state = OLD
    return Shown(picture, state, kind)


def _merged(base: Mapping[str, Any], own: Mapping[str, Any]) -> dict[str, Any]:
    fields = dict(base)
    for name, value in own.items():
        before = fields.get(name)
        fields[name] = (
            {**before, **value} if isinstance(before, dict) and isinstance(value, dict) else value
        )
    return fields


class World:
    """A world that `tools.world_conversion` has written."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.own = {
            definition["id"]: definition["fields"]
            for definition in map(_load, sorted((folder / "defs" / "proto").glob("*.jsonc")))
        }
        self._fields: dict[str, dict[str, Any]] = {}

    def fields(self, name: str) -> dict[str, Any]:
        """Return the fields of a definition with those of what it is based on."""

        if name not in self._fields:
            own = self.own[name]
            self._fields[name] = _merged(self.fields(own["base"]) if "base" in own else {}, own)
        return self._fields[name]

    def placed(self) -> Iterator[tuple[str, dict[str, Any], str, Optional[str], int]]:
        """Yield definition, own fields, layer, region and number of all that is on the maps."""

        for plane in sorted((self.folder / "planes").iterdir()):
            regions = {
                zone["id"]: zone["properties"].get("region")
                for zone in _load(plane / "zones.jsonc")["zones"]
            }
            for path in sorted((plane / "layers").rglob("*.jsonc")):
                yield from self._chunk(_load(path), regions)

    def _chunk(
        self, chunk: Mapping[str, Any], regions: Mapping[str, Optional[str]]
    ) -> Iterator[tuple[str, dict[str, Any], str, Optional[str], int]]:
        terrain = chunk.get("terrain", {})
        nothing: dict[str, Any] = {"palette": {}, "rows": []}
        zones, floors = terrain.get("zone", nothing), terrain.get("floor", nothing)

        def region(x: int, y: int) -> Optional[str]:
            row = zones["rows"][y] if y < len(zones["rows"]) else ""
            return regions.get(zones["palette"].get(row[x : x + 1], ""))

        ground = Counter(
            (floors["palette"][sign], region(x, y))
            for y, row in enumerate(floors["rows"])
            for x, sign in enumerate(row)
            if sign in floors["palette"]
        )
        for (name, where), number in ground.items():
            yield name, {}, "floor", where, number
        for thing in chunk.get("objects", ()):
            where, name = region(*thing["at"]), thing["proto"]
            layer = thing.get("layer") or self.fields(name)["layer"]
            yield name, thing.get("fields", {}), layer, where, 1
            comes = self.fields(name).get("kind") == "spawn_point"
            for inner in thing.get("inventory", ()):
                living = comes and self.fields(inner["proto"])["layer"] == "living"
                yield from self._carried(inner, where, inner.get("count", 1) if living else 0)

    def _carried(
        self, thing: Mapping[str, Any], where: Optional[str], number: int
    ) -> Iterator[tuple[str, dict[str, Any], str, Optional[str], int]]:
        """Yield something inside another thing, and what is in it, which nobody sees there."""

        name = thing["proto"]
        yield name, thing.get("fields", {}), self.fields(name)["layer"], where, number
        for inner in thing.get("inventory", ()):
            yield from self._carried(inner, where, 0)


class Row(NamedTuple):
    everywhere: int
    first: int


class Count:
    """How often each picture is seen, as `rows`, and what is only carried, dropped or cast."""

    def __init__(self, world: World, art: Pictures) -> None:
        everywhere: Counter[Shown] = Counter()
        first: Counter[Shown] = Counter()
        known: dict[tuple[str, str, str], Optional[Shown]] = {}
        for name, own, layer, region, number in world.placed():
            key = name, layer, json.dumps(own, sort_keys=True) if own else ""
            if key not in known:
                fields = _merged(world.fields(name), own) if own else world.fields(name)
                known[key] = shown(fields, layer, art)
            look = known[key]
            if look is not None:
                everywhere[look] += number
                first[look] += number if region in FIRST_AREA else 0
        # A definition that no map shows still has a picture, such as the loot of a monster.
        for name in world.own:
            fields = world.fields(name)
            look = shown(fields, fields.get("layer", "sys"), art)
            # Some items have another picture in a bag, and a lamp one for when it burns.
            others = [fields.get("inventory_picture", "")]
            if fields.get("kind") == "lamp":
                others += art.frames(fields.get("animation", ""), 0)[:1]
            for one in (look, *(_seen(other, {}, "item", art) for other in others)):
                if one is not None and one not in everywhere:
                    everywhere[one] = 0
        self.rows = {look: Row(everywhere[look], first[look]) for look in everywhere}

    @cached_property
    def kept(self) -> dict[tuple[str, str], tuple[str, Row]]:
        """Return kind and numbers of all that is still an old picture, by picture and state."""

        kept: dict[tuple[str, str], tuple[str, Row]] = {}
        # The same picture can be of two kinds on two layers, and then the more frequent counts.
        for look, row in sorted(self.rows.items(), key=lambda item: (-item[1].everywhere, item[0])):
            if look.state != NEW:
                key = look.picture, look.state
                kind, before = kept.get(key, (look.kind, Row(0, 0)))
                kept[key] = kind, Row(before.everywhere + row.everywhere, before.first + row.first)
        return kept

    def total(self, state: str, area: str = "everywhere") -> tuple[int, int]:
        """Return how many pictures are seen in an area, and how often."""

        rows = [getattr(row, area) for (_, now), (_, row) in self.kept.items() if now == state]
        return sum(1 for number in rows if number), sum(rows)

    def line(self) -> str:
        """Say in one line how many old pictures are left."""

        def left(area: str) -> str:
            old, waits = self.total(OLD, area), self.total(WAITS, area)
            return (
                f"{old[0] + waits[0]:,} ({waits[0]:,} have a replacement that is not drawn yet)"
            )

        first, everywhere = left("first"), left("everywhere")
        return f"Old pictures left: {first} in the first area, {everywhere} on all maps."


def write(count: Count, path: Path) -> None:
    rows = ["\t".join(HEADER)]
    for (picture, state), (kind, row) in sorted(count.kept.items()):
        rows.append(_text(picture, kind, state, row))
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def _text(picture: str, kind: str, state: str, row: Row) -> str:
    return "\t".join((picture, kind, state, str(row.everywhere), str(row.first)))


def read(path: Path) -> dict[tuple[str, str], str]:
    """Return the lines of the list by picture and state."""

    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or tuple(lines[0].split("\t")) != HEADER:
        raise ValueError(f"{path.name}: the first line has to be {HEADER}")
    kept = {}
    for number, line in enumerate(lines[1:], 2):
        cells = line.split("\t")
        if len(cells) != len(HEADER) or cells[2] not in (WAITS, OLD):
            raise ValueError(f"{path.name}:{number}: not a line of this list")
        if kept.setdefault((cells[0], cells[2]), line) != line:
            raise ValueError(f"{path.name}:{number}: {cells[0]} is there twice")
    return kept


def compare(count: Count, listed: Mapping[tuple[str, str], str]) -> tuple[list[str], list[str]]:
    """Return the lines that the list lacks and those that it has to lose.

    How often a picture is on the maps may change, but not whether it is on any.
    """

    now = {
        key: _text(key[0], kind, key[1], row) for key, (kind, row) in sorted(count.kept.items())
    }

    def differ(
        one: Mapping[tuple[str, str], str], other: Mapping[tuple[str, str], str]
    ) -> list[str]:
        return [
            line for key, line in sorted(one.items())
            if key not in other or _is_placed(line) != _is_placed(other[key])
        ]

    return differ(now, listed), differ(listed, now)


def _is_placed(line: str) -> bool:
    return line.split("\t")[3] != "0"


def table(count: Count) -> str:
    """Return the numbers by kind as a table for people."""

    lines = [
        "Pictures / how often they are placed:",
        "",
        "| Kind | All maps: no replacement | All maps: not drawn yet "
        "| First area: no replacement | First area: not drawn yet |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    kinds: dict[str, Counter[tuple[str, str, str]]] = {}
    for (_, state), (kind, row) in count.kept.items():
        cells = kinds.setdefault(kind, Counter())
        for area, number in row._asdict().items():
            cells[state, area, "pictures"] += number > 0
            cells[state, area, "placed"] += number
    placed = OLD, "everywhere", "placed"
    for kind, cells in sorted(kinds.items(), key=lambda item: -item[1][placed]):
        numbers = (
            f"{cells[state, area, 'pictures']:,} / {cells[state, area, 'placed']:,}"
            for area in Row._fields
            for state in (OLD, WAITS)
        )
        lines.append(f"| {kind} | " + " | ".join(numbers) + " |")
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path, help="the output of tools.world_conversion")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--write", action="store_true", help="write the list anew")
    parser.add_argument("--summary", type=Path, help="append the numbers to this file")
    options = parser.parse_args(argv)
    if not (options.world / "world" / "planes").is_dir():
        parser.error(f"{options.world} has no converted world; tools.world_conversion writes one")
    count = Count(World(options.world / "world"), Pictures(options.root))
    if options.summary:
        with options.summary.open("a", encoding="utf-8") as file:
            file.write(f"## Old pictures\n\n{count.line()}\n\n{table(count)}\n")
    print(count.line())
    path = options.root / LIST
    if options.write:
        write(count, path)
        return 0
    lacks, loses = compare(count, read(path))
    for title, lines in (("Add", lacks), ("Take out", loses)):
        if lines:
            print(f"\n{title} in {LIST} (docs/OLD_PICTURES.md says when that is right):")
            print("\n".join(lines))
    return 1 if lacks or loses else 0


if __name__ == "__main__":
    raise SystemExit(main())
