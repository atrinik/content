"""Read a written world back and compare it with the authored maps.

This works from the files and the documented format, so that a mistake in the
code that placed or wrote something shows up here. It shares the reading of the
source with that code, including Values.elevations, which has its own unit test.
"""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import posixpath
from typing import Any, Iterable, Mapping, NamedTuple, Optional

from . import ConversionError
from .layout import LOOP, OFFSETS, filename_coordinates
from .source import ClassicMap, Prototype, Thing, Values


EXIT_TYPE = 66
UP, DOWN = 9, 10
# Directions 1 to 8, clockwise from north.
STEPS = ([0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1])


class _Entry(NamedTuple):
    content: tuple
    elevation: int
    portal: Optional[Mapping[str, Any]]


class _World(NamedTuple):
    tiles: dict[tuple, list[_Entry]]
    heights: dict[tuple, int]
    zones: dict[tuple, Mapping[str, Any]]
    seams: list[tuple[tuple, Mapping[str, Any]]]


def _expected(thing: Thing, values: Values, layers: list[str], inside: bool) -> tuple:
    fields = {k: v for k, v in thing.fields if k not in ("x", "y")}
    for field in ("layer", "sub_layer", "z"):
        fields.pop(field, None)
    if thing.message is not None:
        fields["msg"] = thing.message
    return (
        thing.name.lower(),
        layers[values.integer(thing, "layer")],
        values.integer(thing, "sub_layer"),
        values.integer(thing, "z") if inside else None,
        tuple(sorted(fields.items())),
        tuple(_expected(child, values, layers, True) for child in thing.children),
    )


