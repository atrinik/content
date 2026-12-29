"""Water: which of it is lively, calm or dark.

`water.json` beside this file is kept by hand. Classic has one water for everything, so this
comes after the comparison with Classic. `docs/WORLD_WATER.md` explains all of it.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any, Iterable, Iterator, Mapping, NamedTuple, Optional

from . import ConversionError
from .layout import MAIN_PLANE
from .weather import _cells


TABLE = Path(__file__).with_name("water.json")
LIVELY = "lively"  # The usual kind. It keeps the names that water had before.

Documents = Mapping[str, Any]
Tile = tuple[int, int]
Level = tuple[str, int]  # Plane and layer.


class Water(NamedTuple):
    documents: dict[str, Any]  # Only those that are new or have changed.
    report: Mapping[str, Any]


@lru_cache(maxsize=1)
def by_hand() -> Mapping[str, Any]:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def named(name: str, kind: str) -> str:
    """Return the name of a definition, picture or animation of water for a kind."""

    stem, dot, ending = name.partition(".")
    return f"{stem}_{kind}{dot}{ending}"


@lru_cache(maxsize=None)
def plain(name: str) -> str:
    """Return the name of a picture or animation of water without its kind."""

    kinds = "|".join(by_hand()["kinds"])
    return re.sub(rf"^((?:water|lake)[^.]*)_(?:{kinds})(?=\.|$)", r"\1", name)


def add(
    documents: Documents,
    table: Optional[Mapping[str, Any]] = None,
    is_whole_world: bool = True,
) -> Water:
    """Give all water its kind."""

    return _Waters(documents, table or by_hand(), is_whole_world).result()


def _around(tile: Tile, far: int = 1) -> Iterator[Tile]:
    x, y = tile
    for down in range(-far, far + 1):
        for right in range(-far, far + 1):
            if max(abs(right), abs(down)) == far:
                yield x + right, y + down


def _bodies(tiles: Iterable[Tile]) -> Iterator[set[Tile]]:
    """Yield the tiles that touch each other, also at a corner."""

    left = set(tiles)
    while left:
        first = left.pop()
        body, edge = {first}, [first]
        while edge:
            near = left.intersection(_around(edge.pop()))
            left -= near
            body |= near
            edge.extend(near)
        yield body


class _Waters:
    def __init__(self, documents: Documents, table: Mapping[str, Any], is_whole_world: bool):
        from .world import CHUNK, MAPS_FILE

        self.old, self.table, self.is_whole_world = documents, table, is_whole_world
        self.chunk, self.maps = CHUNK, documents[MAPS_FILE]["maps"]
        self.waters, self.shores = frozenset(table["waters"]), frozenset(table["shores"])
        self._check_names()
        self.tiles: dict[Level, set[Tile]] = defaultdict(set)
        self._read()
        self.kinds: dict[Level, dict[Tile, str]] = defaultdict(dict)  # Without lively water.
        self.count: Counter[str] = Counter()
        self.bodies: Counter[str] = Counter()
        self.places: dict[str, int] = {}
        self.lively_by_hand: set[Tile] = set()  # On the ground level of the main plane.
        self._sort()

    def _fields(self, name: str) -> Mapping[str, Any]:
        return self.old[f"defs/proto/{name}.jsonc"]["fields"]

    def _wrong(self, what: str) -> ConversionError:
        return ConversionError(f"{TABLE.name}: {what}")

    def _check_names(self) -> None:
        """Every definition of open water has to be in the table, and the table right."""

        kinds = {LIVELY, *self.table["kinds"]}
        listed = [self.table["below_ground"], self.table["smaller"], self.table["rivers"]["kind"]]
        listed += [
            place["kind"] for part in ("planes", "maps") for place in self.table[part].values()
        ]
        if not kinds.issuperset(listed):
            raise self._wrong(f"kinds that are not there: {sorted(set(listed) - kinds)}")
        found = {
            document["id"]
            for path, document in self.old.items()
            if path.startswith("defs/proto/")
            and document["fields"].get("layer") == "floor"
            and "water" in document["fields"].get("terrain", ())
        }
        shores = {
            document["id"]
            for path, document in self.old.items()
            if path.startswith("defs/proto/")
            and document["fields"].get("layer") == "mask"
            and re.fullmatch(r"water_\w+_m", document["id"])
        }
        new = (found - self.waters) | (shores - self.shores)
        if new:
            raise self._wrong(f"water without a line: {sorted(new)}")
        known = {
            document["id"] for path, document in self.old.items() if path.startswith("defs/proto/")
        }
        gone = (self.waters - found) | (self.shores - known)
        if gone and self.is_whole_world:
            raise self._wrong(f"no water, or no longer there: {sorted(gone)}")
        for name in (self.waters | self.shores) & known:
            for kind in self.table["kinds"]:
                if named(name, kind) in known:
                    raise self._wrong(f"{named(name, kind)} is there already")

    def _chunks(self) -> Iterator[tuple[str, Mapping[str, Any], Level, Tile]]:
        for path, document in self.old.items():
            if "/layers/" in path:
                left, top = (place * self.chunk for place in document["chunk"])
                yield path, document, (document["plane"], document["layer"]), (left, top)

    def _read(self) -> None:
        for _, document, level, (left, top) in self._chunks():
            floor = document["terrain"].get("floor")
            if floor and self.waters.intersection(floor["palette"].values()):
                self.tiles[level].update(
                    (left + x, top + y)
                    for (x, y), name in _cells(floor).items()
                    if name in self.waters
                )
            for thing in document["objects"]:
                if thing["proto"] in self.waters:
                    self.tiles[level].add((left + thing["at"][0], top + thing["at"][1]))

    def _sort(self) -> None:
        by_map = self._by_map()
        used_planes = set()
        for level, tiles in self.tiles.items():
            plane, layer = level
            for body in _bodies(tiles):
                own = {kind for place, kind in by_map.get(level, {}).items() if place in body}
                if len(own) > 1:
                    raise self._wrong(f"two maps want different kinds for one water: {plane}, {layer}")
                if own:
                    (kind,) = own
                elif plane in self.table["planes"]:
                    kind = self.table["planes"][plane]["kind"]
                    used_planes.add(plane)
                elif layer < 0:
                    kind = self.table["below_ground"]
                elif len(body) < self.table["sea_has_at_least"]:
                    kind = self.table["smaller"]
                else:
                    kind = LIVELY
                if kind != LIVELY:
                    self.kinds[level].update(dict.fromkeys(body, kind))
                elif own and level == (MAIN_PLANE, 0):
                    self.lively_by_hand |= body
        unused = self.table["planes"].keys() - used_planes
        if self.is_whole_world and unused:
            raise self._wrong(f"planes without water: {sorted(unused)}")
        self._rivers()
        for level, tiles in self.tiles.items():
            kinds = self.kinds[level]
            for kind in (LIVELY, *self.table["kinds"]):
                alike = {tile for tile in tiles if kinds.get(tile, LIVELY) == kind}
                self.count[kind] += len(alike)
                self.bodies[kind] += sum(1 for _ in _bodies(alike))

    def _by_map(self) -> dict[Level, dict[Tile, str]]:
        """Return the water on the maps that are named by hand. All that it touches counts."""

        records = {record["path"].strip("/"): record for record in self.maps}
        found: dict[Level, dict[Tile, str]] = defaultdict(dict)
        for path, place in self.table["maps"].items():
            record = records.get(path)
            if record is None:
                if self.is_whole_world:
                    raise self._wrong(f"there is no map {path}")
                continue
            (left, top), (width, height) = record["at"], record["size"]
            level = record["plane"], record["layer"]
            on_it = {
                (x, y) for x in range(left, left + width) for y in range(top, top + height)
            } & self.tiles[level]
            if not on_it:
                raise self._wrong(f"{path} has no water")
            found[level].update(dict.fromkeys(on_it, place["kind"]))
        return found

    def _rivers(self) -> None:
        rules, level = self.table["rivers"], (MAIN_PLANE, 0)
        wide = rules["narrower_than"]
        tiles, kinds = self.tiles.get(level, set()), self.kinds[level]
        for place in rules["places"]:
            (left, top), (right, bottom) = place["from"], place["to"]
            land = self._land(level, left - wide, top - wide, right + wide, bottom + wide)
            sums = _sums(land, left - wide, top - wide, right + wide, bottom + wide)
            broad = set()
            for y in range(top - wide + 1, bottom + 1):
                for x in range(left - wide + 1, right + 1):
                    # A square without any land. All of it is broad water.
                    if not (
                        sums[x + wide, y + wide] - sums[x, y + wide]
                        - sums[x + wide, y] + sums[x, y]
                    ):
                        broad.update((x + i, y + j) for i in range(wide) for j in range(wide))
            narrow = {
                (x, y)
                for y in range(top, bottom + 1)
                for x in range(left, right + 1)
                if (x, y) in tiles and (x, y) not in broad and (x, y) not in kinds
            }
            river = [body for body in _bodies(narrow) if len(body) >= rules["at_least"]]
            if not river:
                if self.is_whole_world:
                    raise self._wrong(f"there is no river at {place['name']}")
                continue
            for body in river:
                kinds.update(dict.fromkeys(body, rules["kind"]))
            self.places[place["name"]] = sum(map(len, river))
        if not self.places:
            return
        # A lake that only a river joined to the sea counts by its own size now.
        for body in _bodies(tiles - kinds.keys()):
            is_small = len(body) < self.table["sea_has_at_least"]
            if is_small and body.isdisjoint(self.lively_by_hand):
                kinds.update(dict.fromkeys(body, self.table["smaller"]))

    def _land(self, level: Level, left: int, top: int, right: int, bottom: int) -> set[Tile]:
        """Return the tiles of maps that are no water. What is on no map is open sea."""

        land: set[Tile] = set()
        for record in self.maps:
            if (record["plane"], record["layer"]) == level:
                (x, y), (width, height) = record["at"], record["size"]
                land.update(
                    (i, j)
                    for i in range(max(x, left), min(x + width - 1, right) + 1)
                    for j in range(max(y, top), min(y + height - 1, bottom) + 1)
                )
        return land - self.tiles[level]

    def _of_shore(self, level: Level, tile: Tile) -> Optional[str]:
        """Return the kind of the nearest water, or the usual one if there is none near."""

        tiles, kinds = self.tiles.get(level, set()), self.kinds[level]
        for far in range(3):
            near = Counter(kinds.get(one, LIVELY) for one in _around(tile, far) if one in tiles)
            if near:
                # If two are equal, the usual one, and then the first by name.
                return min(near, key=lambda kind: (-near[kind], kind != LIVELY, kind))
        return LIVELY

    def result(self) -> Water:
        from .world import _grid

        changed: dict[str, Any] = {}
        used: set[tuple[str, str]] = set()
        shores: Counter[str] = Counter()

        def renamed(name: str, kind: str) -> str:
            used.add((name, kind))
            return named(name, kind)

        for path, document, level, (left, top) in self._chunks():
            kinds = self.kinds[level]
            terrain, objects = document["terrain"], []
            floor = terrain.get("floor")
            if floor and self.waters.intersection(floor["palette"].values()):
                cells = _cells(floor)
                new = {
                    (x, y): renamed(name, kinds[left + x, top + y])
                    for (x, y), name in cells.items()
                    if name in self.waters and (left + x, top + y) in kinds
                }
                if new:
                    terrain = {**terrain, "floor": _grid({**cells, **new})}
            for thing in document["objects"]:
                name, tile = thing["proto"], (left + thing["at"][0], top + thing["at"][1])
                kind = LIVELY
                if name in self.waters:
                    kind = kinds.get(tile, LIVELY)
                elif name in self.shores:
                    kind = self._of_shore(level, tile)
                    shores[kind] += 1
                if kind != LIVELY:
                    if {"image", "animation"} & thing.get("fields", {}).keys():
                        raise self._wrong(f"{name} at {tile} of {level} has a picture of its own")
                    thing = {**thing, "proto": renamed(name, kind)}
                objects.append(thing)
            if terrain is not document["terrain"] or objects != document["objects"]:
                changed[path] = {**document, "terrain": terrain, "objects": objects}
        for name, kind in sorted(used):
            changed[f"defs/proto/{named(name, kind)}.jsonc"] = self._definition(name, kind)
        return Water(
            changed,
            {
                "tiles": {kind: self.count[kind] for kind in (LIVELY, *self.table["kinds"])},
                "waters": {kind: self.bodies[kind] for kind in (LIVELY, *self.table["kinds"])},
                "shores": {kind: shores[kind] for kind in (LIVELY, *self.table["kinds"])},
                "rivers": self.places,
                "definitions": sorted(named(name, kind) for name, kind in used),
            },
        )

    def _definition(self, name: str, kind: str) -> dict[str, Any]:
        """Return a definition that differs from its base only in what shows it."""

        base = self._fields(name)
        fields = {"layer": base["layer"], "base": name}
        fields.update({key: named(base[key], kind) for key in ("image", "animation") if key in base})
        return {
            "format": "tilewright.def/1", "type": "proto", "id": named(name, kind), "fields": fields
        }


def _sums(tiles: set[Tile], left: int, top: int, right: int, bottom: int) -> dict[Tile, int]:
    """Return for each corner how many of the tiles lie to the left of and above it."""

    sums = {(x, top): 0 for x in range(left, right + 2)}
    for y in range(top, bottom + 1):
        row = 0
        sums[left, y + 1] = 0
        for x in range(left, right + 1):
            row += (x, y) in tiles
            sums[x + 1, y + 1] = sums[x + 1, y] + row
    return sums
