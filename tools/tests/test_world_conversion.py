import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from tools.world_conversion import ConversionError
from tools.world_conversion.__main__ import convert
from tools.world_conversion.compare import compare
from tools.world_conversion.source import load_maps, load_prototypes
from tools.world_conversion.world import Builder, write


ARCHETYPES = """Object grass
layer 1
type 71
end
Object roof
layer 1
type 71
z 50
end
Object Bridge.101
layer 5
end
Object chest
layer 3
type 122
end
Object gem
layer 3
end
Object stairs_down
layer 3
type 66
hp -1
sp -1
last_heal 10
end
Object stairs_up
layer 3
type 66
hp -1
sp -1
last_heal 9
end
Object exit
layer 3
type 66
hp -1
sp -1
end
Object invis_exit
layer 0
type 66
hp -1
sp -1
end
Object mat
layer 1
type 66
sub_type 255
hp -1
sp -1
end
Object event_obj
type 118
end
Object ogre
layer 6
name first
name ogre
arch gem
end
end
More
Object ogre_b
layer 6
x 1
end
"""
ARTIFACTS = """# Comment
Allowed none
chance 5
artifact ruby
def_arch gem
Object
name ruby
msg
end
endmsg
arch event_obj
end
end
"""


def header(width=2, height=2, **fields):
    lines = ["arch map", "name Test", f"width {width}", f"height {height}", "region isle"]
    return "\n".join([*lines, *(f"{k} {v}" for k, v in fields.items()), "end", ""])


def thing(archetype, x=0, y=0, /, *inside, **fields):
    lines = [f"arch {archetype}", f"x {x}", f"y {y}", *(f"{k} {v}" for k, v in fields.items())]
    return "\n".join([*lines, ""]) + "".join(inside) + "end\n"


class WorldConversionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "content"
        self.add("arch/all.arc", ARCHETYPES)
        self.add("arch/all.art", ARTIFACTS)

    def add(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    def add_map(self, path, *things, **fields):
        self.add("maps/" + path, header(**fields) + "".join(things))

    def convert(self):
        self.maps, self.prototypes = load_maps(self.root), load_prototypes(self.root)
        return Builder(self.maps, self.prototypes).build()

    def objects(self, world, plane="overworld", layer=0, chunk="0_0"):
        path = f"planes/{plane}/layers/{layer}/{chunk}.jsonc"
        return world.documents[path]["objects"]

    def test_neighbours_and_levels_join_at_their_numbered_place(self):
        self.add_map("isle/world_3_4")
        self.add_map("isle/world_4_4")
        self.add_map("isle/world_3_4_-1")
        self.add_map("isle/house", tile_path_9="/isle/attic")
        self.add_map("isle/attic", tile_path_10="house")
        records = self.convert().documents["classic-maps.json"]["maps"]
        self.assertEqual(
            {r["path"]: (r["plane"], r["layer"], r["at"]) for r in records},
            {
                "/isle/attic": ("isle.attic", 0, [0, 0]),
                "/isle/house": ("isle.attic", -1, [0, 0]),
                "/isle/world_3_4": ("overworld", 0, [6, 8]),
                "/isle/world_3_4_-1": ("overworld", -1, [6, 8]),
                "/isle/world_4_4": ("overworld", 0, [8, 8]),
            },
        )

    def test_a_missing_or_one_way_neighbour_is_refused(self):
        self.add_map("a", tile_path_2="/b")
        with self.assertRaisesRegex(ConversionError, "neighbour b is not converted"):
            self.convert()
        self.add_map("b")
        with self.assertRaisesRegex(ConversionError, "does not link back"):
            self.convert()

    def test_overlapping_maps_are_refused(self):
        # c lies left of b, but b is wider than the map above it.
        self.add_map("a", tile_path_2="/b", tile_path_3="/c")
        self.add_map("b", tile_path_4="/a", tile_path_3="/d")
        self.add_map("c", tile_path_1="/a", width=4)
        self.add_map("d", tile_path_1="/b")
        with self.assertRaisesRegex(ConversionError, "overlaps"):
            self.convert()

    def test_a_loop_continues_through_portals(self):
        ring = {"a": ("b", "c"), "b": ("c", "a"), "c": ("a", "b")}
        for name, (east, west) in ring.items():
            self.add_map(
                name,
                thing("grass"),
                height=1,
                tile_path_2="/" + east,
                tile_path_4="/" + west,
            )
        with self.assertRaisesRegex(ConversionError, "does not fit"):
            self.convert()
        for module in ("layout", "compare"):
            patch = mock.patch(f"tools.world_conversion.{module}.LOOP", set(ring))
            patch.start()
            self.addCleanup(patch.stop)
        world = self.convert()
        portals = [
            (item["at"], item["portal"]["at"])
            for path in world.documents
            if "/layers/" in path
            for item in world.documents[path]["objects"]
        ]
        # The maps lie at -2, 0 and 2; -3 and 4 are the tiles beyond the ends.
        self.assertCountEqual(portals, [([29, 0], [3, 0]), ([4, 0], [-2, 0])])
        output = self.check_written(world)
        path = output / "planes/overworld/layers/0/0_0.jsonc"
        chunk = json.loads(path.read_text(encoding="utf-8"))
        chunk["objects"][0]["portal"]["at"] = [4, 0]
        path.write_text(json.dumps(chunk), encoding="utf-8")
        with self.assertRaisesRegex(ConversionError, "ends of the loop"):
            compare(output, self.maps, self.prototypes, world.findings)

    def test_exits_become_portals(self):
        self.add_map(
            "world_0_0",
            thing("exit", 0, 0, slaying="/cellar", hp=1, sp=0),
            thing("exit", 1, 0, slaying="cellar"),
            thing("stairs_down", 0, 1),
            thing("exit", 1, 1, hp=0, sp=1),
        )
        self.add_map("world_0_0_-1", thing("stairs_up", 0, 1, xrays=1, direction=7))
        self.add_map("cellar", enter_x=1, enter_y=1)
        world = self.convert()
        self.assertEqual(
            [item["portal"] for item in self.objects(world)],
            [
                {"plane": "cellar", "layer": 0, "at": [1, 0]},
                {"plane": "cellar", "layer": 0, "at": [1, 1]},
                {"layer": -1, "at": [0, 1]},
                {"layer": 0, "at": [0, 1]},
            ],
        )
        # Going up, stairs facing west land one step to the east.
        self.assertEqual(
            self.objects(world, layer=-1)[0]["portal"], {"layer": 0, "at": [1, 1]}
        )
        self.assertEqual(world.findings, ())
        self.check_written(world)

    def test_stairs_without_a_level_use_their_coordinates(self):
        self.add_map("a", thing("stairs_down", 0, 0, hp=1, sp=1))
        world = self.convert()
        self.assertEqual(self.objects(world)[0]["portal"], {"layer": 0, "at": [1, 1]})
        self.assertEqual(world.findings, ())
        self.check_written(world)

    def test_mats_pair_only_when_the_choice_is_clear(self):
        self.add_map("a", thing("mat", 0, 0), thing("mat", 3, 0), width=20)
        world = self.convert()
        self.assertEqual(
            [item["portal"]["at"] for item in self.objects(world)], [[3, 0], [0, 0]]
        )
        self.add_map("a", *(thing("mat", x, 0) for x in (0, 3, 6)), width=20)
        world = self.convert()
        self.assertEqual(
            [item.get("portal", {}).get("at") for item in self.objects(world)],
            [[3, 0], None, [3, 0]],
        )
        self.assertEqual(
            [finding.kind for finding in world.findings],
            ["exit: several exits nearby to pair with"],
        )

    def test_unclear_exits_are_listed(self):
        script = "arch event_obj\nend\n"
        self.add_map(
            "a",
            thing("exit", 0, 0),
            thing("exit", 1, 0, script),
            thing("exit", 0, 1, slaying="/random/"),
            thing("stairs_down", 1, 1),
            thing("exit", 1, 1, slaying="/gone"),
            thing("chest", 1, 1, "arch exit\nend\n"),
        )
        world = self.convert()
        self.assertEqual(
            sorted(finding.kind for finding in world.findings),
            [
                "exit: inside another object",
                "exit: leads to a map that does not exist",
                "exit: no destination",
                "exit: random dungeon, closed for now",
                "exit: run by a script",
                "exit: stairs with nothing above or below",
            ],
        )
        self.assertFalse(any("portal" in item for item in self.objects(world)))
        self.check_written(world)

    def test_plain_ground_is_terrain_and_everything_else_an_object(self):
        self.add_map(
            "a",
            thing("grass", 0, 0, z=-4),
            thing("gem", 0, 0),
            thing("roof", 1, 0),
            thing("grass", 0, 1, name="Lawn"),
            thing("gem", 1, 1),
            thing("grass", 1, 1),
        )
        world = self.convert()
        chunk = world.documents["planes/overworld/layers/0/0_0.jsonc"]
        self.assertEqual(chunk["terrain"]["floor"]["rows"][0][:3], "!#.")
        self.assertEqual(chunk["terrain"]["floor"]["rows"][1][:2], "..")
        self.assertEqual(chunk["terrain"]["height"]["rows"][0][:2], [-4, 50])
        self.assertEqual(
            [item["proto"] for item in chunk["objects"]],
            ["gem", "grass", "gem", "grass"],
        )
        self.check_written(world)

    def test_objects_keep_their_elevation(self):
        self.add_map(
            "a",
            # A named floor cannot be terrain, but it raises the ground.
            thing("grass", 0, 0, name="Shop", z=30),
            thing("gem", 0, 0, z=5),
            # Water below a bridge on the next sub-layer.
            thing("grass", 1, 0, z=-10),
            thing("grass", 1, 0, z=20, sub_layer=1),
            thing("gem", 1, 0),
            thing("gem", 1, 0, sub_layer=1),
            thing("Bridge.101", 1, 0),
        )
        world = self.convert()
        chunk = world.documents["planes/overworld/layers/0/0_0.jsonc"]
        self.assertEqual(chunk["terrain"]["height"]["rows"][0][:2], [30, 20])
        self.assertEqual(
            [(item["proto"], item.get("z", 0)) for item in chunk["objects"]],
            [
                ("grass", 0),
                ("gem", 5),
                ("grass", -30),
                ("grass", 0),
                ("gem", -20),
                ("gem", 0),
                ("bridge.101", -30),
            ],
        )
        self.check_written(world)

    def test_definitions_keep_parts_contents_and_bases(self):
        self.add_map("a", thing("ruby"), thing("Bridge.101", 1, 1))
        world = self.convert()
        fields = {
            name: world.documents[f"defs/proto/{name}.jsonc"]["fields"]
            for name in ("ruby", "ogre", "ogre_b", "bridge.101")
        }
        self.assertEqual(
            fields["ruby"],
            {
                "layer": "item",
                "base": "gem",
                "artifact": {"Allowed": "none", "chance": "5"},
                "carries": [{"proto": "event_obj"}],
                "classic": {"name": "ruby", "msg": "end\n"},
            },
        )
        self.assertEqual(fields["ogre"]["classic"]["name"], "ogre")
        self.assertEqual(fields["ogre"]["carries"], [{"proto": "gem"}])
        self.assertEqual(fields["ogre_b"]["part_of"], "ogre")
        self.assertNotIn("part_of", fields["bridge.101"])
        self.check_written(world)

    def test_unknown_settings_archetypes_and_repeats_are_refused(self):
        self.add_map("a", thing("dragon"))
        with self.assertRaisesRegex(ConversionError, "unknown archetype.*dragon"):
            self.convert()
        self.add("maps/a", header(gravity=2))
        with self.assertRaises(ConversionError):
            self.convert()
        self.add("maps/a", header() + "arch gem\nx 0\nx 1\nend\n")
        with self.assertRaises(ConversionError):
            self.convert()

    def test_unknown_artifact_settings_are_refused(self):
        self.add("arch/all.art", "luck 3\n" + ARTIFACTS)
        self.add_map("a")
        with self.assertRaisesRegex(ConversionError, "luck 3"):
            self.convert()

    def test_only_an_earlier_conversion_is_replaced(self):
        self.add_map("a", thing("gem"))
        output = self.root.parent / "output"
        convert(self.root, output, None)
        (output / "world" / "stale").touch()
        convert(self.root, output, None)
        self.assertFalse((output / "world" / "stale").exists())
        (output / "report.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ConversionError, "not a conversion"):
            convert(self.root, output, None)
        self.assertTrue((output / "world" / "world.jsonc").exists())

    def test_the_comparison_notices_wrong_portals_and_zones(self):
        self.add_map(
            "world_0_0",
            thing("exit", 0, 0, slaying="/cellar", hp=1, sp=0),
            thing("exit", 1, 0, hp=0, sp=1),
            thing("stairs_down", 0, 1),
        )
        self.add_map("world_0_0_-1")
        self.add_map("cellar")
        world = self.convert()
        output = self.check_written(world)
        path = output / "planes/overworld/layers/0/0_0.jsonc"
        original = json.loads(path.read_text(encoding="utf-8"))
        changes = [
            lambda chunk, index=index: chunk["objects"][index]["portal"].update(at=[1, 1])
            for index in range(3)
        ]
        changes.append(lambda chunk: chunk["objects"][0].pop("portal"))
        changes.append(lambda chunk: chunk["terrain"].update(zone={"rows": []}))
        for change in changes:
            chunk = json.loads(json.dumps(original))
            change(chunk)
            path.write_text(json.dumps(chunk), encoding="utf-8")
            with self.assertRaises(ConversionError):
                compare(output, self.maps, self.prototypes, world.findings)

    def test_the_comparison_notices_mirrored_stairs_and_moved_maps(self):
        self.add_map("world_0_0")
        self.add_map("world_1_0")
        self.add_map("world_0_0_-1", thing("stairs_up", 0, 1, xrays=1, direction=7))
        world = self.convert()
        output = self.check_written(world)
        path = output / "planes/overworld/layers/-1/0_0.jsonc"
        original = path.read_text(encoding="utf-8")
        chunk = json.loads(original)
        self.assertEqual(chunk["objects"][0]["portal"]["at"], [1, 1])
        chunk["objects"][0]["portal"]["at"] = [-1, 1]
        path.write_text(json.dumps(chunk), encoding="utf-8")
        with self.assertRaisesRegex(ConversionError, "leads elsewhere"):
            compare(output, self.maps, self.prototypes, world.findings)
        path.write_text(original, encoding="utf-8")
        path = output / "classic-maps.json"
        text = path.read_text(encoding="utf-8")
        self.assertIn('"at": [2, 0]', text)
        path.write_text(text.replace('"at": [2, 0]', '"at": [9, 0]'), encoding="utf-8")
        with self.assertRaisesRegex(ConversionError, "not placed next to it"):
            compare(output, self.maps, self.prototypes, world.findings)

    def test_the_comparison_notices_a_change(self):
        self.add_map("a", thing("grass"), thing("gem", 1, 1, value=5), thing("gem", 1, 1))
        world = self.convert()
        output = self.check_written(world)
        path = output / "planes/overworld/layers/0/0_0.jsonc"
        original = json.loads(path.read_text(encoding="utf-8"))
        for change in (
            lambda chunk: chunk["objects"].reverse(),
            lambda chunk: chunk["objects"].pop(),
            lambda chunk: chunk["objects"][0].update(at=[0, 1]),
            lambda chunk: chunk["objects"][0]["fields"]["classic"].update(value="6"),
            lambda chunk: chunk["terrain"].pop("floor"),
        ):
            chunk = json.loads(json.dumps(original))
            change(chunk)
            path.write_text(json.dumps(chunk), encoding="utf-8")
            with self.assertRaises(ConversionError):
                compare(output, self.maps, self.prototypes)

    def check_written(self, world):
        output = self.root.parent / "world"
        write(world, output)
        count = compare(output, self.maps, self.prototypes, world.findings)
        self.assertEqual(count, sum(len(item.things) for item in self.maps.values()))
        return output


if __name__ == "__main__":
    unittest.main()