def _found(item: Mapping[str, Any], layers: Mapping[str, str], inside: bool) -> tuple:
    return (
        item["proto"],
        item.get("layer", layers[item["proto"]]),
        item.get("sub_layer", 0),
        item.get("z", 0) if inside else None,
        tuple(sorted(item.get("fields", {}).get("classic", {}).items())),
        tuple(_found(child, layers, True) for child in item.get("inventory", ())),
    )


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _cells(grid: Mapping[str, Any]) -> Iterable[tuple[int, int, str]]:
    width = grid.get("cell_width", 1)
    for y, row in enumerate(grid["rows"]):
        for x in range(len(row) // width):
            cell = row[x * width : (x + 1) * width]
            if cell != "." * width:
                yield x, y, grid["palette"][cell]


def _load(root: Path, layers: Mapping[str, str]) -> _World:
    world = _World(defaultdict(list), {}, {}, [])
    zones = {
        path.parent.name: {zone["id"]: zone for zone in _read(path)["zones"]}
        for path in root.glob("planes/*/zones.jsonc")
    }
    for path in sorted(root.glob("planes/*/layers/*/*.jsonc")):
        chunk = _read(path)
        plane, layer, terrain = chunk["plane"], chunk["layer"], chunk["terrain"]
        left, top = (32 * value for value in chunk["chunk"])
        added = {
            tuple(item["at"])
            for item in chunk["objects"]
            if "atrinik.org/seam" in item.get("custom", {})
        }
        heights = terrain.get("height", {}).get("rows") or [[0] * 32] * 32
        for x, y, name in _cells(terrain["zone"]):
            if (x, y) not in added:
                at = plane, layer, left + x, top + y
                world.zones[at] = zones[plane][name]
                world.heights[at] = heights[y][x]
        for x, y, name in _cells(terrain.get("floor", {"rows": ()})):
            if (x, y) not in added:
                content = (name, "floor", 0, None, (), ())
                world.tiles[plane, layer, left + x, top + y].append(
                    _Entry(content, heights[y][x], None)
                )
        for item in chunk["objects"]:
            x, y = item["at"]
            if (x, y) in added:
                place = plane, layer, left + x, top + y
                world.seams.append((place, item["portal"]))
            else:
                world.tiles[plane, layer, left + x, top + y].append(
                    _Entry(
                        _found(item, layers, False),
                        heights[y][x] + item.get("z", 0),
                        item.get("portal"),
                    )
                )
    return world


def _definitions(root, prototypes, values, names, layers, definitions) -> None:
    sources = {name.lower(): item for name, item in prototypes.items()}
    if set(layers) != set(sources):
        raise ConversionError("the definitions differ from the source")
    for item in definitions:
        source, fields = sources[item["id"]], item["fields"]
        classic = dict(source.fields)
        if source.message is not None:
            classic["msg"] = source.message
        expected = (
            classic,
            source.base and source.base.lower(),
            source.part_of and source.part_of.lower(),
            source.settings,
            [_expected(child, values, names, True) for child in source.children],
        )
        found = (
            fields["classic"],
            fields.get("base"),
            fields.get("part_of"),
            fields.get("artifact", {}),
            [_found(child, layers, True) for child in fields.get("carries", ())],
        )
        if found != expected:
            raise ConversionError(f"definition {item['id']} differs from its source")


def _positions(records: Mapping[str, Any]) -> None:
    """Every neighbour, written or by number, lies next to its map.

    The loop is the exception.
    """

    for path, record in records.items():
        named = filename_coordinates(path)
        for slot, offset in enumerate(OFFSETS, 1):
            target = record["header"].get(f"tile_path_{slot}")
            if not target and named:
                x, y, z = (at + step for at, step in zip(named[1], offset))
                target = f"/{named[0]}_{x}_{y}" + (f"_{z}" if z else "")
                if target[1:] not in records:
                    continue
            if not target:
                continue
            target = posixpath.normpath(
                posixpath.join("/" + posixpath.dirname(path), target)
            )
            other = records[target.lstrip("/")]
            expected = [
                at + (own if step > 0 else -size if step < 0 else 0)
                for at, own, size, step in zip(
                    record["at"], record["size"], other["size"], offset
                )
            ]
            same = (
                other["plane"] == record["plane"]
                and other["layer"] == record["layer"] + offset[2]
                and other["at"] == expected
            )
            if not same and not {path, other["path"][1:]} <= LOOP:
                raise ConversionError(f"{path}: {target} is not placed next to it")


def _zone(path: str, record: Mapping[str, Any], world: _World, properties) -> None:
    header = record["header"]
    expected = {key: value for key, value in header.items() if key in properties}
    left, top = record["at"]
    for x in range(left, left + record["size"][0]):
        for y in range(top, top + record["size"][1]):
            zone = world.zones.get((record["plane"], record["layer"], x, y), {})
            found = zone.get("name", ""), zone.get("properties")
            if found != (header.get("name", ""), expected):
                raise ConversionError(f"{path}: the zone differs from the settings")


def _seams(records: Mapping[str, Any], world: _World) -> None:
    """Beyond each end of the loop, a portal leads to its other end."""

    expected = {}
    loop = [record for path, record in records.items() if path in LOOP]
    if loop:
        plane, layer = loop[0]["plane"], loop[0]["layer"]
        first = min(record["at"][0] for record in loop)
        last = max(record["at"][0] + record["size"][0] for record in loop) - 1
        top, height = loop[0]["at"][1], loop[0]["size"][1]
        for y in range(top, top + height):
            for beyond, target in ((first - 1, last), (last + 1, first)):
                portal = {"layer": layer, "at": [target, y]}
                expected[plane, layer, beyond, y] = portal
    if len(world.seams) != len(expected) or dict(world.seams) != expected:
        raise ConversionError("the portals beyond the ends of the loop are wrong")


def _portal(path, thing, portal, records, values) -> bool:
    """Check a portal against what the exit says."""

    record = records[path]
    number = values.integer
    here = [int(thing.get(axis, "0")) + at for axis, at in zip("xy", record["at"])]
    at, layer = portal["at"], portal["layer"]
    plane = portal.get("plane", record["plane"])
    near = max(abs(at[0] - here[0]), abs(at[1] - here[1]))
    x, y = number(thing, "hp"), number(thing, "sp")
    written = (values.get(thing, "slaying") or "").strip()
    target = record
    if written:
        joined = posixpath.join("/" + posixpath.dirname(path), written)
        target = records[posixpath.normpath(joined).lstrip("/")]
        if (x, y) == (-1, -1):
            x, y = (int(target["header"].get(f"enter_{axis}", 0)) for axis in "xy")
    elif plane != record["plane"]:
        return False
    elif layer != record["layer"]:
        step = {UP: 1, DOWN: -1}.get(number(thing, "last_heal"))
        move = [0, 0]
        if number(thing, "xrays"):
            move = STEPS[number(thing, "direction") - 1]
            if step == 1:
                move = [-value for value in move]
        moved = [new - old for new, old in zip(at, here)]
        return layer - record["layer"] == step and moved == move
    elif -1 in (x, y):
        return bool(number(thing, "sub_type")) and 0 < near <= 5
    place = target["plane"], target["layer"], [target["at"][0] + x, target["at"][1] + y]
    return place == (plane, layer, at)


def compare(
    root: Path,
    maps: Mapping[str, ClassicMap],
    prototypes: Mapping[str, Prototype],
    findings: Iterable[tuple] = (),
) -> int:
    """Return the number of objects compared, or raise on any difference.

    An exit without a portal must be among the findings, which are tuples of
    a kind, a map path, x, y and an object name.
    """

    values = Values(prototypes)
    names = _read(root / "profile/profile.jsonc")["render_layers"]
    properties = _read(root / "profile/schema/zone.jsonc")["fields"]
    definitions = [_read(path) for path in root.glob("defs/proto/*.jsonc")]
    layers = {item["id"]: item["fields"]["layer"] for item in definitions}
    _definitions(root, prototypes, values, names, layers, definitions)
    listed = {tuple(finding[1:]) for finding in findings}

    records = {item["path"][1:]: item for item in _read(root / "classic-maps.json")["maps"]}
    if set(records) != set(maps):
        raise ConversionError("the list of maps differs from the source")
    _positions(records)
    world = _load(root, layers)
    _seams(records, world)
    count = 0
    for path, item in maps.items():
        record = records[path]
        if record["header"] != item.header or record.get("message") != item.message:
            raise ConversionError(f"{path}: the map settings differ from the source")
        _zone(path, record, world, properties)
        left, top = record["at"]
        expected = defaultdict(list)
        for thing in item.things:
            count += 1
            expected[int(thing.get("x", "0")), int(thing.get("y", "0"))].append(thing)
        for (x, y), things in expected.items():
            place = record["plane"], record["layer"], left + x, top + y
            found = world.tiles.pop(place, [])
            ground, elevations = values.elevations(things)
            # In order: what lies on top of what must not change.
            if [(entry.content, entry.elevation) for entry in found] != [
                (_expected(thing, values, names, False), elevation)
                for thing, elevation in zip(things, elevations)
            ] or world.heights[place] != ground:
                raise ConversionError(f"{path}: tile {x},{y} differs")
            for thing, entry in zip(things, found):
                if entry.portal:
                    good = _portal(path, thing, entry.portal, records, values)
                else:
                    good = (
                        values.integer(thing, "type") != EXIT_TYPE
                        or ("/" + path, x, y, thing.name) in listed
                    )
                if not good:
                    raise ConversionError(f"{path}: exit at {x},{y} leads elsewhere")
    if world.tiles:
        raise ConversionError(f"the world has objects the maps lack: {min(world.tiles)}")
    return count
