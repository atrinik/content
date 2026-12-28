import copy
from pathlib import Path
import unittest
from unittest import mock

from tools.world_conversion import ConversionError, newcomers, weather, weather_world
from tools.world_conversion.world import CHUNK, MAPS_FILE, _grid


ROOT = Path(__file__).resolve().parents[2]
SMALL = {
    "calendar": weather.by_hand()["calendar"],
    "climates": {
        name: weather.by_hand()["climates"][name] for name in ("mild", "cold", "always_fog")
    },
    "areas": {
        "land": {"name": "Land", "climate": "mild"},
        "town": {"name": "Town", "follows": "land", "is_town": True},
        "peak": {"name": "Peak", "climate": "cold"},
        "mist": {"name": "Mist", "climate": "always_fog"},
    },
    "regions": {"land": "land", "town": "town", "mist": "mist"},
    "without_area": {"strange": "its sky comes later"},
    "strange_calendars": {"dusk": {"why": "strange", "planes": ["other"], "fixed_hour": 18}},
    "rooms": {
        "most_tiles": 40, "floors": ["wood"], "maps": [], "rooms": [], "not_rooms": []
    },
    "at_home_in_snow": {
        "always": ["bear_polar"], "climates": ["cold"], "where_it_is_cold": {"bear": "a reason"}
    },
    "places": [{"regions": ["land"], "from": [1, 0], "to": [1, 0], "area": "peak"}],
    "grounds": {"names": {"grass": "soil", "floor": "hard"}, "definitions": {"earth*": "soil"}},
    "warmth": {
        "most": 30,
        "kinds": {"cloak": {"wool": 10}, "armor": {"leather": 5}},
        "definitions": {"shirt": 8},
        "cold_materials": ["iron"],
    },
    "fires": ["campfire"],
    "not_fires": {"lava_*": "nobody rests there"},
    "open_flames": {"torch": True, "lamp": False},
}


def thing(layer="item", kind="misc", **fields):
    return {"layer": layer, "kind": kind, **fields}


THINGS = {
    "grass": thing("floor", "floor", name="grass", image="grass"),
    "earth1": thing("floor", "floor", name="floor", image="earth"),
    "road": thing("floor", "floor", name="floor", image="road"),
    "wood": thing("floor", "floor", name="floor", image="wood"),
    "wall": thing("wall", "wall", blocks_movement=True),
    "wall_low": thing("wall", "wall"),
    "wall_old": thing("wall", "wall", base="wall"),
    "door": thing(kind="door"),
    "roof": thing("effect", is_roof=True),
    "bear": thing("living", "monster"),
    "bear_polar": thing("living", "monster"),
    "spawn_point": thing("sys", "spawn_point"),
    "pond": thing("floor", "floor", name="floor", image="pond", terrain=["water"]),
    "cloak": thing(kind="cloak", material="wool"),
    "cloak_iron": thing(kind="cloak", base="cloak", material="iron"),
    "cloak_magic": thing(kind="cloak", base="cloak"),
    "shirt": thing(kind="armor", material="leather"),
    "shirt_magic": thing(kind="armor", base="shirt"),
    "vest": thing(kind="armor", material="leather"),
    "campfire": thing(cannot_be_picked_up=True, light={"color": "ff6030"}),
    "lava_1": thing(cannot_be_picked_up=True, light={"color": "ff6030"}),
    "torch": thing(kind="lamp", light={"color": "ff6030"}),
    "lamp": thing(kind="lamp"),
    "hero": thing(kind="player", starting_items="start"),
}


