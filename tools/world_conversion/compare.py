"""Read a written world back and compare it with the authored maps.

This uses the files and the documented format only, not the code that wrote
them, so that a mistake there shows up here.
"""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from typing import Any, Mapping

from . import ConversionError
from .source import ClassicMap, Prototype, Thing, Values


def _expected(thing: Thing, values: Values, layers: list[str]) -> tuple:
    fields = {k: v for k, v in thing.fields if k not in ("x", "y")}
    for field in ("layer", "sub_layer", "z"):
        fields.pop(field, None)
    if thing.message is not None:
        fields["msg"] = thing.message
    return (
        thing.name.lower(),
        layers[values.integer(thing, "layer")],
        values.integer(thing, "sub_layer"),
        values.integer(thing, "z"),
        tuple(sorted(fields.items())),
        tuple(_expected(child, values, layers) for child in thing.children),
    )


def _found(item: Mapping[str, Any], layers: Mapping[str, str]) -> tuple:
    return (
        item["proto"],
        item.get("layer", layers[item["proto"]]),
        item.get("sub_layer", 0),
        item.get("z", 0),
        tuple(sorted(item.get("fields", {}).get("classic", {}).items())),
        tuple(_found(child, layers) for child in item.get("inventory", ())),
    )


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _tiles(root: Path, layers: Mapping[str, str]) -> dict[tuple, list[tuple]]:
    tiles = defaultdict(list)
    for path in sorted(root.glob("planes/*/layers/*/*.jsonc")):
        chunk = _read(path)
        left, top = (32 * value for value in chunk["chunk"])
        key = chunk["plane"], chunk["layer"]
        added = {
            tuple(item["at"])
            for item in chunk["objects"]
            if "atrinik.org/seam" in item.get("custom", {})
        }
        floor = chunk["terrain"].get("floor", {"rows": ()})
        heights = chunk["terrain"].get("height", {}).get("rows")
        width = floor.get("cell_width", 1)
        for y, row in enumerate(floor["rows"]):
            for x in range(len(row) // width):
                cell = row[x * width : (x + 1) * width]
                if cell != "." * width and (x, y) not in added:
                    height = heights[y][x] if heights else 0
                    entry = (floor["palette"][cell], "floor", 0, height, (), ())
                    tiles[(*key, left + x, top + y)].append(entry)
        for item in chunk["objects"]:
            x, y = item["at"]
            if (x, y) not in added:
                tiles[(*key, left + x, top + y)].append(_found(item, layers))
    return tiles


def compare(
    root: Path,
    maps: Mapping[str, ClassicMap],
    prototypes: Mapping[str, Prototype],
) -> int:
    """Return the number of objects compared, or raise on any difference."""

    values = Values(prototypes)
    names = _read(root / "profile/profile.jsonc")["render_layers"]
    definitions = [_read(path) for path in root.glob("defs/proto/*.jsonc")]
    layers = {item["id"]: item["fields"]["layer"] for item in definitions}
    sources = {name.lower(): item for name, item in prototypes.items()}
    if set(layers) != set(sources):
        raise ConversionError("the definitions differ from the source")
    for item in definitions:
        source = sources[item["id"]]
        fields = dict(source.fields)
        if source.message is not None:
            fields["msg"] = source.message
        found = (
            item["fields"]["classic"],
            item["fields"].get("base"),
            item["fields"].get("part_of"),
            [_found(child, layers) for child in item["fields"].get("carries", ())],
        )
        if found != (
            fields,
            source.base and source.base.lower(),
            source.part_of and source.part_of.lower(),
            [_expected(child, values, names) for child in source.children],
        ):
            raise ConversionError(f"definition {item['id']} differs from its source")

    records = {item["path"][1:]: item for item in _read(root / "classic-maps.json")["maps"]}
    if set(records) != set(maps):
        raise ConversionError("the list of maps differs from the source")
    tiles = _tiles(root, layers)
    count = 0
    for path, item in maps.items():
        record = records[path]
        if record["header"] != item.header or record.get("message") != item.message:
            raise ConversionError(f"{path}: the map settings differ from the source")
        left, top = record["at"]
        expected = defaultdict(list)
        for thing in item.things:
            count += 1
            at = left + int(thing.get("x", "0")), top + int(thing.get("y", "0"))
            expected[at].append(_expected(thing, values, names))
        for (x, y), things in expected.items():
            # In order: what lies on top of what must not change.
            if tiles.pop((record["plane"], record["layer"], x, y), None) != things:
                raise ConversionError(f"{path}: tile {x - left},{y - top} differs")
    if tiles:
        raise ConversionError(f"the world has objects the maps lack: {min(tiles)}")
    return count
