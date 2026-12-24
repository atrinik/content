"""Read a written world back and compare it with the authored maps.

This works from the files and the documented format, so that a mistake in the
code that placed or wrote something shows up here. It shares the reading of the
source with that code, including Values.elevations, which has its own unit test,
and the table of names with its rules for which field counts.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal
import json
from pathlib import Path
import posixpath
from typing import Any, Iterable, Mapping, NamedTuple, Optional, Sequence

from . import ConversionError
from .layout import LOOP, OFFSETS, filename_coordinates
from .names import Entry, Names, companion, companion_applies, names
from .source import (
    INTO_SOLID,
    ClassicMap,
    Faction,
    Material,
    Prototype,
    Source,
    Thing,
    TreasureList,
    Values,
)


EXIT_TYPE = 66
UP, DOWN = 9, 10
# Directions 1 to 8, clockwise from north.
STEPS = ([0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1])


class _Entry(NamedTuple):
    item: Mapping[str, Any]
    elevation: int
    portal: Optional[Mapping[str, Any]]


class _World(NamedTuple):
    tiles: dict[tuple, list[_Entry]]
    heights: dict[tuple, int]
    zones: dict[tuple, Mapping[str, Any]]
    seams: list[tuple[tuple, Mapping[str, Any]]]


Flat = Mapping[str, Any]
PLACED = ("x", "y", "layer", "sub_layer", "z")
OBJECT_KEYS = set("at proto layer sub_layer z fields inventory portal".split())


def _flat(fields: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    """Write nested fields as one level of names with dots."""

    result: dict[str, Any] = {}
    for key, value in fields.items():
        if isinstance(value, dict):
            result.update(_flat(value, f"{prefix}{key}."))
        else:
            result[prefix + key] = value
    return result


class _Fields:
    """Turns clear names back into Classic's fields, and compares the two."""

    def __init__(self, values: Values, table: Names, layers: list[str]):
        self.values = values
        self.table = table
        self.layers = layers
        self.material_numbers: dict[str, str] = {}
        self.definitions: dict[str, Flat] = {}  # With what they inherit.
        self.left_out: Counter[tuple[str, str, str]] = Counter()
        self._good: set[tuple] = set()

    def materials(self, definitions, materials: Mapping[str, Material]) -> None:
        numbers = {tuple(item): number for number, item in materials.items()}
        for item in definitions:
            fields = item["fields"]
            known = fields.get("name"), fields["quality_percent"], fields["made_of"]
            if known not in numbers:
                raise ConversionError(f"material {item['id']} is not in the source")
            self.material_numbers[item["id"]] = numbers.pop(known)
        if numbers:
            raise ConversionError(f"the world lacks materials: {sorted(numbers)}")

    def check(self, thing: Thing, own: Flat, inherited: Flat, source: Thing) -> None:
        """Compare an object, or a definition whose own fields `source` holds."""

        key = thing.name, source.fields, source.message, repr(own)
        if key not in self._good:
            self._check(thing, own, inherited)
            self._good.add(key)
        kind = self.table.kind(self.values.get(thing, "type"))
        for field, value in source.fields:
            if field not in PLACED and field != "type":
                if "unused" in self._entry(thing, field, kind):
                    self.left_out[kind, field, value] += 1

    def _entry(self, thing: Thing, field: str, kind: str) -> Entry:
        return self.table.entry(field, kind, lambda other: self.values.get(thing, other))

    def _check(self, thing: Thing, own: Flat, inherited: Flat) -> None:
        classic = self.values.fields(thing)
        found = {**inherited, **own}
        kind = self.table.kind(classic.pop("type", None))
        message = self.values.message(thing)
        if message is not None:
            classic["msg"] = message
        if found.get("kind") != kind:
            raise ConversionError(f"{thing.name}: the kind is not {kind}")
        explained = {"kind"}
        for field, value in classic.items():
            if field in PLACED:
                continue
            entry = self._entry(thing, field, kind)
            if "unused" in entry:
                continue
            name = entry["name"]
            explained.add(name)
            settled = self.table.settled(entry, value, classic.get)
            if settled is None:
                continue
            authored, value = value, settled
            good = self.same(entry, value, found.get(name))
            other = companion(entry)
            if other:
                explained.add(other)
                applies = companion_applies(entry, authored)
                good = good and found.get(other, False) == applies
            if not good:
                raise ConversionError(
                    f"{thing.name}: {field} {value} became {name} {found.get(name)}"
                )
        for entry, rivals in self.table.without_neutral_zero(kind):
            if not classic.keys() & rivals:
                explained.add(entry["name"])
                if not self.same(entry, "0", found.get(entry["name"])):
                    raise ConversionError(f"{thing.name}: {entry['name']} is missing")
        for name in found.keys() - explained:
            # A definition can say more than its object, if that is of another kind.
            if name == "layer" and name not in own:
                continue
            if name in own:
                good = own[name] is False and inherited.get(name) is True
            else:
                good = found[name] is False or not self.table.usable(name, kind)
            if not good:
                raise ConversionError(f"{thing.name}: {name} comes from nowhere")

    def same(self, entry: Entry, value: str, found: Any) -> bool:
        """Whether a translated value still says what Classic's value says."""

        convert = entry["convert"]
        if found is None:
            return value == entry.get("none")
        if convert == "text":
            return found == value
        if convert in ("definition", "treasure_list", "faction"):
            return found == value.lower()
        if convert == "percent":
            return value == f"{found}%"
        if convert == "flag":
            if entry.get("on") in ("yes", "true"):
                return found is True and value == entry["on"]
            return found is (Decimal(value) == Decimal(entry.get("on", "1")))
        if convert == "rate":
            return Decimal(str(found)) / 8 == abs(Decimal(value))
        if convert == "enum":
            return entry["values"].get(str(int(value))) == found
        if convert == "kind":
            return self.table.kinds.get(value) == found
        if convert == "material":
            return self.material_numbers[found] == value
        if convert == "spell":
            return self.table.spells.index(found) == int(value)
        if convert == "skill":
            return self.table.skills.index(found) + entry.get("first", 0) == int(value)
        if convert == "bits":
            bits = {word: int(bit) for bit, word in entry["values"].items()}
            total = sum(bits[word] for word in found)
            everything = len(found) == len(bits) and value in ("32767", "65535")
            return everything or total == int(value)
        return Decimal(str(found)) / Decimal(entry.get("times", "1")) == Decimal(value)

    def check_listed(
        self, kind: str, classic: Mapping[str, str], found: Mapping[str, Any], where: str
    ) -> None:
        """Compare a treasure entry, or a part of a faction."""

        expected = {}
        for field, entry in self.table.list_entries(kind).items():
            value = classic.get(field)
            if value is None and entry.get("unless") not in classic:
                value = entry.get("default")
            elif value is not None and "unused" in entry:
                self.left_out[kind, field, value] += 1
                continue
            if value is not None:
                expected[entry["name"]] = entry, value
        if found.keys() != expected.keys():
            raise ConversionError(f"{where}: a {kind} has other settings: {found}")
        for name, (entry, value) in expected.items():
            if not self.same(entry, value, found[name]):
                raise ConversionError(f"{where}: {value} became {name} {found[name]}")

    def same_object(self, thing: Thing, item: Mapping[str, Any], inside: bool) -> bool:
        """Compare everything but the place of an object on a tile."""

        number = self.values.integer
        proto = item["proto"]
        inventory = item.get("inventory", ())
        definition = self.definitions.get(proto, {})
        if not item.keys() <= OBJECT_KEYS:
            return False
        if (
            proto != thing.name.lower()
            or item.get("layer", definition.get("layer"))
            != self.layers[number(thing, "layer")]
            or item.get("sub_layer", 0) != number(thing, "sub_layer")
            or inside
            and item.get("z", 0) != number(thing, "z")
            or len(inventory) != len(thing.children)
        ):
            return False
        self.check(thing, _flat(item.get("fields", {})), definition, thing)
        return all(
            self.same_object(child, found, True)
            for child, found in zip(thing.children, inventory)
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


def _load(root: Path) -> _World:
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
                world.tiles[plane, layer, left + x, top + y].append(
                    _Entry({"proto": name, "layer": "floor"}, heights[y][x], None)
                )
        for item in chunk["objects"]:
            x, y = item["at"]
            if (x, y) in added:
                place = plane, layer, left + x, top + y
                world.seams.append((place, item["portal"]))
            else:
                world.tiles[plane, layer, left + x, top + y].append(
                    _Entry(
                        item,
                        heights[y][x] + item.get("z", 0),
                        item.get("portal"),
                    )
                )
    return world


def _artifact(settings: Mapping[str, str]) -> dict[str, Any]:
    """Return what an artifact's settings should have become."""

    words = [word.strip().lower() for word in settings["Allowed"].split(",")]
    result: dict[str, Any] = {"weight": int(settings.get("chance", "0"))}
    if words == ["none"]:
        result["is_random"] = False
    elif words != ["all"] and "all" in words:
        result["never_on"] = [word[1:] for word in words if word != "all"]
    elif words != ["all"]:
        result["only_on"] = words
    for old, new, change in (
        ("affinity", "treasure_style", str),
        ("difficulty", "minimum_level", int),
        ("copy_artifact", "replaces_item", lambda word: word in ("true", "yes")),
    ):
        if old in settings:
            result[new] = change(settings[old])
    return result


def _definitions(
    prototypes: Mapping[str, Prototype], fields: _Fields, items: Mapping[str, Any]
) -> None:
    if set(items) != {name.lower() for name in prototypes}:
        raise ConversionError("the definitions differ from the source")
    special = ("base", "part_of", "part_at", "artifact", "carries")

    def add(name: str) -> None:
        source, item = prototypes[name], items[name.lower()]
        if name.lower() in fields.definitions:
            return
        inherited: Flat = {}
        if source.base:
            add(source.base)
            inherited = fields.definitions[source.base.lower()]
        place = source.fields
        expected = {
            "base": source.base and source.base.lower(),
            "part_of": source.part_of and source.part_of.lower(),
            "part_at": [int(place.get(axis, "0")) for axis in "xy"]
            if source.part_of
            else None,
            "artifact": _artifact(source.settings) if source.settings else None,
        }
        thing = Thing(name, (), None, ())
        layer = fields.layers[fields.values.integer(thing, "layer")]
        carries = item.get("carries", [])
        own = _flat({key: item[key] for key in item if key not in special})
        good = (
            all(item.get(key) == value for key, value in expected.items())
            and own.pop("layer") == layer
            and own.pop("sub_layer", 0) == int(place.get("sub_layer", "0"))
            and own.pop("elevation", 0) == int(place.get("z", "0"))
            and len(carries) == len(source.children)
        )
        if not good:
            raise ConversionError(f"definition {name} differs from its source")
        source_thing = Thing(name, tuple(place.items()), source.message, ())
        fields.check(thing, own, inherited, source_thing)
        fields.definitions[name.lower()] = {**inherited, **own, "layer": layer}

    for name in prototypes:
        add(name)
    for name, source in prototypes.items():
        for child, found in zip(source.children, items[name.lower()].get("carries", ())):
            if not fields.same_object(child, found, True):
                raise ConversionError(f"definition {name}: {child.name} differs")


def _definitions_of(kind: str, source: Mapping[str, Any], root: Path) -> dict[str, Any]:
    items = [_read(path) for path in root.glob(f"defs/{kind}/*.jsonc")]
    found = {item["id"]: item["fields"] for item in items}
    good = all(item["type"] == kind for item in items)
    if not good or found.keys() != {name.lower() for name in source}:
        raise ConversionError(f"another number of {kind} than in the source")
    return found


def _treasures(source: Mapping[str, TreasureList], fields: _Fields, root: Path) -> None:
    documents = _definitions_of("treasure_list", source, root)

    def check(name: str, one: bool, entries, found, style, artifacts) -> None:
        if len(entries) != len(found):
            raise ConversionError(f"{name}: another number of entries")
        for entry, item in zip(entries, found):
            classic = dict(entry.settings)
            if not one:
                # Classic passes both on, along the list and into its branches.
                style = classic.get("affinity", style)
                artifacts = classic.get("artifact_chance", artifacts)
                if style is not None:
                    classic["affinity"] = style
                if artifacts is not None:
                    classic["artifact_chance"] = artifacts
            what = "item" if "arch" in classic else "list"
            if classic.get("list") == "NONE":
                del classic["list"]
                classic["list NONE"] = "1"
            rest = {k: v for k, v in item.items() if k not in ("then", "otherwise")}
            kind = f"picked {what}" if one else f"tried {what}"
            fields.check_listed(kind, classic, rest, name)
            for branch, key in ((entry.yes, "then"), (entry.no, "otherwise")):
                check(name, one, branch, item.get(key, ()), style, artifacts)

    for name, item in source.items():
        found = documents[name.lower()]
        if (
            not {"entries"} <= found.keys() <= {"picks_one", "entries"}
            or found.get("picks_one", False) is not item.picks_one
        ):
            raise ConversionError(f"treasure list {name} differs from its source")
        check(name, item.picks_one, item.entries, found["entries"], None, None)


def _factions(source: Mapping[str, Faction], fields: _Fields, root: Path) -> None:
    documents = _definitions_of("faction", source, root)
    for name, item in source.items():
        found = dict(documents[name.lower()])
        parents, enemies = found.pop("parents", []), found.pop("enemies", [])
        if len(parents) != len(item.parents) or enemies != [
            enemy.lower() for enemy in item.enemies
        ]:
            raise ConversionError(f"faction {name} has other parents or enemies")
        fields.check_listed("faction", item.settings, found, name)
        for classic, parent in zip(item.parents, parents):
            fields.check_listed("parent", classic, parent, name)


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


def _zone(
    path: str, record: Mapping[str, Any], world: _World, fields: _Fields
) -> None:
    header = record["header"]
    settings = [item for item in fields.table.map_settings if item["classic"] in header]
    left, top = record["at"]
    for x in range(left, left + record["size"][0]):
        for y in range(top, top + record["size"][1]):
            zone = world.zones.get((record["plane"], record["layer"], x, y), {})
            found = zone.get("properties", {})
            if (
                zone.get("name", "") != header.get("name", "")
                or found.keys() != {item["name"] for item in settings}
                or not all(
                    fields.same(item, header[item["classic"]], found[item["name"]])
                    for item in settings
                )
            ):
                raise ConversionError(f"{path}: the zone differs from the settings")


def _seams(maps, values, records: Mapping[str, Any], world: _World) -> None:
    """Beyond each end of the loop, a portal leads to its other end.

    There is none where the other end is solid.
    """

    expected = {}
    loop = [record for path, record in records.items() if path in LOOP]
    things = defaultdict(list)
    for record in loop:
        left, top = record["at"]
        for thing in maps[record["path"][1:]].things:
            things[left + int(thing.get("x", "0")), top + int(thing.get("y", "0"))].append(
                thing
            )
    if loop:
        plane, layer = loop[0]["plane"], loop[0]["layer"]
        first = min(record["at"][0] for record in loop)
        last = max(record["at"][0] + record["size"][0] for record in loop) - 1
        top, height = loop[0]["at"][1], loop[0]["size"][1]
        for y in range(top, top + height):
            for beyond, target in ((first - 1, last), (last + 1, first)):
                if values.is_solid(things[target, y]):
                    continue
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


def _left_out(prototypes, fields: _Fields, listed) -> None:
    expected = fields.left_out
    for name, source in prototypes.items():
        for axis in "xy":
            if axis in source.fields and not source.part_of:
                number = fields.values.get(Thing(name, (), None, ()), "type")
                kind = fields.table.kind(number)
                expected[kind, axis, source.fields[axis]] += 1
    found: Counter[tuple] = Counter()
    for (kind, field, value, _), places in listed.items():
        found[kind, field, value] += len(places)
    if found != expected:
        raise ConversionError("the list of settings left out is wrong")


def compare(
    root: Path,
    source: Source,
    findings: Iterable[tuple] = (),
    left_out: Mapping[tuple, Sequence[str]] = {},
) -> int:
    """Return the number of objects compared, or raise on any difference.

    An exit without a portal must be among the findings, which are tuples of
    a kind, a map path, x, y and an object name. A setting nothing uses must be in
    `left_out`, by kind, field, value and reason, once for every place.
    """

    maps, prototypes = source.maps, source.prototypes
    values = Values(prototypes)
    layers = _read(root / "profile/profile.jsonc")["render_layers"]
    fields = _Fields(values, names(), layers)
    fields.materials(
        [_read(path) for path in root.glob("defs/material/*.jsonc")], source.materials
    )
    definitions = [_read(path) for path in root.glob("defs/proto/*.jsonc")]
    _definitions(prototypes, fields, {item["id"]: item["fields"] for item in definitions})
    _treasures(source.treasures, fields, root)
    _factions(source.factions, fields, root)
    # An exit into something solid has a portal all the same.
    listed = {tuple(finding[1:]) for finding in findings if finding[0] != INTO_SOLID}

    records = {item["path"][1:]: item for item in _read(root / "classic-maps.json")["maps"]}
    if set(records) != set(maps):
        raise ConversionError("the list of maps differs from the source")
    _positions(records)
    world = _load(root)
    _seams(maps, values, records, world)
    count = 0
    for path, item in maps.items():
        record = records[path]
        if record["header"] != item.header or record.get("message") != item.message:
            raise ConversionError(f"{path}: the map settings differ from the source")
        _zone(path, record, world, fields)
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
            if (
                [entry.elevation for entry in found] != elevations
                or world.heights[place] != ground
                or not all(
                    fields.same_object(thing, entry.item, False)
                    for thing, entry in zip(things, found)
                )
            ):
                raise ConversionError(f"{path}: tile {x},{y} differs")
            for thing, entry in zip(things, found):
                is_exit = values.integer(thing, "type") == EXIT_TYPE
                if entry.portal:
                    good = is_exit and _portal(path, thing, entry.portal, records, values)
                else:
                    good = (
                        not is_exit
                        or ("/" + path, x, y, thing.name) in listed
                    )
                if not good:
                    raise ConversionError(f"{path}: exit at {x},{y} leads elsewhere")
    if world.tiles:
        raise ConversionError(f"the world has objects the maps lack: {min(world.tiles)}")
    _left_out(prototypes, fields, left_out)
    return count