class Small:
    """Maps of 24 tiles in a row, each with a zone of its own unless they share one."""

    def __init__(self):
        self.table, self.things = copy.deepcopy(SMALL), copy.deepcopy(THINGS)
        self.start = [{"list": "more", "chance_percent": 100}, {"item": "cloak", "chance_percent": 5}]
        self.maps, self.zones = [], {}
        self.floors, self.objects = {}, {}  # Both by plane, layer, x and y.
        for region in ("land", "land", "town"):
            self.map(region)

    def map(self, region, sky="open", layer=0, plane="overworld", at=None):
        zone = f"{region}.{sky}"
        at = at or [24 * sum(m["plane"] == plane and m["layer"] == layer for m in self.maps), 0]
        self.zones.setdefault(plane, {})[zone] = {
            "id": zone, "properties": {"region": region, "sky_above": sky}
        }
        path = f"/{region}_{len(self.maps)}"
        self.maps.append(
            {"path": path, "plane": plane, "layer": layer, "at": at, "size": [24, 24], "zone": zone}
        )

    def complete(self):
        """Add something for every line of the lists, as the whole world must have it."""

        self.map("mist", plane="other")
        self.map("strange", plane="another")
        self.floors["overworld", 0, 30, 5] = "wood"
        self.objects["overworld", 0, 31, 5] = {"proto": "bear"}

    def documents(self):
        def definition(kind, name, fields):
            return {"type": kind, "id": name, "fields": fields}

        result = {
            MAPS_FILE: {"maps": self.maps},
            "defs/treasure_list/start.jsonc": definition("treasure_list", "start", {"entries": self.start}),
            "defs/treasure_list/more.jsonc": definition(
                "treasure_list", "more", {"entries": [{"item": "shirt", "chance_percent": 100}]}
            ),
        }
        for name, fields in self.things.items():
            result[f"defs/proto/{name}.jsonc"] = definition("proto", name, fields)
        for plane, zones in self.zones.items():
            result[f"planes/{plane}/zones.jsonc"] = {"zones": list(zones.values())}
        cells = {}
        for item in self.maps:
            (left, top), (width, height) = item["at"], item["size"]
            for y in range(top, top + height):
                for x in range(left, left + width):
                    path = f"planes/{item['plane']}/layers/{item['layer']}/{x // CHUNK}_{y // CHUNK}.jsonc"
                    cells.setdefault(path, {})[x % CHUNK, y % CHUNK] = item["zone"]
        for path, found in cells.items():
            names = sorted(set(found.values()))
            rows = [
                "".join(str(names.index(found[x, y])) if (x, y) in found else "." for x in range(CHUNK))
                for y in range(CHUNK)
            ]
            grid = {"palette": {str(index): name for index, name in enumerate(names)}, "rows": rows}
            _, plane, _, layer, name = path.split("/")
            chunk = [int(number) for number in name.removesuffix(".jsonc").split("_")]
            result[path] = {
                "plane": plane, "layer": int(layer), "chunk": chunk,
                "terrain": {"zone": grid, "height": "kept"}, "objects": [],
            }
        floors = {}
        for (plane, layer, x, y), name in self.floors.items():
            path = f"planes/{plane}/layers/{layer}/{x // CHUNK}_{y // CHUNK}.jsonc"
            floors.setdefault(path, {})[x % CHUNK, y % CHUNK] = name
        for path, found in floors.items():
            result[path]["terrain"]["floor"] = _grid(found)
        for (plane, layer, x, y), item in self.objects.items():
            path = f"planes/{plane}/layers/{layer}/{x // CHUNK}_{y // CHUNK}.jsonc"
            result[path]["objects"].append({"at": [x % CHUNK, y % CHUNK], **item})
        return result

    def add(self, whole=False):
        with mock.patch.object(weather, "by_hand", lambda: self.table):
            return weather.add(self.documents(), is_whole_world=whole)

    def zone_at(self, documents, x, y=0, layer=0, plane="overworld"):
        path = f"planes/{plane}/layers/{layer}/{x // CHUNK}_{y // CHUNK}.jsonc"
        found = {**self.documents(), **documents}
        grid = found[path]["terrain"]["zone"]
        name = grid["palette"][grid["rows"][y % CHUNK][x % CHUNK]]
        (zone,) = (z for z in found[f"planes/{plane}/zones.jsonc"]["zones"] if z["id"] == name)
        return zone


