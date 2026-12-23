"""Build the documents of the Tilewright world."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from typing import Any, Mapping, NamedTuple, Optional

from . import ConversionError
from .exits import Exits, Place
from .layout import Layout, arrange
from .source import FLOOR, ClassicMap, Prototype, Thing, Values


CHUNK = 32
LAYERS = ("sys", "floor", "mask", "item", "item2", "wall", "living", "effect")
IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9_.-]{0,127}")
MAPS_FILE = "classic-maps.json"
SEAM = "atrinik.org/seam"
SEAM_PROTOTYPE = "invis_exit"
# Values of an object that have a place of their own in the format.
PLACED_FIELDS = ("x", "y", "layer", "sub_layer", "z")

# Map settings that become zone properties. The rest stays in MAPS_FILE only.
ZONE_FIELDS = (
    "region", "bg_music", "difficulty", "darkness", "light", "weather",
    "sky_above", "no_harm", "no_summon", "no_magic", "no_save", "pvp",
    "height_diff", "fixed_login", "fixed_resettime", "reset_timeout", "swap_time",
)  # fmt: skip
OTHER_FIELDS = re.compile(
    r"name|width|height|enter_[xy]|celestial_schema"
    r"|(tile_path|celestial_boundary)_[0-9]{1,2}"
)
PALETTE_KEYS = [chr(code) for code in range(33, 127) if chr(code) not in '."\\']


class Finding(NamedTuple):
    """Something a person should look at before the switch."""

    kind: str
    map: str
    x: int
    y: int
    object: str


class World(NamedTuple):
    documents: Mapping[str, Any]  # By path below the world root.
    counts: Mapping[str, int]
    exits: Mapping[str, int]
    findings: tuple[Finding, ...]


def identifier(name: str) -> str:
    result = name.lower()
    if not IDENTIFIER.fullmatch(result):
        raise ConversionError(f"{name} cannot become an identifier")
    return result


def _classic(fields, message: Optional[str]) -> dict[str, Any]:
    """Keep fields under their Classic names; the next stage translates them."""

    kept = {name: value for name, value in fields if name not in PLACED_FIELDS}
    if message is not None:
        kept["msg"] = message
    return kept


def _grid(cells: Mapping[tuple[int, int], str]) -> dict[str, Any]:
    names = sorted(set(cells.values()))
    keys, width = PALETTE_KEYS, 1
    if len(names) > len(keys):
        keys, width = [a + b for a in PALETTE_KEYS for b in PALETTE_KEYS], 2
    key = dict(zip(names, keys))
    empty = "." * width
    rows = [
        "".join(key[cells[x, y]] if (x, y) in cells else empty for x in range(CHUNK))
        for y in range(CHUNK)
    ]
    grid: dict[str, Any] = {"palette": {key[name]: name for name in names}}
    if width > 1:
        grid["cell_width"] = width
    return {**grid, "rows": rows}


class _Chunk:
    def __init__(self) -> None:
        self.floor: dict[tuple[int, int], str] = {}
        self.height: dict[tuple[int, int], int] = {}
        self.zone: dict[tuple[int, int], str] = {}
        self.objects: list[dict[str, Any]] = []

    def document(self, plane: str, layer: int, cx: int, cy: int) -> dict[str, Any]:
        terrain: dict[str, Any] = {}
        if self.floor:
            terrain["floor"] = _grid(self.floor)
        if self.height:
            terrain["height"] = {
                "rows": [
                    [self.height.get((x, y), 0) for x in range(CHUNK)]
                    for y in range(CHUNK)
                ]
            }
        terrain["zone"] = _grid(self.zone)
        return {
            "format": "tilewright.chunk/1",
            "plane": plane,
            "layer": layer,
            "chunk": [cx, cy],
            "terrain": terrain,
            "objects": self.objects,
        }


class Builder:
    def __init__(
        self, maps: Mapping[str, ClassicMap], prototypes: Mapping[str, Prototype]
    ):
        self.maps = maps
        self.values = Values(prototypes)
        self.layout: Layout = arrange(maps)
        self.exits = Exits(maps, self.layout, self.values)
        self.chunks: dict[tuple, _Chunk] = defaultdict(_Chunk)
        self.zones: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
        self.names: dict[str, str] = {}  # The Classic name of each definition.
        self.layers: dict[str, str] = {}
        for name in prototypes:
            result = identifier(name)
            if result in self.names:
                raise ConversionError(f"{name} and {self.names[result]} share a name")
            self.names[result] = name
            thing = Thing(name, (), None, ())
            self.layers[result] = LAYERS[self.values.integer(thing, "layer")]
        self.exit_kinds: Counter[str] = Counter()
        self.counts: Counter[str] = Counter()
        self.findings: list[Finding] = []

    def build(self) -> World:
        records = [self._map(path) for path in sorted(self.maps)]
        for seam in self.layout.seams:
            self._seam(seam)
        planes = sorted(self.zones)
        documents: dict[str, Any] = {
            "world.jsonc": {
                "format": "tilewright.world/1",
                "profile": "profile/profile.jsonc",
                "planes": planes,
            },
            MAPS_FILE: {"maps": records},
            **_profile(),
        }
        for plane in planes:
            documents[f"planes/{plane}/plane.jsonc"] = {
                "format": "tilewright.plane/1",
                "id": plane,
                "kind": "shared",
                "chunk_size": CHUNK,
            }
            documents[f"planes/{plane}/zones.jsonc"] = {
                "format": "tilewright.zones/1",
                "zones": list(self.zones[plane].values()),
            }
        for (plane, layer, cx, cy), chunk in sorted(self.chunks.items()):
            path = f"planes/{plane}/layers/{layer}/{cx}_{cy}.jsonc"
            documents[path] = chunk.document(plane, layer, cx, cy)
        for name in sorted(self.names):
            documents[f"defs/proto/{name}.jsonc"] = self._definition(name)
        self.counts.update(
            maps=len(self.maps),
            planes=len(planes),
            zones=sum(map(len, self.zones.values())),
            chunks=len(self.chunks),
            definitions=len(self.names),
        )
        return World(
            documents,
            dict(sorted(self.counts.items())),
            dict(self.exit_kinds.most_common()),
            tuple(sorted(self.findings)),
        )

    def _at(self, place: Place) -> tuple[_Chunk, tuple[int, int]]:
        key = place.plane, place.layer, place.x // CHUNK, place.y // CHUNK
        return self.chunks[key], (place.x % CHUNK, place.y % CHUNK)

    def _map(self, path: str) -> dict[str, Any]:
        item = self.maps[path]
        left, top, layer = self.layout.positions[path]
        plane = self.layout.planes[path]
        width, height = item.size
        zone = self._zone(plane, item)
        for x in range(left, left + width):
            for y in range(top, top + height):
                chunk, tile = self._at(Place(plane, layer, x, y))
                chunk.zone[tile] = zone
        tiles: dict[tuple[int, int], list[Thing]] = defaultdict(list)
        for thing in item.things:
            x, y = int(thing.get("x", "0")), int(thing.get("y", "0"))
            if not (0 <= x < width and 0 <= y < height):
                raise ConversionError(f"{path}: {thing.name} lies outside the map")
            tiles[x, y].append(thing)
        for (x, y), things in tiles.items():
            ground, elevations = self.values.elevations(things)
            chunk, tile = self._at(Place(plane, layer, left + x, top + y))
            if ground:
                chunk.height[tile] = ground
            for index, (thing, elevation) in enumerate(zip(things, elevations)):
                self._thing(path, thing, elevation - ground, first=index == 0)
        record = {
            "path": "/" + path,
            "plane": plane,
            "layer": layer,
            "at": [left, top],
            "size": [width, height],
            "zone": zone,
            "header": dict(item.header),
        }
        if item.message is not None:
            record["message"] = item.message
        return record

    def _zone(self, plane: str, item: ClassicMap) -> str:
        for field in item.header:
            if field not in ZONE_FIELDS and not OTHER_FIELDS.fullmatch(field):
                raise ConversionError(f"{item.path}: unknown map setting {field}")
        zone: dict[str, Any] = {}
        if item.header.get("name"):
            zone["name"] = item.header["name"]
        zone["properties"] = {
            field: item.header[field] for field in ZONE_FIELDS if field in item.header
        }
        zones = self.zones[plane]
        for name, known in zones.items():
            if known == {"id": name, **zone}:
                return name
        stem = identifier(item.header.get("region", "no_region"))
        name, number = stem, 1
        while name in zones:
            number += 1
            name = f"{stem}.{number}"
        zones[name] = {"id": name, **zone}
        return name

    def _thing(self, path: str, thing: Thing, z: int, *, first: bool) -> None:
        chunk, tile = self._at(self.exits.place(path, thing))
        self.counts["objects"] += 1
        plain = (
            first
            and self.values.integer(thing, "layer") == FLOOR
            and self.values.integer(thing, "sub_layer") == 0
            and z == 0
            and not self.exits.is_exit(thing)
            and not thing.children
            and thing.message is None
            and all(name in PLACED_FIELDS for name, _ in thing.fields)
        )
        if plain:
            chunk.floor[tile] = self._prototype(thing.name)
            self.counts["objects stored as ground"] += 1
            return
        placed = {"at": list(tile), **self._object(thing, z)}
        if self.exits.is_exit(thing):
            found = self.exits.understand(path, thing)
            self.exit_kinds[found.kind] += 1
            if found.problem:
                self._find("exit: " + found.kind, path, thing, thing)
            if found.target:
                plane = self.layout.planes[path]
                placed["portal"] = _portal(plane, found.target)
        chunk.objects.append(placed)
        self._inside(path, thing, thing)

    def _inside(self, path: str, thing: Thing, top: Thing) -> None:
        for child in thing.children:
            self.counts["objects inside others"] += 1
            if self.exits.is_exit(child):
                self._find("exit: inside another object", path, child, top)
            self._inside(path, child, top)

    def _object(self, thing: Thing, z: Optional[int] = None) -> dict[str, Any]:
        if z is None:
            z = self.values.integer(thing, "z")
        result: dict[str, Any] = {"proto": self._prototype(thing.name)}
        layer = LAYERS[self.values.integer(thing, "layer")]
        if layer != self.layers[result["proto"]]:
            result["layer"] = layer
        for field, value in (
            ("sub_layer", self.values.integer(thing, "sub_layer")),
            ("z", z),
        ):
            if value:
                result[field] = value
        classic = _classic(thing.fields, thing.message)
        if classic:
            result["fields"] = {"classic": classic}
        if thing.children:
            result["inventory"] = [self._object(child) for child in thing.children]
        return result

    def _find(self, kind: str, path: str, thing: Thing, top: Thing) -> None:
        x, y = int(top.get("x", "0")), int(top.get("y", "0"))
        self.findings.append(Finding(kind, "/" + path, x, y, thing.name))

    def _prototype(self, name: str) -> str:
        self.values.prototype(name)
        return identifier(name)

    def _definition(self, name: str) -> dict[str, Any]:
        source = self.values.prototype(self.names[name])
        fields: dict[str, Any] = {"layer": self.layers[name]}
        for field, other in (("base", source.base), ("part_of", source.part_of)):
            if other:
                fields[field] = self._prototype(other)
        if source.settings:
            fields["artifact"] = dict(source.settings)
        if source.children:
            fields["carries"] = [self._object(child) for child in source.children]
        # Unlike an object's, a prototype's x, y and z have no other place.
        classic = dict(source.fields)
        if source.message is not None:
            classic["msg"] = source.message
        fields["classic"] = classic
        return {"format": "tilewright.def/1", "type": "proto", "id": name, "fields": fields}

    def _seam(self, seam) -> None:
        """Continue a looping map with a row of portals beyond its edge."""

        plane = self.layout.planes[seam.source]
        left, top, layer = self.layout.positions[seam.source]
        width, height = self.maps[seam.source].size
        dx = seam.expected[0] - self.layout.positions[seam.target][0]
        dy = seam.expected[1] - self.layout.positions[seam.target][1]
        ex, ey, _ = seam.expected
        ew, eh = self.maps[seam.target].size
        for x in range(max(left - 1, ex), min(left + width + 1, ex + ew)):
            for y in range(max(top - 1, ey), min(top + height + 1, ey + eh)):
                if self.layout.tiles.map_at(plane, layer, x, y):
                    raise ConversionError(f"{seam.source}: no room beyond the edge")
                target = Place(plane, layer, x - dx, y - dy)
                chunk, tile = self._at(Place(plane, layer, x, y))
                other, other_tile = self._at(target)
                chunk.zone[tile] = other.zone[other_tile]
                if other_tile in other.floor:
                    chunk.floor[tile] = other.floor[other_tile]
                if other_tile in other.height:
                    chunk.height[tile] = other.height[other_tile]
                chunk.objects.append(
                    {
                        "at": list(tile),
                        "proto": self._prototype(SEAM_PROTOTYPE),
                        "portal": _portal(plane, target),
                        "custom": {SEAM: True},
                    }
                )
                self.counts["portals added at looping edges"] += 1


def _portal(plane: str, target: Place) -> dict[str, Any]:
    portal: dict[str, Any] = {} if target.plane == plane else {"plane": target.plane}
    return {**portal, "layer": target.layer, "at": [target.x, target.y]}


def _profile() -> dict[str, Any]:
    def schema(fields: Mapping[str, Any]) -> dict[str, Any]:
        return {"format": "tilewright.schema/1", "fields": fields}

    text = {"type": "string"}
    layer = {"type": "string", "values": list(LAYERS), "required": True}
    classic = {"type": "json"}
    proto = {"type": "reference", "target": "proto"}
    return {
        "profile/profile.jsonc": {
            "format": "tilewright.profile/1",
            "id": "atrinik",
            "version": "0.1.0",
            "projection": {"kind": "isometric", "tile_width": 48, "tile_height": 24},
            "render_layers": list(LAYERS),
            "ground_layers": ["floor", "mask"],
            "definition_types": {"proto": {"schema": "schema/proto.jsonc"}},
            "object_fields": "schema/object.jsonc",
            "zone_properties": "schema/zone.jsonc",
            "layer_height": 50,
        },
        "profile/schema/proto.jsonc": schema(
            {
                "layer": layer,
                "base": proto,
                "part_of": proto,
                "artifact": classic,
                "carries": classic,
                "classic": classic,
            }
        ),
        "profile/schema/object.jsonc": schema({"classic": classic}),
        "profile/schema/zone.jsonc": schema({field: text for field in ZONE_FIELDS}),
    }


def write(world: World, root: Path) -> None:
    for relative, document in world.documents.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_text(document), encoding="utf-8", newline="\n")


def _text(document: Mapping[str, Any]) -> str:
    """Write one object, map or terrain row per line, so changes read well."""

    def compact(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))

    def lines(value: Any, indent: str, depth: int) -> str:
        inner = indent + "  "
        if depth and value and isinstance(value, dict):
            body = [
                f"{inner}{compact(key)}: {lines(item, inner, depth - 1)}"
                for key, item in value.items()
            ]
            return "{\n" + ",\n".join(body) + f"\n{indent}}}"
        if depth and value and isinstance(value, list):
            body = [inner + compact(item) for item in value]
            return "[\n" + ",\n".join(body) + f"\n{indent}]"
        return compact(value)

    return lines(document, "", 4 if "terrain" in document else 2) + "\n"
