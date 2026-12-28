"""Build the documents of the Tilewright world."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from typing import Any, Mapping, NamedTuple, Optional

from . import ConversionError, ages, choices, weather
from .choices import LOOK_CHOICES
from .dialogue import Dialogues, Places, TalkFinding, find_uses, schemas
from .dyes import refuse_special_pots
from .exits import Exits, Place
from .interfaces import speaker_id
from .layout import Layout, arrange
from .looks import ITEM_LOOKS, Looks, look_schema
from .names import Names, names
from .rules import LEVELS, level_schema, rules
from .source import FLOOR, INTO_SOLID, LAYERS, ClassicMap, Material, Source, Thing, Values
from .trade import Shops, TradeFinding, Trades, table, trade_schema, traders, without_goods
from .translate import PLACED_FIELDS, LeftOut, Translator
from .treasure import depth, faction, faction_schema, treasure_list, treasure_schema
from .triggers import Script, Triggers


CHUNK = 32
IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9_.-]{0,127}")
MAPS_FILE = "classic-maps.json"
SEAM = "atrinik.org/seam"
SEAM_PROTOTYPE = "invis_exit"
UNKNOWN = "nobody has decided this yet"
NO_PLACE = "a definition has no place of its own"
# Map settings with no place in a zone: MAPS_FILE keeps them.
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


class Items(NamedTuple):
    """In which group each item is, by definition, and what is not in one."""

    groups: Mapping[str, list[str]]
    # An object can be of another kind than its definition: definition, group, places.
    other_groups: list[Mapping[str, Any]]
    without_group: list[Mapping[str, Any]]  # Kind, reason, definitions and places.
    bags: Mapping[str, Mapping[str, Any]]
    not_bags: Mapping[str, str]  # Containers one can carry, and why they are no bags.


class World(NamedTuple):
    documents: Mapping[str, Any]  # By path below the world root.
    counts: Mapping[str, int]
    exits: Mapping[str, int]
    findings: tuple[Finding, ...]
    left_out: Mapping[LeftOut, list[str]]  # Unused settings, and where they were.
    items: Items
    looks: Mapping[str, Any]  # What others see of each item that can be worn.
    talk_findings: tuple[TalkFinding, ...] = ()
    trade_findings: tuple[TradeFinding, ...] = ()
    scripts: tuple[Script, ...] = ()  # Those that are still in the world.


def identifier(name: str) -> str:
    result = name.lower()
    if not IDENTIFIER.fullmatch(result):
        raise ConversionError(f"{name} cannot become an identifier")
    return result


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
        self,
        source: Source,
    ):
        self.shops = Shops(source, table())
        source = self.shops.source
        maps, prototypes = source.maps, source.prototypes
        self.source = source
        self.maps = maps
        self.materials = source.materials
        self.values = Values(prototypes)
        self.names = names()
        self.translator = Translator(self.names, self.values, source)
        self.settings = {entry["classic"]: entry for entry in self.names.map_settings}
        self.left_out: dict[LeftOut, list[str]] = defaultdict(list)
        self.layout: Layout = arrange(maps)
        self.exits = Exits(maps, self.layout, self.values)
        self.chunks: dict[tuple, _Chunk] = defaultdict(_Chunk)
        self.zones: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
        self.classic_names: dict[str, str] = {}  # The Classic name of each definition.
        self.layers: dict[str, str] = {}
        for name in prototypes:
            result = identifier(name)
            if result in self.classic_names:
                other = self.classic_names[result]
                raise ConversionError(f"{name} and {other} share a name")
            self.classic_names[result] = name
            thing = Thing(name, (), None, ())
            self.layers[result] = LAYERS[self.values.integer(thing, "layer")]
        self.exit_kinds: Counter[str] = Counter()
        self.counts: Counter[str] = Counter()
        self.findings: list[Finding] = []
        self.lies_in_world: set[str] = set()
        self.other_groups: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.without_group: dict[str, dict[str, list[str]]] = {}
        self.looks = Looks(source.looks, source.figures, self.values, self.names)
        self.triggers = Triggers(source, self.values)
        self.talks = self._talks()
        self.traders = {
            (trader.place, id(trader.event)): trader
            for trader in traders(source, self.shops, self.talks.trades)
        }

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
            **_profile(self.names, depth(self.source.treasures)),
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
        for name in sorted(self.classic_names):
            documents[f"defs/proto/{name}.jsonc"] = self._definition(name)
        for name, fields in sorted(self.looks.dyes.definitions().items()):
            if name in self.classic_names:
                raise ConversionError(f"{name} is new, but Classic has one as well")
            documents[f"defs/proto/{name}.jsonc"] = _document("proto", name, fields)
        for key, name in sorted(self.translator.materials.items(), key=lambda i: i[1]):
            documents[f"defs/material/{name}.jsonc"] = _material(name, self.materials[key])
        for kind, items, change in (
            ("treasure_list", self.source.treasures, treasure_list),
            ("faction", self.source.factions, faction),
        ):
            for name, item in sorted(items.items()):
                fields, left_out = change(self.translator, item)
                self._leave_out(left_out, name)
                result = identifier(name)
                path = f"defs/{kind}/{result}.jsonc"
                if path in documents:
                    raise ConversionError(f"two of {kind} share the name {result}")
                documents[path] = _document(kind, result, fields)
        documents[f"defs/level_table/{LEVELS}.jsonc"] = _document(
            "level_table", LEVELS, rules().level_table()
        )
        documents[f"defs/{ITEM_LOOKS}/{ITEM_LOOKS}.jsonc"] = _document(
            ITEM_LOOKS, ITEM_LOOKS, self.looks.fields()
        )
        documents[f"defs/{LOOK_CHOICES}/{LOOK_CHOICES}.jsonc"] = _document(
            LOOK_CHOICES, LOOK_CHOICES, choices.fields_of(self.source.choices, self.values)
        )
        talks = self.talks
        trades = Trades(self.shops, self.traders.values(), talks, self._told)
        items = self._items()
        for kind, found in (
            ("dialogue", talks.definitions),
            ("quest", talks.quest_definitions),
            ("trade", trades.definitions),
            ("trigger", self.triggers.definitions),
        ):
            for name, fields in sorted(found.items()):
                documents[f"defs/{kind}/{name}.jsonc"] = _document(
                    kind, identifier(name), fields
                )
        refuse_special_pots(documents, self.looks.dyes.special)
        trades.refuse_profit(self.looks.dyes, self.lies_in_world)
        self.counts.update(
            maps=len(self.maps),
            planes=len(planes),
            zones=sum(map(len, self.zones.values())),
            chunks=len(self.chunks),
            definitions=len(self.classic_names) + len(self.looks.dyes.definitions()),
            materials=len(self.materials),
            factions=len(self.source.factions),
            dialogues=len(talks.definitions),
            topics=sum(len(item["topics"]) for item in talks.definitions.values()),
            quests=len(talks.quest_definitions),
            trades=len(trades.definitions),
            triggers=len(self.triggers.definitions),
            offers=sum(len(item.get("offers", ())) for item in trades.definitions.values()),
            items=sum(map(len, items.groups.values())),
            bags=len(items.bags),
            levels=len(rules().levels),
            **{
                "spells with values": sum(
                    "spell" in item["fields"]
                    for path, item in documents.items()
                    if path.startswith("defs/proto/")
                ),
                "pictures of worn items": len(self.looks.parts),
                "treasure lists": len(self.source.treasures),
                "parts of quests": sum(
                    len(item["parts"]) for item in talks.quest_definitions.values()
                ),
            },
        )
        return World(
            documents,
            dict(sorted(self.counts.items())),
            dict(self.exit_kinds.most_common()),
            tuple(sorted(self.findings)),
            {key: sorted(self.left_out[key]) for key in sorted(self.left_out)},
            items,
            self.looks.report(),
            talks.findings,
            tuple(sorted(trades.findings)),
            self.triggers.scripts,
        )

    def _without_group(self, thing: Thing, places: str, where: str) -> None:
        """Note something that can be picked up and is in no group."""

        if self.translator.group(thing) or not rules().is_item(self.values, thing):
            return
        kind = self.names.kind(self.values.get(thing, "type"))
        known = self.without_group.setdefault(kind, {"definitions": [], "places": []})
        known[places].append(where)

    def _note_group(self, thing: Thing, fields: Mapping[str, Any], where: str) -> None:
        self.looks.note(thing, where)
        if "group" in fields:
            self.other_groups[identifier(thing.name), fields["group"]].append(where)
        self._without_group(thing, "places", f"{where} {thing.name}")

    def _told(self, thing: Thing) -> dict[str, Any]:
        """Return the fields of something that a talk gives or asks for."""

        fields = self.translator.fields(thing)[0]
        self._note_group(thing, fields, "in a talk:")
        return fields

    def _items(self) -> Items:
        groups: dict[str, list[str]] = {name: [] for name in rules().groups}
        bags, not_bags = {}, {}
        for name in sorted(self.classic_names):
            thing = Thing(self.classic_names[name], (), None, ())
            self._without_group(thing, "definitions", name)
            self.looks.note(thing)
            group = self.translator.group(thing)
            if not group:
                continue
            groups[group].append(name)
            if self._kind(thing.name) == "container":
                bag = rules().bag(self.values, thing)
                if bag:
                    bags[name] = bag
                else:
                    not_bags[name] = rules().not_bags.get(name, UNKNOWN)
        for name, fields in self.looks.dyes.definitions().items():
            groups[fields["group"]].append(name)
        return Items(
            {group: sorted(found) for group, found in groups.items()},
            [
                {"definition": name, "group": group, "places": sorted(places)}
                for (name, group), places in sorted(self.other_groups.items())
            ],
            [
                {"kind": kind, "why": rules().without_group.get(kind, UNKNOWN), **found}
                for kind, found in sorted(self.without_group.items())
            ],
            bags,
            not_bags,
        )

    def _talks(self) -> Dialogues:
        source = self.source

        def find(path: str, x: int, y: int) -> Optional[Place]:
            if path not in self.maps:
                return None
            width, height = self.maps[path].size
            return self.exits.on_map(path, x, y) if x < width and y < height else None

        def given(entries) -> set[str]:
            return {
                name
                for entry in entries
                for name in (
                    entry.settings.get("arch", ""),
                    *given(entry.yes),
                    *given(entry.no),
                )
            }

        return Dialogues(
            source.speakers,
            source.quests,
            self.values,
            self._told,
            Places(
                find,
                self.exits.is_solid,
                source.regions,
                source.help_topics,
                frozenset(source.factions),
            ),
            find_uses(source, self.values),
            frozenset().union(*(given(item.entries) for item in source.treasures.values())),
            self.shops.opens,
            self.triggers.given,
            self.triggers.comes_with,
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
            if field not in self.settings and not OTHER_FIELDS.fullmatch(field):
                raise ConversionError(f"{item.path}: unknown map setting {field}")
        zone: dict[str, Any] = {}
        if item.header.get("name"):
            zone["name"] = item.header["name"]
        zone["properties"] = {
            entry["name"]: self.translator.setting(entry, item.header[field])
            for field, entry in self.settings.items()
            if field in item.header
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
        where = "/{} {},{}".format(path, thing.get("x", "0"), thing.get("y", "0"))
        placed = {"at": list(tile), **self._object(thing, where, z)}
        if self.exits.is_exit(thing):
            found = self.exits.understand(path, thing)
            self.exit_kinds[found.kind] += 1
            if found.problem:
                self._find("exit: " + found.kind, path, thing, thing)
            if found.target:
                if self.exits.is_solid(found.target):
                    self._find(INTO_SOLID, path, thing, thing)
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

    def _object(
        self,
        thing: Thing,
        where: str,
        z: Optional[int] = None,
        owner: Optional[Thing] = None,
    ) -> dict[str, Any]:
        if z is None:
            z = self.values.integer(thing, "z")
        trader = self.traders.get((where, id(thing)))
        if trader:
            thing = without_goods(thing)
        result: dict[str, Any] = {"proto": self._prototype(thing.name)}
        self.lies_in_world.add(result["proto"])
        layer = LAYERS[self.values.integer(thing, "layer")]
        if layer != self.layers[result["proto"]]:
            result["layer"] = layer
        for field, value in (
            ("sub_layer", self.values.integer(thing, "sub_layer")),
            ("z", z),
        ):
            if value:
                result[field] = value
        fields, left_out = self.translator.fields(thing)
        self._leave_out(left_out, f"{where} {thing.name}")
        self._note_group(thing, fields, where)
        self._link_talk(fields, owner)
        trigger = self.triggers.of(thing, where)
        if trigger:
            del fields["event"]["script"]
            fields["event"]["does"] = trigger
        if trader:
            fields["event"]["trade"] = trader.id
        if fields:
            result["fields"] = fields
        if thing.children:
            result["inventory"] = [
                self._object(child, where, owner=thing) for child in thing.children
            ]
        return result

    def _link_talk(self, fields: dict[str, Any], owner: Optional[Thing]) -> None:
        """Name the dialogue in place of the script that Classic makes of it."""

        script = fields.get("event", {}).get("script")
        if script:
            name = self.values.get(owner, "name") if owner else None
            speaker = speaker_id(script, name)
            if speaker in self.source.speakers:
                del fields["event"]["script"]
                fields["event"]["dialogue"] = speaker

    def _leave_out(self, found: list[LeftOut], where: str) -> None:
        for item in found:
            self.left_out[item].append(where)

    def _find(self, kind: str, path: str, thing: Thing, top: Thing) -> None:
        x, y = int(top.get("x", "0")), int(top.get("y", "0"))
        self.findings.append(Finding(kind, "/" + path, x, y, thing.name))

    def _prototype(self, name: str) -> str:
        self.values.prototype(name)
        return identifier(name)

    def _definition(self, name: str) -> dict[str, Any]:
        classic_name = self.classic_names[name]
        source = self.values.prototype(classic_name)
        fields: dict[str, Any] = {"layer": self.layers[name]}
        for field, other in (("base", source.base), ("part_of", source.part_of)):
            if other:
                fields[field] = self._prototype(other)
        # A definition has no tile. x and y are the place of a part next to its head.
        for field, target in (("sub_layer", "sub_layer"), ("z", "elevation")):
            if field in source.fields:
                fields[target] = int(source.fields[field])
        if source.part_of:
            fields["part_at"] = [int(source.fields.get(axis, "0")) for axis in "xy"]
        else:
            self._leave_out(
                [
                    LeftOut(self._kind(classic_name), axis, source.fields[axis], NO_PLACE)
                    for axis in "xy"
                    if axis in source.fields
                ],
                classic_name,
            )
        if source.settings:
            fields["artifact"] = self._artifact(source.settings)
        translated, left_out = self.translator.definition(classic_name)
        self._leave_out(left_out, classic_name)
        self._link_talk(translated, None)
        fields.update(translated)
        if source.children:
            where = f"in {classic_name}"
            thing = Thing(classic_name, (), None, ())
            fields["carries"] = [
                self._object(child, where, owner=thing) for child in source.children
            ]
        return _document("proto", name, fields)

    def _kind(self, name: str) -> str:
        return self.names.kind(self.values.get(Thing(name, (), None, ()), "type"))

    def _artifact(self, settings: Mapping[str, str]) -> dict[str, Any]:
        """Say when a random item becomes this artifact."""

        result: dict[str, Any] = {"weight": int(settings.get("chance", "0"))}
        allowed = [word.strip() for word in settings["Allowed"].split(",")]
        if allowed == ["none"]:
            result["is_random"] = False
        elif allowed != ["all"]:
            # A list that starts with "!" names the exceptions, and ends with "all".
            excluded = allowed[0].startswith("!")
            if excluded and allowed[-1] == "all":
                allowed.pop()
            if any(word.startswith("!") != excluded for word in allowed):
                raise ConversionError(f"unclear artifact line: {settings['Allowed']}")
            result["never_on" if excluded else "only_on"] = [
                self._prototype(word.lstrip("!")) for word in allowed
            ]
        if "affinity" in settings:
            result["treasure_style"] = settings["affinity"]
        if "difficulty" in settings:
            result["minimum_level"] = int(settings["difficulty"])
        if "copy_artifact" in settings:
            copies = {"true": True, "yes": True, "false": False, "no": False}
            result["replaces_item"] = copies[settings["copy_artifact"]]
        return result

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
                if self.exits.is_solid(target):
                    continue  # Nobody can walk on here.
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


def _material(name: str, material: Material) -> dict[str, Any]:
    fields: dict[str, Any] = {} if material.name is None else {"name": material.name}
    fields.update(quality_percent=material.quality, made_of=material.made_of)
    return _document("material", name, fields)


def _document(kind: str, name: str, fields: Mapping[str, Any]) -> dict[str, Any]:
    return {"format": "tilewright.def/1", "type": kind, "id": name, "fields": fields}


def _profile(table: Names, treasure_depth: int) -> dict[str, Any]:
    def schema(fields: Mapping[str, Any]) -> dict[str, Any]:
        return {"format": "tilewright.schema/1", "fields": fields}

    integer, text, flag = {"type": "integer"}, {"type": "string"}, {"type": "boolean"}
    proto = {"type": "reference", "target": "proto"}
    protos = {"type": "list", "items": proto}
    layer = {"type": "string", "values": list(LAYERS), "required": True}
    fields = table.schema()
    for name, target in (("dialogue", "dialogue"), ("trade", "trade"), ("does", "trigger")):
        fields["event"]["fields"][name] = {"type": "reference", "target": target}
    from_rules = rules().schema()
    talks = schemas()
    artifact = {
        "weight": integer,
        "is_random": flag,
        "only_on": protos,
        "never_on": protos,
        "treasure_style": text,
        "minimum_level": integer,
        "replaces_item": flag,
    }
    own = {
        "layer": layer,
        "base": proto,
        "part_of": proto,
        "part_at": {"type": "list", "items": integer, "min_items": 2, "max_items": 2},
        "sub_layer": integer,
        "elevation": integer,
        "artifact": {"type": "object", "fields": artifact},
        "carries": {"type": "json"},
        "dyes_with": text,
    }
    own.update(weather.proto_schema())
    own.update(ages.proto_schema())
    if own.keys() & fields.keys() or from_rules.keys() & (own.keys() | fields.keys()):
        raise ConversionError("a field and a part of the definition share a name")
    fields.update(from_rules)
    return {
        "profile/profile.jsonc": {
            "format": "tilewright.profile/1",
            "id": "atrinik",
            "version": "0.13.0",
            "projection": {"kind": "isometric", "tile_width": 48, "tile_height": 24},
            "render_layers": list(LAYERS),
            "ground_layers": ["floor", "mask"],
            "definition_types": {
                "proto": {"schema": "schema/proto.jsonc"},
                "material": {"schema": "schema/material.jsonc"},
                "treasure_list": {"schema": "schema/treasure_list.jsonc"},
                "faction": {"schema": "schema/faction.jsonc"},
                "dialogue": {"schema": "schema/dialogue.jsonc"},
                "quest": {"schema": "schema/quest.jsonc"},
                "trade": {"schema": "schema/trade.jsonc"},
                "trigger": {"schema": "schema/trigger.jsonc"},
                "level_table": {"schema": "schema/level_table.jsonc"},
                ITEM_LOOKS: {"schema": f"schema/{ITEM_LOOKS}.jsonc"},
                LOOK_CHOICES: {"schema": f"schema/{LOOK_CHOICES}.jsonc"},
                **{name: {"schema": f"schema/{name}.jsonc"} for name in weather.schemas()},
            },
            "object_fields": "schema/object.jsonc",
            "zone_properties": "schema/zone.jsonc",
            "layer_height": 50,
        },
        "profile/schema/proto.jsonc": schema({**own, **fields}),
        "profile/schema/object.jsonc": schema({**fields, **weather.object_schema()}),
        "profile/schema/material.jsonc": schema(
            {"name": text, "quality_percent": integer, "made_of": text}
        ),
        "profile/schema/treasure_list.jsonc": schema(treasure_schema(table, treasure_depth)),
        "profile/schema/faction.jsonc": schema(faction_schema(table)),
        "profile/schema/dialogue.jsonc": schema(talks["dialogue"]),
        "profile/schema/quest.jsonc": schema(talks["quest"]),
        "profile/schema/trigger.jsonc": schema(talks["trigger"]),
        "profile/schema/trade.jsonc": schema(trade_schema()),
        "profile/schema/level_table.jsonc": schema(level_schema()),
        f"profile/schema/{ITEM_LOOKS}.jsonc": schema(look_schema()),
        f"profile/schema/{LOOK_CHOICES}.jsonc": schema(choices.schema()),
        **{
            f"profile/schema/{name}.jsonc": schema(fields)
            for name, fields in weather.schemas().items()
        },
        "profile/schema/zone.jsonc": schema({**table.zone_schema(), **weather.zone_schema()}),
    }


def write(world: World, root: Path) -> None:
    for relative, document in world.documents.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_text(document), encoding="utf-8", newline="\n")


def _text(document: Mapping[str, Any]) -> str:
    """Write an object, map, treasure, level or terrain row per line, for easy reading.

    A dialogue gets a line for each step, and a quest one for each setting of a part.
    """

    is_talk = document.get("type") in ("dialogue", "quest", "trigger")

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
            rest = depth - 1 if is_talk else 0
            body = [inner + lines(item, inner, rest) for item in value]
            return "[\n" + ",\n".join(body) + f"\n{indent}]"
        return compact(value)

    depth = 2
    if is_talk:
        depth = 5
    elif "terrain" in document:
        depth = 4
    elif document.get("fields", {}).keys() & {"entries", "levels", "pictures", "peoples"}:
        depth = 3
    return lines(document, "", depth) + "\n"