class AreaTests(unittest.TestCase):
    def setUp(self):
        self.world = Small()

    def area_at(self, x, **where):
        zone = self.world.zone_at(self.world.add().documents, x, **where)
        return zone["properties"].get("weather_area")

    def test_a_place_gets_an_area_of_its_own_out_of_a_zone(self):
        found = [self.area_at(x) for x in (0, 23, 24, 47, 48)]
        self.assertEqual(found, ["land", "land", "peak", "peak", "town"])
        result = self.world.add().documents
        self.assertEqual(self.world.zone_at(result, 24)["id"], "land.open.peak")
        records = [item["zone"] for item in result[MAPS_FILE]["maps"]]
        self.assertEqual(records, ["land.open", "land.open.peak", "town.open"])
        for path, document in result.items():
            if "/layers/" in path:
                self.assertEqual(document["terrain"]["height"], "kept")

    def test_a_place_only_counts_for_its_regions_and_the_main_plane(self):
        self.world.table["places"][0]["regions"] = ["town"]
        self.assertEqual(self.area_at(24), "land")
        self.world.map("town", plane="other", at=[24, 0])
        self.world.table["places"][0]["from"] = [0, 0]
        self.assertEqual(self.area_at(24, plane="other"), "town")

    def test_cellars_and_closed_rooms_have_no_weather_but_fog_can_be_everywhere(self):
        self.world.map("land", layer=-1, sky="linked")
        self.world.map("town", sky="sealed")
        self.world.map("mist", plane="other", sky="sealed")
        self.world.map("nobody_knows_it", plane="closed", sky="sealed")
        self.assertIsNone(self.area_at(0, layer=-1))
        self.assertIsNone(self.area_at(72))
        self.assertEqual(self.area_at(0, plane="other"), "mist")
        self.assertIsNone(self.area_at(0, plane="closed"))

    def test_an_outdoor_zone_needs_an_area_or_a_reason(self):
        self.world.map("strange", plane="other")
        result = self.world.add()
        self.assertEqual(result.report["without_area"]["strange"]["maps"], 1)
        self.world.map("new", plane="another")
        with self.assertRaisesRegex(ConversionError, "/new_4 is under the open sky"):
            self.world.add()

    def test_an_area_that_follows_has_the_climate_of_the_other(self):
        fields = self.world.add().documents["defs/weather_area/town.jsonc"]["fields"]
        self.assertEqual((fields["climate"], fields["follows"]), ("mild", "land"))
        for wrong in ({"follows": "town"}, {"follows": "gone"}, {"follows": "land", "climate": "cold"}, {}):
            with self.subTest(wrong), self.assertRaisesRegex(ConversionError, "extra needs a climate"):
                self.world.table["areas"]["extra"] = {"name": "Extra", **wrong}
                self.world.add()

    def test_at_most_eight_areas_are_near_each_other(self):
        def lay(count, apart):
            self.world = Small()
            for index in range(count):
                name = f"area{index}"
                self.world.table["areas"][name] = {"name": name, "climate": "mild"}
                self.world.table["regions"][name] = name
                self.world.map(name, plane="many", at=[index % 3 * apart, index // 3 * apart])
            return self.world.add().report["most_areas_in_one_view"]

        self.assertEqual(lay(8, 24), 8)
        self.assertEqual(lay(9, 5 * CHUNK), 3)  # Those of the three other maps.
        with self.assertRaisesRegex(ConversionError, "9 areas near"):
            lay(9, 24)

    def test_a_chunk_without_an_area_sees_those_on_both_sides(self):
        for index in range(9):  # Five on the left and four on the right, four chunks apart.
            name = f"area{index}"
            self.world.table["areas"][name] = {"name": name, "climate": "mild"}
            self.world.table["regions"][name] = name
            at = [index // 5 * 4 * CHUNK, index % 5 * CHUNK]
            self.world.map(name, plane="many", at=at)
        with self.assertRaisesRegex(ConversionError, "9 areas near chunk 2,2"):
            self.world.add()

    def test_all_effects_are_on_and_only_the_real_world_has_strange_calendars(self):
        self.world.complete()
        for whole in (True, False):
            result = self.world.add(whole)
            self.assertEqual(result.report["calendars"], ["dusk", "world"] if whole else ["world"])
            self.assertTrue(result.documents["defs/calendar/world.jsonc"]["fields"]["is_of_the_world"])
            effects = result.documents["defs/climate/cold.jsonc"]["fields"]["effects"]
            self.assertEqual(effects, dict.fromkeys(weather.EFFECTS, True))

    def test_nobody_calls_the_weather_of_the_desert_or_of_everlink(self):
        areas = {
            name: fields["climate"]
            for name, fields in weather._areas(weather.by_hand()).items()
            if weather.by_hand()["climates"][fields["climate"]].get("cannot_be_called")
        }
        self.assertEqual(set(areas.values()), {"dry", "clear"})
        self.assertEqual(areas["everlink"], "clear")

    def test_a_strange_calendar_counts_the_same_days(self):
        self.world.complete()
        documents = self.world.add(whole=True).documents
        usual, own = (documents[f"defs/calendar/{name}.jsonc"]["fields"] for name in ("world", "dusk"))
        del usual["is_of_the_world"]
        self.assertEqual(own, {**usual, "planes": ["other"], "fixed_hour": 18})
        self.world.table["strange_calendars"]["dusk"]["planes"] = ["gone"]
        with self.assertRaisesRegex(ConversionError, "dusk is for gone, which is no plane"):
            self.world.add(whole=True)

    def test_the_lists_name_nothing_that_is_not_there(self):
        self.world.complete()
        self.world.add(whole=True)
        elsewhere = {**SMALL["places"][0], "from": [9, 9], "to": [9, 9]}
        for change, what in (
            (lambda table: table["regions"].update(gone="land"), "regions that nothing has"),
            (lambda table: table["without_area"].update(gone="why"), "regions without area"),
            (lambda table: table["places"].append(elsewhere), "places"),
            (lambda table: table["areas"].update(gone={"name": "Gone", "climate": "mild"}), "areas that"),
            (lambda table: table["climates"].update(gone=table["climates"]["mild"]), "climates without area"),
            (lambda table: table["fires"].append("gone"), "fires that"),
            (lambda table: table["rooms"]["maps"].append("gone"), "maps of rooms"),
            (lambda table: table["rooms"]["rooms"].append("gone 1,1"), "no map gone"),
            (lambda table: table["rooms"]["rooms"].append("land_0 1,1"), "do not close in the room"),
            (lambda table: table["rooms"]["not_rooms"].append("land_0 1,1"), "do not close in the room"),
            (lambda table: table["rooms"]["rooms"].append("land_0"), "land_0 is no map and tile"),
            (lambda table: table["rooms"]["rooms"].append("land_0 24,1"), "land_0 24,1 is outside of its map"),
            (lambda table: table["rooms"]["floors"].append("gone*"), "floors of rooms"),
            (lambda table: table["at_home_in_snow"]["climates"].append("gone"), "climates that are not there"),
            (lambda table: table["at_home_in_snow"]["where_it_is_cold"].update(bear_polar="why"), "nowhere in the cold"),
            (lambda table: table["at_home_in_snow"]["always"].append("gone"), "at home that"),
            (lambda table: table["at_home_in_snow"]["where_it_is_cold"].update(lamp="why"), "lamp is no creature"),
            (lambda table: table["grounds"]["names"].update(gone="soil"), "ground names"),
            (lambda table: table["warmth"]["definitions"].update(gone=1), "warmth that"),
        ):
            with self.subTest(what):
                self.world.table = copy.deepcopy(SMALL)
                change(self.world.table)
                with self.assertRaisesRegex(ConversionError, what):
                    self.world.add(whole=True)


class RoomTests(unittest.TestCase):
    """A room of 4 by 3 tiles with its walls, over the border of two chunks and two zones."""

    def setUp(self):
        self.world = Small()
        self.world.table["places"][0]["from"] = self.world.table["places"][0]["to"] = [9, 9]
        self.build(29, 2)

    def build(self, left, top, floor="wood", plane="overworld", layer=0):
        for x in range(left, left + 6):
            for y in range(top, top + 5):
                self.world.floors[plane, layer, x, y] = floor
                if x in (left, left + 5) or y in (top, top + 4):
                    self.world.objects[plane, layer, x, y] = {"proto": "wall_old"}
        self.world.objects[plane, layer, left, top + 1] = {"proto": "door"}
        for x in range(left - 3, left):
            self.world.floors[plane, layer, x, top + 1] = "road"

    def inside(self, **where):
        result = self.world.add().documents
        return {
            (x, y)
            for x in range(24, 48)
            for y in range(10)
            if "weather_area" not in self.world.zone_at(result, x, y, **where)["properties"]
        }

    ROOM = {(x, y) for x in range(30, 34) for y in range(3, 6)}

    def test_no_weather_falls_into_a_room_without_a_roof(self):
        self.assertEqual(self.inside(), self.ROOM)
        result = self.world.add()
        self.assertEqual(result.report["rooms"], {"land": 12})
        zone = self.world.zone_at(result.documents, 31, 4)
        self.assertEqual(zone["id"], "land.open.without_weather")
        self.assertEqual(zone["properties"], {"region": "land", "sky_above": "open"})

    def test_a_room_with_a_roof_or_an_upper_floor_is_left_alone(self):
        for x, y in self.ROOM - {(30, 3)}:
            self.world.objects["overworld", 0, x, y] = {"proto": "roof"}
        self.assertEqual(self.inside(), self.ROOM)  # One hole is enough.
        self.world.map("land", layer=1, at=[24, 0])
        self.world.floors["overworld", 1, 30, 3] = "road"
        self.assertEqual(self.inside(), set())

    def test_a_gap_or_a_low_wall_lets_the_weather_in(self):
        for change in (None, {"proto": "wall_low"}):
            self.world.objects["overworld", 0, 29, 3] = change or {"proto": "torch"}
            self.assertEqual(self.inside(), set())

    def test_a_courtyard_is_no_room(self):
        self.world.floors["overworld", 0, 31, 4] = "grass"
        self.assertEqual(self.inside(), set())
        self.world.table["rooms"]["rooms"] = ["land_1 8,4"]  # By hand it is one.
        self.assertEqual(self.inside(), self.ROOM)
        self.assertEqual(self.world.add().report["rooms"], {"land_1 8,4": 12})

    def test_what_is_no_room_by_hand_or_too_large_keeps_its_weather(self):
        self.world.table["rooms"]["not_rooms"] = ["land_1 8,4"]
        self.assertEqual(self.inside(), set())
        self.world.table["rooms"].update(not_rooms=[], most_tiles=11)
        self.assertEqual(self.inside(), set())

    def test_upper_floors_are_only_rooms_by_hand(self):
        self.world.map("land", layer=1, at=[24, 0])
        self.build(29, 2, layer=1)
        self.assertEqual(self.inside(layer=1), set())
        self.world.table["rooms"]["rooms"] = ["land_3 8,4"]
        self.assertEqual(self.inside(layer=1), self.ROOM)

    def test_a_floor_that_is_a_thing_belongs_to_the_room(self):
        self.world.things["tiles"] = {**self.world.things["wood"], "base": "wood"}
        del self.world.things["tiles"]["layer"]
        for x in (31, 32):
            del self.world.floors["overworld", 0, x, 4]
            self.world.objects["overworld", 0, x, 4] = {"proto": "tiles"}
        self.world.table["rooms"]["floors"].append("tiles")
        self.assertEqual(self.inside(), self.ROOM)
        self.world.objects["overworld", 0, 31, 4] = {"proto": "grass"}  # And so does a wrong one.
        self.assertEqual(self.inside(), set())

    def test_a_wall_that_blocks_nobody_closes_nothing(self):
        self.world.objects["overworld", 0, 29, 3] = {"proto": "wall_old", "fields": {"blocks_movement": False}}
        self.assertEqual(self.inside(), set())

    def test_a_whole_map_can_be_a_room(self):
        self.world.table["rooms"]["maps"] = ["land_1"]
        self.assertEqual(self.inside(), {(x, y) for x in range(24, 48) for y in range(10)})
        self.assertEqual(self.world.add().report["rooms"], {"land_1": 24 * 24})


class ThingTests(unittest.TestCase):
    def setUp(self):
        self.world = Small()

    def field(self, name, field):
        found = {**self.world.documents(), **self.world.add().documents}
        return found[f"defs/proto/{name}.jsonc"]["fields"].get(field)

    def test_each_ground_says_what_snow_does_there(self):
        grounds = {"grass": "soil", "earth1": "soil", "road": "hard", "pond": "water", "cloak": None}
        for name, value in grounds.items():
            self.assertEqual(self.field(name, "weather_ground"), value, name)
        self.world.things["moss"] = thing("floor", "floor", name="moss")
        with self.assertRaisesRegex(ConversionError, "what snow does on moss"):
            self.world.add()

    def test_grounds_that_look_the_same_take_snow_the_same_way(self):
        self.world.things["road2"] = thing("floor", "floor", name="grass", image="road")
        with self.assertRaisesRegex(ConversionError, "looks like road"):
            self.world.add()

    def test_warmth_comes_from_kind_and_material_or_by_hand(self):
        warmth = {"cloak": 10, "cloak_magic": 10, "vest": 5, "shirt": 8, "shirt_magic": 8}
        for name, warm in {**warmth, "cloak_iron": None, "road": None}.items():
            self.assertEqual(self.field(name, "warmth"), warm, name)
        self.world.things["cloak_new"] = thing(kind="cloak", material="moonlight")
        with self.assertRaisesRegex(ConversionError, "how warm cloak_new of moonlight"):
            self.world.add()

    def test_clothes_are_neither_too_warm_nor_too_thin_to_begin_with(self):
        self.assertEqual(self.world.add().report["warmth_of_new_characters"], {"start": 8})
        self.world.table["warmth"]["most"] = 9
        with self.assertRaisesRegex(ConversionError, "warmer than 9: .*cloak"):
            self.world.add()
        self.world.table["warmth"].update(most=30, definitions={"shirt": 7})
        with self.assertRaisesRegex(ConversionError, "hero begins with clothes of 7"):
            self.world.add()

    def test_a_fire_with_the_picture_of_water_warms_nobody(self):
        documents = self.world.documents()
        path = "planes/overworld/layers/0/1_0.jsonc"  # Its zone changes, too.
        documents[path]["objects"] = [
            {"at": [0, 0], "proto": "campfire", "fields": {"animation": "stream"}},
            {"at": [1, 0], "proto": "campfire", "fields": {"name": "warm fire"}},
            {"at": [2, 0], "proto": "vest", "fields": {"image": "stream"}},
        ]
        with mock.patch.object(self.world, "documents", lambda: documents):
            result = self.world.add()
        self.assertEqual(result.report["placed_without_fire"], 1)
        self.assertEqual(
            [item["fields"] for item in result.documents[path]["objects"]],
            [{"animation": "stream", "is_fire": False}, {"name": "warm fire"}, {"image": "stream"}],
        )
        self.assertEqual(self.world.zone_at(result.documents, 47)["id"], "land.open.peak")

    def test_a_placed_floor_with_another_picture_is_checked_as_well(self):
        documents = self.world.documents()
        floor = {"at": [0, 0], "proto": "road", "fields": {"image": "new"}}
        documents["planes/overworld/layers/0/0_0.jsonc"]["objects"] = [floor]
        with mock.patch.object(self.world, "documents", lambda: documents):
            self.assertEqual(self.world.add().report["ground_of_pictures"]["new"], "hard")
            floor["fields"]["image"] = "grass"
            with self.assertRaisesRegex(ConversionError, "road in .* looks like grass"):
                self.world.add()

    def test_creatures_that_are_at_home_in_snow(self):
        self.assertTrue(self.field("bear_polar", "is_at_home_in_snow"))
        self.assertIsNone(self.field("bear", "is_at_home_in_snow"))
        spawn = {"proto": "spawn_point", "inventory": [{"proto": "bear", "fields": {"level": 3}}, {"proto": "lamp"}]}
        for x in (1, 25):  # Where it is mild, and in the cold.
            self.world.objects["overworld", 0, x, 0] = spawn
        self.world.objects["overworld", 0, 26, 0] = {"proto": "bear"}
        result = self.world.add()
        self.assertEqual(result.report["at_home_where_it_is_cold"], {"bear": 2})
        found = {**self.world.documents(), **result.documents}
        mild, cold, bear = found["planes/overworld/layers/0/0_0.jsonc"]["objects"]
        self.assertEqual(mild["inventory"], spawn["inventory"])
        self.assertEqual(cold["inventory"][0]["fields"], {"level": 3, "is_at_home_in_snow": True})
        self.assertEqual(cold["inventory"][1], {"proto": "lamp"})
        self.assertEqual(bear["fields"], {"is_at_home_in_snow": True})

    def test_fires_and_open_flames(self):
        self.assertTrue(self.field("campfire", "is_fire"))
        self.assertIsNone(self.field("lava_1", "is_fire"))
        self.assertIsNone(self.field("torch", "is_fire"))
        self.assertTrue(self.field("torch", "is_open_flame"))
        self.assertIsNone(self.field("lamp", "is_open_flame"))
        self.world.things["hearth"] = self.world.things["campfire"]
        with self.assertRaisesRegex(ConversionError, "whether hearth warms"):
            self.world.add()
        self.world.things["hearth"] = thing(kind="lamp")
        with self.assertRaisesRegex(ConversionError, "rain puts out hearth"):
            self.world.add()


class RealTableTests(unittest.TestCase):
    def test_the_coldest_hour_in_brynknot(self):
        # -7 is what decision 0010 of the server says.
        self.assertEqual(weather.coldest(weather.by_hand()["calendar"]), -7)
        self.assertEqual(weather.coldest(weather.by_hand()["calendar"], -22), -29)

    def test_whom_the_effects_leave_alone(self):
        areas = weather.by_hand()["areas"]
        self.assertTrue(areas["deserted_island"]["is_gentle"])  # Where everybody begins.
        self.assertEqual([name for name, area in areas.items() if area.get("is_gentle")], ["deserted_island"])

    def test_clothes_of_the_tailor_are_enough_for_a_night_in_the_mountains(self):
        table, clothes = weather.by_hand(), newcomers.by_hand()["tailor"]["clothes"]
        warmth = sum(table["warmth"]["definitions"][name] for name in clothes)
        trousers = table["warmth"]["kinds"]["pants"]["soft_leather"]
        self.assertEqual(warmth + trousers, table["warmth"]["most"])
        # Falling snow takes 5 degrees more. From a cold of 50, 10 for each degree, it does harm.
        night = weather.coldest(table["calendar"], table["climates"]["cold"]["warmer"])
        self.assertLess(-10 * (night + table["warmth"]["most"] - 5), 50)
        self.assertLess(-10 * (weather.coldest(table["calendar"]) + 8 - 5), 50)  # A new character in Brynknot.

    def test_everlink_is_always_a_dry_summer_evening(self):
        table = weather.by_hand()
        sky, climate = table["strange_calendars"]["everlink"], table["climates"]["clear"]
        self.assertEqual(table["areas"]["everlink"]["climate"], "clear")
        self.assertEqual(table["calendar"]["months"][sky["fixed_month"] - 1]["name"], "Highsun")
        self.assertEqual(sky["fixed_hour"], 17)
        self.assertFalse(any([*climate["spell_percent"].values(), *climate["fog_percent"].values()]))

    def test_the_small_world_has_all_that_the_weather_needs(self):
        world = weather_world.build(ROOT).documents
        zones = {zone["name"]: zone for zone in world["planes/overworld/zones.jsonc"]["zones"]}
        areas = {name: zone["properties"].get("weather_area") for name, zone in zones.items()}
        self.assertEqual(areas, {"Mild": "brynknot", "Cold": "giant_mountains", "Cave": None})
        self.assertTrue(world["defs/calendar/world.jsonc"]["fields"]["is_of_the_world"])
        self.assertTrue(all(world["defs/climate/cold.jsonc"]["fields"]["effects"].values()))
        grounds, lies = set(), set()
        for path, document in world.items():
            if path.startswith("planes/overworld/layers/"):
                lies |= {item["proto"] for item in document["objects"]}
                for name in document["terrain"]["floor"]["palette"].values():
                    grounds.add(world[f"defs/proto/{name}.jsonc"]["fields"]["weather_ground"])
        # No ground of the game is a path through snow any more.
        self.assertEqual(grounds, set(weather.GROUNDS) - {"path"})
        fields = [world[f"defs/proto/{name}.jsonc"]["fields"] for name in lies]
        for field in ("warmth", "is_fire", "is_open_flame", "is_roof"):
            self.assertTrue(any(item.get(field) for item in fields), field)


if __name__ == "__main__":
    unittest.main()
