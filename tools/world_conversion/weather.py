"""Weather: the calendar, climates, the area of each zone, and what lies, warms and burns.

`weather.json` beside this file is kept by hand. Classic has nothing like it, so it comes
after the comparison with Classic. `docs/WORLD_WEATHER.md` explains all of it.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from fnmatch import fnmatchcase
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any, Iterable, Iterator, Mapping, NamedTuple, Optional

from . import ConversionError
from .layout import MAIN_PLANE


TABLE = Path(__file__).with_name("weather.json")
CALENDAR, CLIMATE, AREA = "calendar", "climate", "weather_area"
GROUND = "weather_ground"
AT_HOME = "is_at_home_in_snow"
GROUNDS = ("soil", "hard", "path", "snow", "water", "none")
KINDS = ("rain", "snow", "fog")
EFFECTS = ("snow_slows", "limits_sight", "chills", "changes_harm")
WORN = ("armor", "boots", "bracers", "cloak", "girdle", "gloves", "helmet", "pants", "shield")
FIRE_COLOUR = "ff6030"
MAP_SIZE = 24  # Tiles of a map of the overworld. `places` counts in maps.
# A browser gets the pieces within two chunks. More areas at once would cost too much.
VIEW, MOST_AREAS = 2, 8
DAYS_PER_MONTH = 28
HOURS = (-4, -4, -3, -3, -2, -1, 0, 1, 2, 3, 3, 4, 4, 4, 3, 3, 2, 1, 0, -1, -2, -3, -3, -4)
# From decision 0010 of the server: rain or snow makes it feel colder, and at this many
# degrees below 0 cold begins to do something.
WET_FEELS_COLDER, HARMLESS_BELOW = 5, 5

Documents = Mapping[str, Any]


class Weather(NamedTuple):
    documents: dict[str, Any]  # Only those that are new or have changed.
    report: Mapping[str, Any]


@lru_cache(maxsize=1)
def by_hand() -> Mapping[str, Any]:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def schemas() -> dict[str, dict[str, Any]]:
    """Return the field types of the new types of definitions."""

    def every(kind: Mapping[str, Any]) -> dict[str, Any]:
        return {**kind, "required": True}

    text, integer, flag = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
    seasons = tuple(by_hand()["calendar"]["seasons"])

    def group(kind: Mapping[str, Any], names: Iterable[str]) -> dict[str, Any]:
        return {"type": "object", "fields": {name: kind for name in names}}

    month = {
        "name": every(text),
        "season": every({"type": "string", "values": list(seasons)}),
        "temperature": every(integer),
    }
    return {
        CALENDAR: {
            "day_minutes": every(integer),
            "year_1_began": every(text),
            "seasons": every(group(every(text), seasons)),
            "months": every({"type": "list", "items": {"type": "object", "fields": month}}),
            "is_of_the_world": flag,
            "planes": {"type": "list", "items": text},
            "fixed_hour": integer,
            "fixed_month": integer,
        },
        CLIMATE: {
            "warmer": every(integer),
            "spell_percent": every(group(every(integer), seasons)),
            "fog_percent": every(group(every(integer), seasons)),
            "always": group(integer, KINDS),
            "is_inside_too": flag,
            "effects": group(flag, EFFECTS),
        },
        AREA: {
            "name": every(text),
            "climate": every({"type": "reference", "target": CLIMATE}),
            "follows": {"type": "reference", "target": AREA},
            "is_town": flag,
            "is_gentle": flag,
        },
    }


def proto_schema() -> dict[str, Any]:
    """Return the new fields of what lies in the world."""

    return {
        GROUND: {"type": "string", "values": list(GROUNDS)},
        "warmth": {"type": "integer"},
        "is_fire": {"type": "boolean"},
        "is_open_flame": {"type": "boolean"},
        AT_HOME: {"type": "boolean"},
    }


def object_schema() -> dict[str, Any]:
    """Return the new fields that a placed thing can have as well."""

    return {name: proto_schema()[name] for name in ("is_fire", AT_HOME)}


def zone_schema() -> dict[str, Any]:
    return {AREA: {"type": "reference", "target": AREA}}


def coldest(calendar: Mapping[str, Any], warmer: int = 0) -> int:
    """Return the lowest temperature of a year, by the rule in the specification."""

    months = [month["temperature"] for month in calendar["months"]]
    lowest = []
    for number, own in enumerate(months):
        before, after = months[number - 1], months[(number + 1) % len(months)]
        for day in range(DAYS_PER_MONTH):
            if day < 14:
                total = before * (14 - day) + own * (14 + day)
            else:
                total = own * (42 - day) + after * (day - 14)
            lowest.append(total // DAYS_PER_MONTH)
    return min(lowest) + min(HOURS) + warmer


def add(documents: Documents, *, is_whole_world: bool = True, effects: bool = False) -> Weather:
    """Return the documents that change. A small world has only the calendar of the world."""

    table = by_hand()
    changed: dict[str, Any] = {}
    areas = _areas(table)
    zones = _Zones(documents, table, areas, is_whole_world)
    changed.update(zones.documents())
    rooms = _Rooms({**documents, **changed}, table["rooms"], is_whole_world)
    changed.update(rooms.documents())
    things = _Things(documents, table, is_whole_world)
    changed.update(things.changed)
    unknown = set(table["at_home_in_snow"]["climates"]) - table["climates"].keys()
    if unknown:
        raise ConversionError(f"{TABLE.name}: at home in climates that are not there: {sorted(unknown)}")
    cold = {name for name, fields in areas.items() if fields["climate"] in table["at_home_in_snow"]["climates"]}
    changed.update(things.placed({**documents, **changed}, cold))
    calendars = _calendars(table, documents if is_whole_world else None)
    calendar = calendars[table["calendar"]["id"]]
    things.check_clothes(coldest(calendar), table["warmth"]["most"])
    definitions = [
        (CLIMATE, name, {**climate, "effects": dict.fromkeys(EFFECTS, effects)})
        for name, climate in table["climates"].items()
    ]
    definitions += [(AREA, name, fields) for name, fields in areas.items()]
    definitions += [(CALENDAR, name, fields) for name, fields in calendars.items()]
    for kind, name, fields in definitions:
        changed[f"defs/{kind}/{name}.jsonc"] = {
            "format": "tilewright.def/1", "type": kind, "id": name, "fields": fields
        }
    return Weather(
        changed,
        {
            "calendars": sorted(calendars),
            "climates": table["climates"],
            "areas": {
                name: {**fields, "maps": zones.maps[name]} for name, fields in areas.items()
            },
            "without_area": {
                name: {"why": why, "maps": zones.without[name]}
                for name, why in table["without_area"].items()
            },
            "rooms": {**dict(sorted(zones.rooms.items())), **rooms.found},
            "most_areas_in_one_view": zones.most_in_view(),
            "ground_of_pictures": {
                picture: value for picture, (value, _) in sorted(things.pictures.items())
            },
            **things.report,
        },
    )


def _calendars(table: Mapping[str, Any], documents: Optional[Documents]) -> dict[str, dict[str, Any]]:
    """Return the calendar of the world and, in the real one, those of strange planes."""

    of_calendar = ("day_minutes", "year_1_began", "seasons", "months")
    calendar = {name: table["calendar"][name] for name in of_calendar}
    _check_calendar(calendar)
    result = {table["calendar"]["id"]: {**calendar, "is_of_the_world": True}}
    if documents is None:
        return result
    for name, own in table["strange_calendars"].items():
        for plane in own["planes"]:
            if f"planes/{plane}/zones.jsonc" not in documents:
                raise ConversionError(f"{TABLE.name}: calendar {name} is for {plane}, which is no plane")
        result[name] = {**calendar, **{key: own[key] for key in own if key != "why"}}
    return result


def _check_calendar(calendar: Mapping[str, Any]) -> None:
    months = calendar["months"]
    if {month["season"] for month in months} != calendar["seasons"].keys():
        raise ConversionError(f"{TABLE.name}: the months and the seasons do not fit together")
    if len({month["name"] for month in months}) != len(months):
        raise ConversionError(f"{TABLE.name}: two months share a name")


def _areas(table: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the fields of all areas. One that follows another has its climate."""

    result = {}
    for name, fields in table["areas"].items():
        followed = fields.get("follows")
        other = table["areas"].get(followed, {}) if followed else fields
        if ("climate" in fields) == bool(followed) or "climate" not in other:
            raise ConversionError(
                f"{TABLE.name}: {name} needs a climate, or an area with one to follow"
            )
        result[name] = {**fields, "climate": other["climate"]}
    unused = table["climates"].keys() ^ {fields["climate"] for fields in result.values()}
    if unused:
        raise ConversionError(
            f"{TABLE.name}: climates without area or the reverse: {sorted(unused)}"
        )
    for name, climate in table["climates"].items():
        for chances in (climate["spell_percent"], climate["fog_percent"]):
            if chances.keys() != table["calendar"]["seasons"].keys():
                raise ConversionError(f"{TABLE.name}: {name} does not have each season")
            if not all(0 <= chance <= 100 for chance in chances.values()):
                raise ConversionError(f"{TABLE.name}: {name} has a chance that is no percentage")
    return result


