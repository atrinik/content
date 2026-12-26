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
from typing import Any, Iterable, Iterator, Mapping, NamedTuple, Optional

from . import ConversionError
from .layout import MAIN_PLANE


TABLE = Path(__file__).with_name("weather.json")
CALENDAR, CLIMATE, AREA = "calendar", "climate", "weather_area"
GROUND = "weather_ground"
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
    }


def object_schema() -> dict[str, Any]:
    """Return the new field that a placed thing can have as well."""

    return {"is_fire": proto_schema()["is_fire"]}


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
    """Return the documents that change. A small world has the calendar, the real one not yet."""

    table = by_hand()
    changed: dict[str, Any] = {}
    areas = _areas(table)
    zones = _Zones(documents, table, areas, is_whole_world)
    changed.update(zones.documents())
    things = _Things(documents, table, is_whole_world)
    changed.update(things.changed)
    changed.update(things.placed({**documents, **changed}))
    of_calendar = ("day_minutes", "year_1_began", "seasons", "months")
    calendar = {name: table["calendar"][name] for name in of_calendar}
    _check_calendar(calendar)
    things.check_clothes(coldest(calendar), table["warmth"]["most"])
    definitions = [
        (CLIMATE, name, {**climate, "effects": dict.fromkeys(EFFECTS, effects)})
        for name, climate in table["climates"].items()
    ]
    definitions += [(AREA, name, fields) for name, fields in areas.items()]
    if not is_whole_world:
        definitions.append(
            (CALENDAR, table["calendar"]["id"], {**calendar, "is_of_the_world": True})
        )
    for kind, name, fields in definitions:
        changed[f"defs/{kind}/{name}.jsonc"] = {
            "format": "tilewright.def/1", "type": kind, "id": name, "fields": fields
        }
    return Weather(
        changed,
        {
            "has_calendar": not is_whole_world,
            "climates": table["climates"],
            "areas": {
                name: {**fields, "maps": zones.maps[name]} for name, fields in areas.items()
            },
            "without_area": {
                name: {"why": why, "maps": zones.without[name]}
                for name, why in table["without_area"].items()
            },
            "most_areas_in_one_view": zones.most_in_view(),
            "ground_of_pictures": {
                picture: value for picture, (value, _) in sorted(things.pictures.items())
            },
            **things.report,
        },
    )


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


class _Things:
    """Says what each ground does with snow and water, what warms, and what burns."""

    def __init__(self, documents: Documents, table: Mapping[str, Any], is_whole_world: bool):
        self.table, self.old = table, documents
        self.changed: dict[str, Any] = {}
        self.used: set[tuple[str, str]] = set()
        self.warmth: dict[str, int] = {}
        self.ground_of: dict[str, str] = {}
        self.pictures: dict[str, tuple[str, str]] = {}
        self.fires: set[str] = set()
        flames = []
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
        }
        if is_whole_world:
            self._check_all_used()

    def placed(self, documents: Documents) -> dict[str, Any]:
        """Look at what is placed with a picture of its own.

        Fountains and the wakes of ships are campfires with other pictures. They warm nobody.
        """

        result = {}
        for path, document in documents.items():
            if "/layers/" not in path:
                continue
            objects = list(document["objects"])
            for index, thing in enumerate(objects):
                own, name = thing.get("fields", {}), thing["proto"]
                if name in self.fires and own.keys() & {"image", "animation"}:
                    objects[index] = {**thing, "fields": {**own, "is_fire": False}}
                    self.report["placed_without_fire"] += 1
                if name in self.ground_of and own.get("image"):
                    self._check_picture(own["image"], self.ground_of[name], f"{name} in {path}")
            if objects != document["objects"]:
                result[path] = {**document, "objects": objects}
        return result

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
