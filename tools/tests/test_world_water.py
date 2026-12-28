import copy
import json
from pathlib import Path
import re
import unittest

from tools.world_conversion import ConversionError, water, weather_world
from tools.world_conversion.weather import _cells
from tools.world_conversion.world import CHUNK, MAPS_FILE, _grid


ROOT = Path(__file__).resolve().parents[2]
TABLE = {
    "kinds": {"calm": "ponds", "dark": "caves"},
    "waters": ["water_lt", "water_still"],
    "shores": ["water_lt_m"],
    "sea_has_at_least": 100,
    "below_ground": "dark",
    "smaller": "calm",
    "planes": {},
    "maps": {},
    "rivers": {"kind": "calm", "narrower_than": 5, "at_least": 6, "places": []},
}
PROTOS = {
    "grass": {"layer": "floor", "image": "grass.101"},
    "water_lt": {"layer": "floor", "image": "water_lt.101", "terrain": ["water"]},
    "water_still": {
        "layer": "floor", "image": "lake.101", "animation": "water_still", "terrain": ["water"]
    },
    "water_lt_m": {"layer": "mask", "image": "water_lt_m.101", "animation": "water_lt_m"},
}


class Small:
    """A map of grass, 96 tiles wide and high, on which a test puts water."""

    def __init__(self, plane="overworld", layer=0):
        self.table = copy.deepcopy(TABLE)
        self.level, self.size, self.first = (plane, layer), 96, 0  # The first chunk.
        self.floor, self.objects, self.protos = {}, [], dict(PROTOS)

    def fill(self, left, top, right, bottom, name="water_lt"):
        for y in range(top, bottom + 1):
            for x in range(left, right + 1):
                self.floor[x, y] = name

    def put(self, name, x, y, **fields):
        self.objects.append((x, y, {"proto": name, **fields}))

    def documents(self):
        plane, layer = self.level
        result = {
            MAPS_FILE: {"maps": [{
                "path": "/here", "plane": plane, "layer": layer, "at": [self.first * CHUNK] * 2,
                "size": [self.size, self.size],
            }]},
            **{
                f"defs/proto/{name}.jsonc": {"type": "proto", "id": name, "fields": fields}
                for name, fields in self.protos.items()
            },
        }
        chunks = range(self.first, self.first + self.size // CHUNK)
        for cx in chunks:
            for cy in chunks:
                cells = {
                    (x, y): self.floor.get((cx * CHUNK + x, cy * CHUNK + y), "grass")
                    for x in range(CHUNK) for y in range(CHUNK)
                }
                result[f"planes/{plane}/layers/{layer}/{cx}_{cy}.jsonc"] = {
                    "plane": plane, "layer": layer, "chunk": [cx, cy],
                    "terrain": {"floor": _grid(cells), "height": "kept"},
                    "objects": [
                        {"at": [x % CHUNK, y % CHUNK], **thing}
                        for x, y, thing in self.objects
                        if (x // CHUNK, y // CHUNK) == (cx, cy)
                    ],
                }
        return result

    def add(self, whole=False):
        self.result = water.add(self.documents(), self.table, whole)
        return self.result

    def at(self, x, y):
        """Return the floor of a tile and the things on it, after `add`."""

        plane, layer = self.level
        path = f"planes/{plane}/layers/{layer}/{x // CHUNK}_{y // CHUNK}.jsonc"
        chunk = {**self.documents(), **self.result.documents}[path]
        cell = x % CHUNK, y % CHUNK
        return [
            _cells(chunk["terrain"]["floor"])[cell],
            *(thing["proto"] for thing in chunk["objects"] if tuple(thing["at"]) == cell),
        ]


class KindTests(unittest.TestCase):
    def test_the_size_tells_a_pond_from_the_sea(self):
        world = Small()
        world.fill(0, 0, 9, 9)
        world.fill(20, 20, 28, 30)  # 99 tiles.
        report = world.add().report
        self.assertEqual((world.at(5, 5), world.at(25, 25)), (["water_lt"], ["water_lt_calm"]))
        self.assertEqual(report["tiles"], {"lively": 100, "calm": 99, "dark": 0})
        self.assertEqual(report["waters"], {"lively": 1, "calm": 1, "dark": 0})

    def test_water_that_touches_at_a_corner_or_across_chunks_is_one(self):
        world = Small()
        world.fill(28, 28, 35, 35)  # 64 tiles in four chunks.
        world.fill(36, 36, 41, 41, "water_still")  # 36 tiles that touch it at a corner.
        world.add()
        self.assertEqual(world.result.documents, {})

    def test_places_left_of_and_above_the_middle(self):
        world = Small()
        world.first = -2
        world.fill(-40, -40, -30, -36)  # 55 tiles in two chunks.
        world.put("water_lt_m", -29, -38)
        report = world.add().report
        self.assertEqual(report["tiles"], {"lively": 0, "calm": 55, "dark": 0})
        self.assertEqual(
            [world.at(-40, -40), world.at(-30, -36), world.at(-29, -38)],
            [["water_lt_calm"], ["water_lt_calm"], ["grass", "water_lt_m_calm"]],
        )

    def test_below_the_ground_and_in_named_planes_it_is_dark(self):
        for plane, layer, planes in (
            ("overworld", -1, {}), ("city", 0, {"city": {"kind": "dark"}})
        ):
            with self.subTest(plane):
                world = Small(plane, layer)
                world.table["planes"] = planes
                world.fill(0, 0, 40, 40)
                world.add()
                self.assertEqual(world.at(40, 40), ["water_lt_dark"])

    def test_a_map_by_hand_comes_first(self):
        world = Small(layer=-1)
        world.table["maps"] = {"here": {"kind": "lively"}}
        world.fill(3, 3, 5, 5)
        self.assertEqual(world.add().documents, {})

    def test_two_maps_cannot_want_different_kinds_for_one_water(self):
        world = Small()
        world.fill(0, 0, 60, 2)
        documents = world.documents()
        (record,) = documents[MAPS_FILE]["maps"]
        documents[MAPS_FILE]["maps"] = [
            {**record, "size": [48, 96]}, {**record, "path": "/there", "at": [48, 0], "size": [48, 96]}
        ]
        world.table["maps"] = {"here": {"kind": "lively"}, "there": {"kind": "dark"}}
        with self.assertRaisesRegex(ConversionError, "two maps want different kinds"):
            water.add(documents, world.table, False)


class RiverTests(unittest.TestCase):
    def setUp(self):
        self.world = Small()
        self.world.fill(0, 0, 19, 95)  # The sea,
        self.world.fill(20, 40, 60, 43)  # a river of four tiles,
        self.world.fill(20, 70, 21, 71)  # and a corner of the coast.
        self.world.table["rivers"]["places"] = [
            {"name": "River", "from": [10, 30], "to": [70, 80]}
        ]

    def test_a_narrow_river_is_calm_and_the_sea_at_its_mouth_is_not(self):
        report = self.world.add().report
        kinds = [self.world.at(x, 41)[0] for x in (12, 19, 20, 60)]
        self.assertEqual(kinds, ["water_lt", "water_lt", "water_lt_calm", "water_lt_calm"])
        self.assertEqual(self.world.at(20, 70), ["water_lt"])
        self.assertEqual(report["rivers"], {"River": 41 * 4})

    def test_a_lake_behind_the_river_counts_by_its_own_size(self):
        self.world.fill(61, 38, 69, 46)  # 81 tiles, too broad for a river.
        self.world.add()
        self.assertEqual(self.world.at(65, 42), ["water_lt_calm"])
        self.world.fill(61, 38, 71, 48)  # 121 tiles.
        self.world.add()
        self.assertEqual(self.world.at(65, 42), ["water_lt"])
        self.assertEqual(self.world.at(40, 42), ["water_lt_calm"])

    def test_only_its_place_counts(self):
        self.world.table["rivers"]["places"][0]["from"] = [30, 30]
        self.world.add()
        self.assertEqual([self.world.at(x, 41)[0] for x in (29, 30)], ["water_lt", "water_lt_calm"])

    def test_water_as_wide_as_the_limit_is_no_river(self):
        self.world.fill(20, 44, 60, 44)
        with self.assertRaisesRegex(ConversionError, "no river at River"):
            self.world.add(whole=True)

    def test_beyond_the_maps_is_open_sea(self):
        self.world.fill(20, 92, 95, 95)
        self.world.table["rivers"]["places"][0].update({"from": [30, 90], "to": [95, 95]})
        self.assertEqual(self.world.add().report["rivers"], {})


class ThingTests(unittest.TestCase):
    def test_placed_water_and_shores_get_the_kind_too(self):
        world = Small()
        world.fill(3, 3, 5, 5)
        world.put("water_still", 6, 3, fields={"name": "well"})
        world.put("water_lt_m", 7, 4, fields={"direction": "south"})
        world.put("water_lt_m", 40, 40)
        result = world.add()
        self.assertEqual(world.at(6, 3), ["grass", "water_still_calm"])
        self.assertEqual(world.at(7, 4), ["grass", "water_lt_m_calm"])
        self.assertEqual(world.at(40, 40), ["grass", "water_lt_m"])
        self.assertEqual(result.report["shores"], {"lively": 1, "calm": 1, "dark": 0})
        self.assertEqual(
            result.documents["defs/proto/water_still_calm.jsonc"]["fields"],
            {
                "layer": "floor", "base": "water_still", "image": "lake_calm.101",
                "animation": "water_still_calm",
            },
        )

    def test_a_shore_takes_the_nearest_water_and_then_the_most(self):
        world = Small()
        world.fill(0, 0, 9, 9)
        world.fill(13, 0, 14, 4)
        for x in (10, 11, 12):
            world.put("water_lt_m", x, 2)
        world.add()
        self.assertEqual(
            [world.at(x, 2)[1] for x in (10, 11, 12)],
            ["water_lt_m", "water_lt_m", "water_lt_m_calm"],
        )

    def test_only_names_change(self):
        world = Small()
        world.fill(3, 3, 5, 5)
        world.put("water_lt", 9, 3, fields={"terrain": ["ground"]}, inventory=[{"proto": "water_lt"}])
        world.put("water_lt_m", 6, 4, fields={"direction": "south"})
        before = world.documents()
        for path, document in world.add().documents.items():
            if "/layers/" in path:
                text = re.sub(r"_(calm|dark)\b", "", json.dumps(document))
                self.assertEqual(json.loads(text), before[path])

    def test_a_picture_of_its_own_would_be_lost(self):
        world = Small()
        world.fill(3, 3, 5, 5)
        world.put("water_lt", 6, 3, fields={"image": "ice.101"})
        with self.assertRaisesRegex(ConversionError, "has a picture of its own"):
            world.add()


class TableTests(unittest.TestCase):
    def test_new_water_needs_a_line(self):
        world = Small()
        world.protos["water_new"] = {"layer": "floor", "image": "new.101", "terrain": ["water"]}
        with self.assertRaisesRegex(ConversionError, "water without a line: .'water_new'"):
            world.add()
        del world.protos["water_new"]
        world.protos["water_new_m"] = {"layer": "mask", "image": "new_m.101"}
        with self.assertRaisesRegex(ConversionError, "water without a line: .'water_new_m'"):
            world.add()

    def test_lines_that_fit_nothing_are_refused(self):
        def world():
            made = Small()
            made.fill(3, 3, 5, 5)
            return made

        changes = (
            ("waters", [*TABLE["waters"], "gone"], "no longer there"),
            ("shores", [*TABLE["shores"], "gone_m"], "no longer there"),
            ("maps", {"gone": {"kind": "calm"}}, "there is no map gone"),
            ("planes", {"gone": {"kind": "calm"}}, "planes without water"),
            ("smaller", "green", "kinds that are not there"),
        )
        world().add(whole=True)
        for part, value, message in changes:
            with self.subTest(part), self.assertRaisesRegex(ConversionError, message):
                wrong = world()
                wrong.table[part] = value
                wrong.add(whole=True)

    def test_a_name_that_is_taken_is_refused(self):
        world = Small()
        world.protos["water_lt_calm"] = {"layer": "item"}
        with self.assertRaisesRegex(ConversionError, "water_lt_calm is there already"):
            world.add()

    def test_names(self):
        self.assertEqual(water.named("lake.101", "calm"), "lake_calm.101")
        for name, expected in (
            ("water_lt_m_calm.121", "water_lt_m.121"), ("lake_dark.101", "lake.101"),
            ("water_still_calm", "water_still"), ("water_dk.101", "water_dk.101"),
            ("wall_dark.101", "wall_dark.101"),
        ):
            self.assertEqual(water.plain(name), expected)

    def test_real_definitions(self):
        """The strip of water in the small world is a pond of real definitions."""

        documents = weather_world.build(ROOT).documents
        result = water.add(documents, is_whole_world=False)
        self.assertGreater(result.report["tiles"]["calm"], 0)
        made = result.documents["defs/proto/water_lt_calm.jsonc"]
        self.assertEqual(
            made["fields"], {"layer": "floor", "base": "water_lt", "image": "water_lt_calm.101"}
        )


if __name__ == "__main__":
    unittest.main()