class _Zones:
    """Gives each zone its area, and splits those that lie in several."""

    def __init__(
        self,
        documents: Documents,
        table: Mapping[str, Any],
        areas: Mapping[str, Mapping[str, Any]],
        is_whole_world: bool,
    ):
        from .world import MAPS_FILE  # world.py needs the schemas of this module.

        self.table, self.areas, self.old = table, areas, documents
        self.maps: Counter[str] = Counter()
        self.without: Counter[str] = Counter()
        self.used_places: set[int] = set()
        self.rooms: dict[str, int] = {}  # Whole maps, with their tiles.
        self.known = {
            document_plane(path): {zone["id"]: zone for zone in document["zones"]}
            for path, document in documents.items()
            if path.endswith("/zones.jsonc")
        }
        regions: set[str] = set()
        users: dict[tuple[str, str], Counter[Optional[str]]] = defaultdict(Counter)
        places = []
        for record in documents[MAPS_FILE]["maps"]:
            zone = self.known[record["plane"]][record["zone"]]
            regions.add(zone["properties"].get("region", ""))
            area = self._area(record, zone["properties"])
            users[record["plane"], record["zone"]][area] += 1
            places.append((record, area))
        names = self._names(users)
        self.records = [
            {**record, "zone": names[record["plane"], record["zone"], area]}
            for record, area in places
        ]
        self.maps_file = MAPS_FILE
        self.zones = self._split(users, names)
        self.cells = {
            (record["plane"], record["layer"], *record["at"], *record["size"]): (new["zone"], area)
            for (record, area), new in zip(places, self.records)
            if new["zone"] != record["zone"]
        }
        self.places = [(record, area) for record, area in places if area]
        if is_whole_world:
            self._check_all_used(regions)

    def _area(self, record: Mapping[str, Any], zone: Mapping[str, Any]) -> Optional[str]:
        region = zone.get("region", "")
        if record["path"].strip("/") in self.table["rooms"]["maps"]:
            width, height = record["size"]
            self.rooms[record["path"].strip("/")] = width * height
            return None
        area = self.table["regions"].get(region)
        if zone.get("sky_above") == "sealed" or record["layer"] < 0:
            # Nothing falls there, but some fog is everywhere.
            climate = self.table["climates"][self.areas[area]["climate"]] if area else {}
            if not climate.get("is_inside_too"):
                return None
        elif region in self.table["without_area"]:
            self.without[region] += 1
            return None
        elif area is None:
            raise ConversionError(
                f"{TABLE.name}: {record['path']} is under the open sky, but its region"
                f" {region or 'nothing'} has no weather area"
            )
        if record["plane"] == MAIN_PLANE:
            column, row = (place // MAP_SIZE for place in record["at"])
            for number, place in enumerate(self.table["places"]):
                (left, top), (right, bottom) = place["from"], place["to"]
                if region in place["regions"] and left <= column <= right and top <= row <= bottom:
                    self.used_places.add(number)
                    area = place["area"]
        if area not in self.areas:
            raise ConversionError(f"{TABLE.name}: there is no area {area}")
        self.maps[area] += 1
        return area

    @staticmethod
    def _names(users: Mapping[tuple[str, str], Counter]) -> dict[tuple, str]:
        """Return the new name of a zone in each of its areas. The one with most maps keeps it."""

        names = {}
        for (plane, zone), found in users.items():
            order = sorted(found, key=lambda area: (-found[area], area or ""))
            for number, area in enumerate(order):
                names[plane, zone, area] = f"{zone}.{area or 'without_weather'}" if number else zone
        return names

    def _split(self, users: Mapping, names: Mapping[tuple, str]) -> dict[str, list]:
        result = {}
        for plane, zones in self.known.items():
            result[plane] = []
            for zone_id, zone in zones.items():
                for area in sorted(users[plane, zone_id], key=lambda one: names[plane, zone_id, one]):
                    properties = dict(zone["properties"])
                    if area:
                        properties[AREA] = area
                    name = names[plane, zone_id, area]
                    result[plane].append({**zone, "id": name, "properties": properties})
            if len({zone["id"] for zone in result[plane]}) < len(result[plane]):
                raise ConversionError(f"{TABLE.name}: two zones of {plane} get the same name")
        return result

    def _check_all_used(self, regions: set[str]) -> None:
        for what, unused in (
            ("regions", self.table["regions"].keys() - regions),
            ("areas", self.areas.keys() - self.maps.keys()),
            ("regions without area", self.table["without_area"].keys() - self.without.keys()),
            ("maps of rooms", set(self.table["rooms"]["maps"]) - self.rooms.keys()),
            ("places", set(range(len(self.table["places"]))) - self.used_places),
        ):
            if unused:
                raise ConversionError(f"{TABLE.name}: {what} that nothing has: {sorted(unused)}")

    def documents(self) -> dict[str, Any]:
        from .world import CHUNK, _grid

        result: dict[str, Any] = {
            f"planes/{plane}/zones.jsonc": {**self.old[f"planes/{plane}/zones.jsonc"], "zones": zones}
            for plane, zones in self.zones.items()
        }
        result[self.maps_file] = {**self.old[self.maps_file], "maps": self.records}
        cells: dict[str, dict[tuple[int, int], str]] = defaultdict(dict)
        for (plane, layer, left, top, width, height), (zone, _) in self.cells.items():
            for y in range(top, top + height):
                for x in range(left, left + width):
                    path = f"planes/{plane}/layers/{layer}/{x // CHUNK}_{y // CHUNK}.jsonc"
                    cells[path][x % CHUNK, y % CHUNK] = zone
        for path, new in cells.items():
            chunk = self.old[path]
            grid = _grid({**_cells(chunk["terrain"]["zone"]), **new})
            result[path] = {**chunk, "terrain": {**chunk["terrain"], "zone": grid}}
        return result

    def most_in_view(self) -> int:
        from .world import CHUNK

        chunks: dict[tuple, set[str]] = defaultdict(set)
        for record, area in self.places:
            (left, top), (width, height) = record["at"], record["size"]
            for cx in range(left // CHUNK, (left + width - 1) // CHUNK + 1):
                for cy in range(top // CHUNK, (top + height - 1) // CHUNK + 1):
                    chunks[record["plane"], cx, cy].add(area)
        near = range(-VIEW, VIEW + 1)
        most = 0
        # Someone in a cellar or a closed room is told of the areas around as well.
        around = {(plane, cx + x, cy + y) for plane, cx, cy in chunks for x in near for y in near}
        for plane, cx, cy in around:
            seen = set().union(*(chunks.get((plane, cx + x, cy + y), ()) for x in near for y in near))
            if len(seen) > MOST_AREAS:
                raise ConversionError(
                    f"{TABLE.name}: {len(seen)} areas near chunk {cx},{cy} of {plane}: {sorted(seen)}"
                )
            most = max(most, len(seen))
        return most


def document_plane(path: str) -> str:
    return path.split("/")[1]


def _cells(grid: Mapping[str, Any]) -> dict[tuple[int, int], str]:
    width = grid.get("cell_width", 1)
    return {
        (x // width, y): grid["palette"][row[x : x + width]]
        for y, row in enumerate(grid["rows"])
        for x in range(0, len(row), width)
        if row[x : x + width] in grid["palette"]
    }


class _Rooms:
    """Finds rooms without a roof, and takes them out of the weather.

    Many houses in Classic's maps have no roof, because Classic has no weather that falls on
    a tile. A place is a room if walls and doors close it in and its floor is one of those
    that are only laid inside. The rest is by hand, by map and a tile of it.
    """

    NAME = "without_weather"

    def __init__(self, documents: Documents, table: Mapping[str, Any], is_whole_world: bool):
        from .world import CHUNK, MAPS_FILE

        self.old, self.table, self.chunk = documents, table, CHUNK
        self.known: dict[str, Mapping[str, Any]] = {}
        self.used_floors: set[str] = set()
        self.chunks: dict[tuple, Optional[tuple]] = {}
        self.found: dict[str, int] = {}
        self.cells: dict[tuple, dict[tuple[int, int], str]] = defaultdict(dict)
        self.new_zones: dict[str, dict[str, str]] = defaultdict(dict)
        self.zones = {
            document_plane(path): {zone["id"]: zone for zone in document["zones"]}
            for path, document in documents.items()
            if path.endswith("/zones.jsonc")
        }
        self.maps = {record["path"].strip("/"): record for record in documents[MAPS_FILE]["maps"]}
        self.is_whole_world = is_whole_world
        self.top = max(record["layer"] for record in self.maps.values())
        self.outside: set[tuple] = set()
        for name in table["not_rooms"]:
            self.outside |= self._named(name)
        self.done: set[tuple] = set()
        for name in table["rooms"]:
            self._take(name, self._named(name))
        for path in documents:
            if "/layers/0/" in path:
                self._search(path)
        unused = [name for name in table["floors"] if name not in self.used_floors]
        if is_whole_world and unused:
            raise ConversionError(f"{TABLE.name}: floors of rooms that nothing has: {unused}")

    def _named(self, name: str) -> set[tuple]:
        """Return the tiles of a place that is named by hand."""

        tiles = self._closed(self._by_hand(name))
        if self.is_whole_world and not tiles:
            raise ConversionError(f"{TABLE.name}: walls do not close in the room {name}")
        return tiles

    def _map(self, path: str) -> Optional[Mapping[str, Any]]:
        if path not in self.maps and self.is_whole_world:
            raise ConversionError(f"{TABLE.name}: there is no map {path} for its rooms")
        return self.maps.get(path)

    def _by_hand(self, name: str) -> Optional[tuple]:
        """Return the tile that `path x,y` names, counted in the map."""

        found = re.fullmatch(r"(\S+) (\d+),(\d+)", name)
        if not found:
            raise ConversionError(f"{TABLE.name}: {name} is no map and tile of a room")
        record = self._map(found[1])
        if not record:
            return None
        x, y = int(found[2]), int(found[3])
        if x >= record["size"][0] or y >= record["size"][1]:
            raise ConversionError(f"{TABLE.name}: {name} is outside of its map")
        return record["plane"], record["layer"], record["at"][0] + x, record["at"][1] + y

    def _look(self, plane: str, layer: int, x: int, y: int) -> Optional[tuple]:
        """Return floor and zone of a tile, and whether it has a wall or door, and a roof."""

        size = self.chunk
        place = plane, layer, x // size, y // size
        if place not in self.chunks:
            path = f"planes/{plane}/layers/{layer}/{x // size}_{y // size}.jsonc"
            document = self.old.get(path)
            if document is None:
                self.chunks[place] = None
            else:
                terrain = document["terrain"]
                walls = {
                    (thing["at"][0], thing["at"][1])
                    for thing in document["objects"]
                    if self._closes(thing)
                }
                roofs = {
                    (thing["at"][0], thing["at"][1])
                    for thing in document["objects"]
                    if self._fields(thing["proto"]).get("is_roof")
                }
                placed = {
                    (thing["at"][0], thing["at"][1]): thing["proto"]
                    for thing in document["objects"]
                    if self._fields(thing["proto"])["layer"] == "floor"
                }
                self.chunks[place] = (
                    # A floor with a field of its own is a thing, and lies on top.
                    {**(_cells(terrain["floor"]) if "floor" in terrain else {}), **placed},
                    _cells(terrain["zone"]) if "zone" in terrain else {},
                    walls,
                    roofs,
                )
        found = self.chunks[place]
        cell = x % size, y % size
        if found is None or cell not in found[0]:
            return None
        return found[0][cell], found[1].get(cell), cell in found[2], cell in found[3]

    def _fields(self, name: str) -> Mapping[str, Any]:
        """Return all fields of a definition, with those of its base."""

        if name not in self.known:
            own = self.old[f"defs/proto/{name}.jsonc"]["fields"]
            base = own.get("base")
            self.known[name] = {**(self._fields(base) if base else {}), **own}
        return self.known[name]

    def _closes(self, thing: Mapping[str, Any]) -> bool:
        fields = {**self._fields(thing["proto"]), **thing.get("fields", {})}
        is_wall = fields["layer"] == "wall" and bool(fields.get("blocks_movement"))
        return is_wall or fields["kind"] in ("door", "gate")

    def _closed(self, start: Optional[tuple]) -> set[tuple]:
        """Return all tiles up to the walls around, or none if there is a way out."""

        if start is None:
            return set()
        at = self._look(*start)
        if not at or at[2]:
            return set()
        tiles, todo = {start}, [start]
        while todo:
            plane, layer, x, y = todo.pop()
            for near in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                tile = plane, layer, *near
                found = self._look(*tile)
                if tile in tiles or not found or found[2]:
                    continue
                tiles.add(tile)
                todo.append(tile)
            if len(tiles) > self.table["most_tiles"]:
                return set()
        return tiles

    def _is_covered(self, plane: str, layer: int, x: int, y: int) -> bool:
        """Say whether a roof or a higher floor is above this tile."""

        if self._look(plane, layer, x, y)[3]:
            return True
        return any(self._look(plane, higher, x, y) for higher in range(layer + 1, self.top + 1))

    def _is_inside(self, floor: str) -> bool:
        for pattern in self.table["floors"]:
            if fnmatchcase(floor, pattern):
                self.used_floors.add(pattern)
                return True
        return False

    def _search(self, path: str) -> None:
        plane, (cx, cy) = self.old[path]["plane"], self.old[path]["chunk"]
        left, top = cx * self.chunk, cy * self.chunk
        self._look(plane, 0, left, top)
        for (x, y), floor in self.chunks[plane, 0, cx, cy][0].items():
            tile = plane, 0, left + x, top + y
            if tile in self.done or tile in self.outside or not self._is_inside(floor):
                continue
            tiles = self._closed(tile)
            self.done |= tiles or {tile}
            if (
                tiles
                and all(self._is_inside(self._look(*one)[0]) for one in tiles)
                and not all(self._is_covered(*one) for one in tiles)
            ):
                self._take("", tiles)

    def _take(self, name: str, tiles: set[tuple]) -> None:
        """Give these tiles a zone without weather."""

        self.done |= tiles
        count = 0
        for plane, layer, x, y in sorted(tiles):
            found = self._look(plane, layer, x, y)
            zone = found and found[1]
            if not zone or AREA not in self.zones[plane][zone]["properties"]:
                continue
            new = f"{zone}.{self.NAME}"
            self.new_zones[plane][new] = zone
            place = plane, layer, x // self.chunk, y // self.chunk
            self.cells[place][x % self.chunk, y % self.chunk] = new
            count += 1
            if not name:
                region = self.zones[plane][zone]["properties"].get("region", "")
                self.found[region] = self.found.get(region, 0) + 1
        if name:
            self.found[name] = count
            if not count and self.is_whole_world:
                raise ConversionError(f"{TABLE.name}: there is no weather in {name} anyway")

    def documents(self) -> dict[str, Any]:
        from .world import _grid

        result: dict[str, Any] = {}
        for plane, new in self.new_zones.items():
            path = f"planes/{plane}/zones.jsonc"
            added = []
            for name, old in sorted(new.items()):
                if name in self.zones[plane]:
                    raise ConversionError(f"{TABLE.name}: two zones of {plane} are called {name}")
                zone = self.zones[plane][old]
                properties = {key: value for key, value in zone["properties"].items() if key != AREA}
                added.append({**zone, "id": name, "properties": properties})
            result[path] = {**self.old[path], "zones": [*self.old[path]["zones"], *added]}
        for (plane, layer, cx, cy), cells in self.cells.items():
            path = f"planes/{plane}/layers/{layer}/{cx}_{cy}.jsonc"
            chunk = self.old[path]
            grid = _grid({**_cells(chunk["terrain"]["zone"]), **cells})
            result[path] = {**chunk, "terrain": {**chunk["terrain"], "zone": grid}}
        return result


class _Things:
    """Says what each ground does with snow and water, what warms, and what burns."""

    def __init__(self, documents: Documents, table: Mapping[str, Any], is_whole_world: bool):
        self.table, self.old, self.is_whole_world = table, documents, is_whole_world
        self.changed: dict[str, Any] = {}
        self.used: set[tuple[str, str]] = set()
        self.warmth: dict[str, int] = {}
        self.ground_of: dict[str, str] = {}
        self.pictures: dict[str, tuple[str, str]] = {}
        self.fires: set[str] = set()
        self.settled: Counter[str] = Counter()
        flames, at_home = [], []
        self.fields = {
            document["id"]: self._all_fields(document["fields"])
            for path, document in documents.items()
            if path.startswith("defs/proto/")
        }
        for name, fields in self.fields.items():
            if fields["layer"] == "floor" or fields.get("is_floor"):
                self._set(name, GROUND, self._ground(name, fields))
            if fields["kind"] in WORN:
                self._warmth(name, fields)
            if self._is_fire(name, fields):
                self.fires.add(name)
                self._set(name, "is_fire", True)
            if fields["kind"] == "monster" and self._match(
                "at home", table["at_home_in_snow"]["always"], name
            ):
                at_home.append(name)
                self._set(name, AT_HOME, True)
            if fields["kind"] == "lamp" and not fields.get("cannot_be_picked_up"):
                if self._is_open_flame(name):
                    flames.append(name)
                    self._set(name, "is_open_flame", True)
        self.report = {
            "grounds": {
                ground: sorted(name for name, value in self.ground_of.items() if value == ground)
                for ground in GROUNDS
            },
            "warmth": dict(sorted(self.warmth.items())),
            "fires": sorted(self.fires),
            "placed_without_fire": 0,
            "open_flames": sorted(flames),
            "at_home_in_snow": sorted(at_home),
            "at_home_where_it_is_cold": {},
        }
        for name in table["at_home_in_snow"]["where_it_is_cold"]:
            if is_whole_world and self.fields.get(name, {}).get("kind") != "monster":
                raise ConversionError(f"{TABLE.name}: {name} is no creature")
        if is_whole_world:
            self._check_all_used()

    def placed(self, documents: Documents, cold: set[str]) -> dict[str, Any]:
        """Look at what is placed with a picture of its own, and at creatures of cold areas.

        Fountains and the wakes of ships are campfires with other pictures. They warm nobody.
        """

        zones = {
            document_plane(path): {
                zone["id"] for zone in document["zones"] if zone["properties"].get(AREA) in cold
            }
            for path, document in documents.items()
            if path.endswith("/zones.jsonc")
        }

        result = {}
        for path, document in documents.items():
            if "/layers/" not in path:
                continue
            objects = list(document["objects"])
            if zones[document_plane(path)]:
                self._settle(document, objects, zones[document_plane(path)])
            for index, thing in enumerate(objects):
                own, name = thing.get("fields", {}), thing["proto"]
                if name in self.fires and own.keys() & {"image", "animation"}:
                    objects[index] = {**thing, "fields": {**own, "is_fire": False}}
                    self.report["placed_without_fire"] += 1
                if name in self.ground_of and own.get("image"):
                    self._check_picture(own["image"], self.ground_of[name], f"{name} in {path}")
            if objects != document["objects"]:
                result[path] = {**document, "objects": objects}
        self.report["at_home_where_it_is_cold"] = dict(sorted(self.settled.items()))
        unused = self.table["at_home_in_snow"]["where_it_is_cold"].keys() - self.settled.keys()
        if self.is_whole_world and unused:
            raise ConversionError(f"{TABLE.name}: nowhere in the cold are {sorted(unused)}")
        return result

    def _settle(self, document: Mapping[str, Any], objects: list, zones: set[str]) -> None:
        """Mark creatures that are at home in snow only where it is cold."""

        table = self.table["at_home_in_snow"]["where_it_is_cold"]
        cells: Optional[Mapping[tuple[int, int], str]] = None
        for index, thing in enumerate(objects):
            found = {item["proto"] for item in (thing, *thing.get("inventory", ()))} & table.keys()
            if not found:
                continue
            cells = _cells(document["terrain"]["zone"]) if cells is None else cells
            if cells.get((thing["at"][0], thing["at"][1])) not in zones:
                continue

            def settled(item: Mapping[str, Any]) -> Mapping[str, Any]:
                if item["proto"] not in table:
                    return item
                self.settled[item["proto"]] += 1
                return {**item, "fields": {**item.get("fields", {}), AT_HOME: True}}

            thing = dict(settled(thing))
            if "inventory" in thing:
                thing["inventory"] = [settled(item) for item in thing["inventory"]]
            objects[index] = thing

    def _check_picture(self, picture: str, value: str, name: str) -> None:
        other, same = self.pictures.setdefault(picture, (value, name))
        if other != value:
            # The browser knows how a ground looks under snow by its picture.
            raise ConversionError(
                f"{TABLE.name}: {name} is {value} but looks like {same}, which is {other}"
            )

    def _all_fields(self, fields: Mapping[str, Any]) -> Mapping[str, Any]:
        base = fields.get("base")
        if not base:
            return fields
        return {**self._all_fields(self.old[f"defs/proto/{base}.jsonc"]["fields"]), **fields}

    def _set(self, name: str, field: str, value: Any) -> None:
        path = f"defs/proto/{name}.jsonc"
        document = self.changed.get(path, self.old[path])
        self.changed[path] = {**document, "fields": {**document["fields"], field: value}}

    def _match(self, group: str, patterns: Iterable[str], name: str) -> Optional[str]:
        for pattern in patterns:
            if fnmatchcase(name, pattern):
                self.used.add((group, pattern))
                return pattern
        return None

    def _ground(self, name: str, fields: Mapping[str, Any]) -> str:
        table = self.table["grounds"]
        pattern = self._match("grounds", table["definitions"], name)
        if pattern:
            value = table["definitions"][pattern]
        elif "water" in fields.get("terrain", ()):
            value = "water"
        elif fields.get("name") in table["names"]:
            self.used.add(("ground names", fields["name"]))
            value = table["names"][fields["name"]]
        else:
            raise ConversionError(f"{TABLE.name}: nobody has said what snow does on {name}")
        if value not in GROUNDS:
            raise ConversionError(f"{TABLE.name}: there is no ground {value}")
        if fields.get("image"):
            self._check_picture(fields["image"], value, name)
        self.ground_of[name] = value
        return value

    def _warmth(self, name: str, fields: Mapping[str, Any]) -> None:
        table = self.table["warmth"]
        material = fields.get("material", "none")
        warm = table["kinds"].get(fields["kind"], {}).get(material)
        own: Optional[str] = name
        while own and own not in table["definitions"]:
            own = self.old[f"defs/proto/{own}.jsonc"]["fields"].get("base")
        if own:
            self.used.add(("warmth", own))
            warm = table["definitions"][own]
        elif warm is None and material not in table["cold_materials"]:
            raise ConversionError(f"{TABLE.name}: nobody has said how warm {name} of {material} is")
        self.warmth[name] = warm or 0
        if warm:
            self._set(name, "warmth", warm)

    def _is_fire(self, name: str, fields: Mapping[str, Any]) -> bool:
        if self._match("fires", self.table["fires"], name):
            return True
        looks_like_it = (
            fields.get("light", {}).get("color") == FIRE_COLOUR
            and fields.get("cannot_be_picked_up")
            and fields["kind"] in ("misc", "wall", "lamp")
        )
        if looks_like_it and not self._match("not_fires", self.table["not_fires"], name):
            raise ConversionError(f"{TABLE.name}: nobody has said whether {name} warms")
        return False

    def _is_open_flame(self, name: str) -> bool:
        pattern = self._match("open_flames", self.table["open_flames"], name)
        if not pattern:
            raise ConversionError(f"{TABLE.name}: nobody has said whether rain puts out {name}")
        return self.table["open_flames"][pattern]

    def _check_all_used(self) -> None:
        table = self.table
        for group, names in (
            ("grounds", table["grounds"]["definitions"]),
            ("ground names", table["grounds"]["names"]),
            ("warmth", table["warmth"]["definitions"]),
            ("fires", table["fires"]),
            ("not_fires", table["not_fires"]),
            ("open_flames", table["open_flames"]),
            ("at home", table["at_home_in_snow"]["always"]),
        ):
            unused = [name for name in names if (group, name) not in self.used]
            if unused:
                raise ConversionError(f"{TABLE.name}: {group} that nothing has: {unused}")

    def check_clothes(self, temperature: int, most: int) -> None:
        """Refuse clothes that are too warm, and new characters that would get too cold."""

        warmest: Counter[str] = Counter()
        for name, warm in self.warmth.items():
            kind = self.fields[name]["kind"]
            warmest[kind] = max(warmest[kind], warm)
        if sum(warmest.values()) > most:
            raise ConversionError(f"{TABLE.name}: the warmest clothes give {sum(warmest.values())}")
        starts = {
            fields["starting_items"]: name
            for name, fields in self.fields.items()
            if fields.get("starting_items")
        }
        worn = {}
        for start, name in starts.items():
            worn[start] = sum(self.warmth.get(item, 0) for item in self._always_in(start))
            felt = temperature + worn[start] - WET_FEELS_COLDER
            if felt <= -HARMLESS_BELOW:
                raise ConversionError(
                    f"{TABLE.name}: {name} begins with clothes of {worn[start]}, which is"
                    f" too little at {temperature} degrees and snow"
                )
        self.report["warmth_of_new_characters"] = worn

    def _always_in(self, treasure: str) -> Iterator[str]:
        for entry in self.old[f"defs/treasure_list/{treasure}.jsonc"]["fields"]["entries"]:
            if entry.get("chance_percent") == 100:
                if "list" in entry:
                    yield from self._always_in(entry["list"])
                elif "item" in entry:
                    yield entry["item"]
