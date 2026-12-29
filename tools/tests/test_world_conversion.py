import copy
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock

from tools.validate_looks import FORCE, WORN
from tools.world_conversion import ConversionError, ages, faces, water, weather, young
from tools.world_conversion.__main__ import convert
from tools.world_conversion.compare import compare
from tools.world_conversion.looks import by_hand, magic
from tools.world_conversion.names import document, names
from tools.world_conversion.rules import COLORS, rules
from tools.world_conversion.source import load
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
Object firebreath
type 88
no_pick 1
end
Object icestorm
type 88
no_pick 1
end
Object spell_firestorm
type 29
end
Object spell_icestorm
type 29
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


MATERIALS = """material_real 1
name paper
quality 80
type 1
end

material_real 2
name paper
quality 81
type 1
end

material_real 65
name iron
type 2
end
"""

REAL_LOOKS = Path(__file__).resolve().parents[2] / "figures/looks.json"
REAL_CHOICES = REAL_LOOKS.with_name("choices.json")
LOOKS = {
    "version": 1,
    # Every dye has a pot, so they are the real ones, such as woad.
    "colours": {"dyes": json.loads(REAL_LOOKS.read_text())["colours"]["dyes"], "metals": {"steel": "#8996ac", "gold": "#d19a35"}},
    "bodies": {},
    "items": {
        "sword": [["sword", "steel", "gold"]],
        "sword_red": [["sword", "gold", "gold"]],
        "mail": [["shirt", "steel", "woad"], ["pauldrons", "steel"]],
        "ring": [],
    },
}
# The blade and the guard of a sword are metal, its grip is not.
FIGURE = {
    "shapes": {
        "sword": {"place": "weapon", "areas": [{"material": "metal", "level": 9}, "leather"]},
        "shirt": {"place": "shirt", "areas": ["cloth", "leather"]},
        "pauldrons": {"place": "shoulders", "areas": ["metal"]},
    }
}

TREASURES = """# Comment
treasure Tried
  arch gem
    nrof 5
    name small gem
  more
  list picked
    affinity fire
    artifact_chance 25
    chance_fix 42
    material_quality 80
    material_range 15
    yes
      arch gem
        chance 8
        artifact_chance 0
      more
      arch ruby
    end
    no
      list NONE
    end
  more
  arch gem
    affinity cold
end

treasureone picked
  arch gem
    chance 3
    magic 4
    magic_chance 20
  more
  arch ruby
    artifact_chance 40
  more
  list Tried
    difficulty 7
    material_quality 80
end
"""
FACTIONS = """faction town
    alliance yes
    modifier 5%
    enemy thieves

    faction Guards
        spill 10%
        spill_force true
        penalty -1000.0
        parent thieves
            attention 25%
    end
end

faction thieves
end
"""

def header(width=2, height=2, **fields):
    lines = ["arch map", "name Test", f"width {width}", f"height {height}", "region isle"]
    return "\n".join([*lines, *(f"{k} {v}" for k, v in fields.items()), "end", ""])


def lawn(width=2, height=2):
    """Ground to stand on, which has to come before other things."""

    return "".join(thing("grass", x, y) for y in range(height) for x in range(width))


def thing(archetype, x=0, y=0, /, *inside, **fields):
    lines = [f"arch {archetype}", f"x {x}", f"y {y}", *(f"{k} {v}" for k, v in fields.items())]
    return "\n".join([*lines, ""]) + "".join(inside) + "end\n"


def add_looks(test):
    """Give the small world of a test some looks, none of which gives away an item."""

    test.add("figures/looks.json", json.dumps(LOOKS))
    test.add("figures/choices.json", REAL_CHOICES.read_text(encoding="utf-8"))
    test.add("figures/man/man.figure.json", json.dumps(FIGURE))
    nothing = mock.patch.dict(by_hand(), {"only_special": []})
    nothing.start()
    test.addCleanup(nothing.stop)


class WorldConversionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "content"
        self.add("arch/all.arc", ARCHETYPES)
        self.add("arch/all.art", ARTIFACTS)
        self.add("arch/materials", MATERIALS)
        add_looks(self)

    def add(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    def add_map(self, path, *things, **fields):
        self.add("maps/" + path, header(**fields) + "".join(things))

    def convert(self):
        self.source = load(self.root, names().material_words())
        return Builder(self.source).build()

    def compare(self, output, world):
        return compare(output, self.source, world.findings, world.left_out).objects

    def fields(self, *lines, **prototype):
        """Convert one placed object, and return its fields and its definition's."""

        prototype = {"layer": 3, **prototype}
        definition = "\n".join(f"{key} {value}" for key, value in prototype.items())
        self.add("arch/thing.arc", f"Object thing\n{definition}\nend\n")
        placed = dict(line.split(" ", 1) for line in lines)
        self.add_map("a", thing("thing", **placed))
        self.world = self.convert()
        self.output = self.check_written(self.world)
        own = self.objects(self.world)[0].get("fields", {})
        definition = self.world.documents["defs/proto/thing.jsonc"]["fields"]
        return own, {k: v for k, v in definition.items() if k != "layer"}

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
                lawn(height=1),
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
            self.compare(output, world)
        # Nothing leads into the wall at one end.
        self.add_map(
            "b",
            lawn(height=1),
            thing("gem", 1, type=77, no_pass=1),
            height=1,
            tile_path_2="/c",
            tile_path_4="/a",
        )
        world = self.convert()
        self.check_written(world)
        self.assertEqual(world.counts["portals added at looping edges"], 1)

    def test_exits_become_portals(self):
        self.add_map(
            "world_0_0",
            lawn(),
            thing("exit", 0, 0, slaying="/cellar", hp=1, sp=0),
            thing("exit", 1, 0, slaying="cellar"),
            thing("stairs_down", 0, 1),
            thing("exit", 1, 1, hp=0, sp=1),
        )
        self.add_map(
            "world_0_0_-1", lawn(), thing("stairs_up", 0, 1, xrays=1, direction=7)
        )
        self.add_map("cellar", lawn(), enter_x=1, enter_y=1)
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
        self.add_map("a", lawn(), thing("stairs_down", 0, 0, hp=1, sp=1))
        world = self.convert()
        self.assertEqual(self.objects(world)[0]["portal"], {"layer": 0, "at": [1, 1]})
        self.assertEqual(world.findings, ())
        self.check_written(world)

    def test_mats_pair_only_when_the_choice_is_clear(self):
        def mats(*places):
            return [thing("mat", x, 0, sub_layer=1) for x in places]

        self.add_map("a", lawn(7), *mats(0, 3), width=20)
        world = self.convert()
        self.assertEqual(
            [item["portal"]["at"] for item in self.objects(world)], [[3, 0], [0, 0]]
        )
        self.add_map("a", lawn(7), *mats(0, 3, 6), width=20)
        world = self.convert()
        self.assertEqual(
            [item.get("portal", {}).get("at") for item in self.objects(world)],
            [[3, 0], None, [3, 0]],
        )
        self.assertEqual(
            [finding.kind for finding in world.findings],
            ["exit: several exits nearby to pair with"],
        )

    def test_items_are_in_groups(self):
        self.add(
            "arch/things.arc",
            "Object sword\ntype 15\nend\n"
            "Object coin\ntype 36\nend\n"
            "Object statue\ntype 79\nno_pick 1\nend\n"
            "Object statue_b\ntype 79\nend\n",
        )
        self.add_map(
            "a",
            lawn(),
            thing("sword", 0),
            thing("sword", 1, type=79),
            thing("statue", 0, 1),
            thing("statue", 1, 1, no_pick=0),
            thing("coin", 0, 1),
            thing("sword", 0, 1, type=36),
            thing("chest", 1, 1, "arch sword\nno_pick 1\nend\n", no_pick=1),
        )
        world = self.convert()
        self.check_written(world)
        found = {}
        for item in self.objects(world):
            found.setdefault(item["proto"], []).append(item.get("fields", {}).get("group"))
        # The first inherits it. The last is money, for which it means nothing.
        self.assertEqual(found["sword"], [None, "materials", None])
        self.assertEqual(found["statue"], [None, "materials"])
        self.assertEqual(world.items.groups["weapons"], ["sword"])
        self.assertNotIn("statue", world.items.groups["materials"])
        self.assertEqual(
            world.items.other_groups,
            [
                {"definition": "statue", "group": "materials", "places": ["/a 1,1"]},
                {"definition": "sword", "group": "materials", "places": ["/a 1,0"]},
            ],
        )
        without = {item["kind"]: item for item in world.items.without_group}
        self.assertEqual(without["money"]["definitions"], ["coin"])
        self.assertEqual(without["money"]["places"], ["/a 0,1 coin", "/a 0,1 sword"])
        # Nobody has said where something without a kind goes, so it is listed.
        self.assertIn("nobody", without["none"]["why"])

    def test_containers_become_bags(self):
        def container(name, **fields):
            lines = "".join(f"{key} {value}\n" for key, value in fields.items())
            return f"Object {name}\ntype 122\n{lines}end\n"

        def artifact(name, base, factor):
            return (
                f"Allowed none\nartifact {name}\ndef_arch {base}\n"
                f"Object\nweapon_speed {factor}\nend\n"
            )

        self.add(
            "arch/bags.arc",
            container("sack", weapon_speed="1.0")
            + container("pouch", weapon_speed="1.0")
            + container("key_ring")
            + container("corpse", no_pick=1),
        )
        self.add(
            "arch/bags.art", artifact("light_sack", "sack", 0.35) + artifact("fine", "pouch", 0.85)
        )
        self.add_map("a", lawn())
        world = self.convert()
        output = self.check_written(world)
        self.assertEqual(
            world.items.bags,
            {
                "fine": {"weight_percent": 68, "only_for": "valuables"},
                "light_sack": {"weight_percent": 35},
                "pouch": {"weight_percent": 80, "only_for": "valuables"},
                "sack": {"weight_percent": 95},
            },
        )
        self.assertIn("no bag", world.items.not_bags["key_ring"])
        self.assertIn("nobody", world.items.not_bags["chest"])
        self.assertNotIn("corpse", world.items.not_bags)
        for name, group, old, new in (
            ("sack", "bag", {"weight_percent": 95}, {"weight_percent": 9}),
            ("sack", "group", "materials", "food"),
            ("corpse", "group", None, "food"),
        ):
            path = output / f"defs/proto/{name}.jsonc"
            document = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(document["fields"].get(group), old)
            document["fields"][group] = new
            good = path.read_text(encoding="utf-8")
            path.write_text(json.dumps(document), encoding="utf-8")
            with self.assertRaises(ConversionError):
                self.compare(output, world)
            path.write_text(good, encoding="utf-8")

    def test_worn_items_have_looks(self):
        self.add(
            "arch/things.arc",
            "Object sword\ntype 15\nface sword.101\nend\n"
            "Object mail\ntype 16\nface mail.112\nend\n"
            "Object ring\ntype 70\nface ring.101\nis_magical 1\nend\n"
            "Object whip\ntype 15\nend\n"
            "Object arrow\ntype 13\nface arrow.101\nmagic 2\nend\n"
            "Object stones\ntype 14\nface force.101\nend\n"
            "Object statue\ntype 15\nface statue.101\nno_pick 1\nend\n",
        )
        self.add(
            "arch/things.art",
            "Allowed none\nartifact red\ndef_arch sword\nObject\nface sword_red.101\n"
            "is_magical 1\nattack_fire 5\nend\n"
            "Allowed none\nartifact fine\ndef_arch sword\nObject\nitem_quality 99\nend\n",
        )
        self.add_map(
            "a",
            lawn(),
            thing("sword", 0, face="mail.101"),
            thing("sword", 1, cursed=1, item_quality=5, name="secret"),
            thing("chest", 1, 1, "arch sword\nis_magical 1\nend\n"),
        )
        for listed, message in (
            ([], "New: {'sword gold gold': ['red']}, gone: []"),
            (["sword gold gold", "axe steel"], "New: {}, gone: ['axe steel']"),
        ):
            with mock.patch.dict(by_hand(), {"only_special": listed}):
                with self.assertRaisesRegex(ConversionError, re.escape(message)):
                    self.convert()
        with mock.patch.dict(by_hand(), {"only_special": ["sword gold gold"]}):
            world = self.convert()
        output = self.check_written(world)

        table = world.documents["defs/item_looks/item_looks.jsonc"]["fields"]
        self.assertIn({"name": "woad", "group": "dyes", "colour": "#3560b4"}, table["colours"])
        self.assertIn(
            {
                "picture": "mail",
                "parts": [
                    {"name": "shirt", "colours": ["steel", "woad"]},
                    {"name": "pauldrons", "colours": ["steel"]},
                ],
                "takes": ["metal", "dye"],
            },
            table["pictures"],
        )
        found = world.looks["definitions"]
        self.assertEqual(
            {name: (item["look"], item["magic"]) for name, item in found.items()},
            {
                "sword": ("sword steel gold", "none"),
                "fine": ("sword steel gold", "none"),
                "red": ("sword gold gold", "flames"),
                "mail": ("shirt steel woad, pauldrons steel", "none"),
                "ring": ("", "gleam"),
                "whip": ("", "none"),
                "arrow": ("", "gleam"),
                "stones": ("", "none"),
            },
        )
        for name, item in found.items():
            self.assertEqual("why" in item, not item["look"], name)
        self.assertEqual(
            [(item["look"], item["magic"], item["places"]) for item in world.looks["others"]],
            [
                ("shirt steel woad, pauldrons steel", "none", ["/a 0,0"]),
                ("sword steel gold", "gleam", ["/a 1,1"]),
            ],
        )
        self.assertEqual(world.looks["only_special"], {"sword gold gold": ["red"]})

        path = output / "defs/item_looks/item_looks.jsonc"
        good = path.read_text(encoding="utf-8")
        for old, new, message in (
            ("#3560b4", "#3560b5", "colours of worn items"),
            ('"shirt"', '"plate"', "looks of worn items"),
            ('"metal", "dye"', '"dye", "dye"', "takes something else"),
        ):
            path.write_text(good.replace(old, new, 1), encoding="utf-8")
            with self.assertRaisesRegex(ConversionError, message):
                self.compare(output, world)

        twice = json.loads(good)
        twice["fields"]["pictures"].append(twice["fields"]["pictures"][0])
        path.write_text(json.dumps(twice), encoding="utf-8")
        with self.assertRaisesRegex(ConversionError, "looks of worn items"):
            self.compare(output, world)

        for item, message in (
            ("type 15\nface axe.101", "axe has no line"),
            # An arrow shows nothing, but the server would find the look of its picture.
            ("type 13\nface sword.101", "sword has a look"),
        ):
            self.add("arch/new.arc", f"Object axe\n{item}\nend\n")
            with self.assertRaisesRegex(ConversionError, message):
                self.convert()

    def test_the_world_says_what_players_can_choose(self):
        player = "Object {}\ntype 1\nlayer 6\nrace {}\nend\n"
        self.add("arch/players.arc", player.format("Dwarf_male", "dwarf") + player.format("half_elf", "half-elf"))
        self.add_map("a", lawn())
        world = self.convert()
        output = self.check_written(world)
        fields = world.documents["defs/look_choices/look_choices.jsonc"]["fields"]
        self.assertEqual(
            fields["looks"], [{"look": "dwarf_male", "people": 3}, {"look": "half_elf", "people": 2}]
        )
        real = json.loads(REAL_CHOICES.read_text(encoding="utf-8"))
        peoples = copy.deepcopy(real["peoples"])
        self.assertTrue(all(people.pop("description") for people in peoples))
        self.assertEqual([fields["options"], fields["peoples"]], [real["options"], peoples])

        path = output / "defs/look_choices/look_choices.jsonc"
        good = path.read_text(encoding="utf-8")
        for old, new, message in (
            ("#f8dfd0", "#f8dfd1", "what players can choose"),
            ('"values": [1, 2]', '"values": [1]', "what players can choose"),
            ('"look": "dwarf_male", "people": 3', '"look": "dwarf_male", "people": 4', "another people"),
            ('{"look": "dwarf_male", "people": 3},\n', "", "another people"),
        ):
            self.assertIn(old, good)
            path.write_text(good.replace(old, new, 1), encoding="utf-8")
            with self.assertRaisesRegex(ConversionError, message):
                self.compare(output, world)

        # A kind of option that comes later needs no other form of the world.
        later = {"number": 99, "name": "later", "kind": "not_known_yet", "coloured_by": 3}
        real["options"].append({**later, "values": [{"number": 1, "name": "one"}]})
        self.add("figures/choices.json", json.dumps(real))
        world = self.convert()
        self.check_written(world)
        fields = world.documents["defs/look_choices/look_choices.jsonc"]["fields"]
        self.assertEqual(fields["options"], real["options"])

        self.add("arch/players.arc", player.format("ogre_male", "ogre"))
        with self.assertRaisesRegex(ConversionError, "no people for the race 'ogre'"):
            self.convert()

    def test_things_at_places_can_have_a_special_look(self):
        self.add(
            "arch/things.arc",
            "Object sword\ntype 15\nface sword.101\nend\n"
            "Object ogre_with_sword\ntype 80\narch sword\nface sword_red.102\nend\nend\n",
        )
        self.add_map("a", lawn(), thing("chest", 1, 1, "arch sword\nface mail.101\nend\n"))
        looks = {
            "shirt steel woad, pauldrons steel": ["sword: /a 1,1"],
            "sword gold gold": ["sword: in ogre_with_sword"],
        }
        with mock.patch.dict(by_hand(), {"only_special": list(looks)}):
            world = self.convert()
        self.assertEqual(world.looks["only_special"], looks)

    def test_bad_looks_are_refused(self):
        self.add_map("a", lawn())
        part = ["sword", "steel"]
        for look in (
            [part] * 3,
            [["Sword", "steel"]],
            [["s" * 41, "steel"]],
            [["sword", "pink"]],
            [["sword", *["steel"] * 5]],
            [["sword", "steel", "gold", "woad"], ["shield", "bone", "iron"]],
        ):
            colours = {"dyes": {"woad": "#3560b4", "bone": "#e6decb"}}
            colours["metals"] = {"steel": "#8996ac", "gold": "#d19a35", "iron": "#6c717e"}
            looks = {**LOOKS, "colours": colours, "items": {"sword": look}}
            self.add("figures/looks.json", json.dumps(looks))
            with self.subTest(look), self.assertRaisesRegex(ConversionError, "look of sword"):
                self.convert()
        for colours in ({"Woad": "#3560b4"}, {"woad": "blue"}, {"steel": "#3560b4"}):
            groups = {"dyes": colours, "metals": {"steel": "#8996ac"}}
            looks = {**LOOKS, "colours": groups, "items": {}}
            self.add("figures/looks.json", json.dumps(looks))
            with self.subTest(colours), self.assertRaisesRegex(ConversionError, "colours? of looks"):
                self.convert()

    def test_magic_shows_the_strongest_harm(self):
        for expected, fields in (
            ("none", {}),
            ("none", {"attack_fire": "10"}),
            ("gleam", {"magic": "-1"}),
            ("gleam", {"is_magical": "1", "protection_fire": "30", "attack_acid": "50"}),
            ("gleam", {"magic": "1", "attack_fire": "-5"}),
            ("flames", {"magic": "1", "attack_fire": "10", "attack_cold": "10"}),
            ("frost", {"magic": "1", "attack_fire": "10", "attack_cold": "11"}),
            ("sparks", {"is_magical": "1", "attack_electricity": "1", "attack_acid": "50"}),
        ):
            self.assertEqual(magic(fields), expected, fields)

    def test_every_kind_that_is_worn_is_the_same_everywhere(self):
        table = by_hand()
        kinds = names().kinds
        self.assertEqual(set(table["worn"]), {kinds[str(number)] for number in WORN})
        self.assertLessEqual(set(table["without_look"]), set(kinds.values()))
        self.assertEqual(set(table["not_worn"]), {FORCE})
        # A new kind of item has to go into one of the three.
        never_worn = (
            "scroll spell_book mana_crystal potion food drink flesh gem pearl jewel nugget book"
            " lamp_fuel compass start_map region_map organic inorganic building_material painting"
            " remains container misc key"
        ).split()
        self.assertCountEqual(
            [*table["worn"], *table["without_look"], *never_worn], rules().group_of
        )

    def test_spells_and_levels_come_from_the_rules(self):
        self.add_map("a", lawn())
        world = self.convert()
        output = self.check_written(world)
        spell = world.documents["defs/proto/spell_firestorm.jsonc"]["fields"]["spell"]
        self.assertEqual((spell["mana"], spell["effect"]), (5, "firebreath"))
        path = output / "defs/level_table/levels.jsonc"
        path.write_text(path.read_text(encoding="utf-8").replace("2000,", "2001,", 1))
        with self.assertRaisesRegex(ConversionError, "table of levels"):
            self.compare(output, world)
        self.add("arch/things.arc", "Object spell_new\ntype 29\nend\n")
        with self.assertRaisesRegex(ConversionError, "without values"):
            self.convert()

    def test_the_rules_are_complete(self):
        table = rules()
        self.assertEqual(list(table.spells), names().spells)
        kinds = [*table.group_of, *table.without_group]
        self.assertEqual(len(kinds), len(set(kinds)))
        self.assertLessEqual(set(kinds), set(names().kinds.values()))
        self.assertEqual([row["level"] for row in table.levels], list(range(1, 116)))
        experience = [row["experience"] for row in table.levels]
        self.assertEqual(experience, sorted(set(experience)))
        for row in table.levels:
            colors = [row[color] for color in COLORS]
            self.assertEqual(colors, sorted(set(colors)))
        for name, spell in table.spells.items():
            for growing in ("lasts", "delay"):
                if f"{growing}_seconds" in spell:
                    self.assertIn(f"{growing}_growth_levels", spell)
            self.assertIn(spell.get("casts", name), table.spells)
            self.assertNotIn("casts", table.spells[spell.get("casts", "spell_firestorm")])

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

    def test_exits_into_something_solid_are_listed(self):
        solid = {
            "a wall": {"type": 77, "no_pass": 1},
            "a closed door": {"type": 20},
            "a closed gate": {"type": 91, "no_pass": 1},
            "a barrier": {"type": 64, "last_grace": 1, "last_sp": 1},
            "deep water": {"type": 71, "terrain_type": 2, "layer": 1, "sub_layer": 1},
        }
        free = {
            "an open gate": {"type": 91},
            "a wall to walk through": {"type": 77},
            "a table": {"type": 79, "no_pass": 1},
            "a barrier for those with an item": {"type": 64, "last_grace": 1},
            "shallow water": {"type": 71, "terrain_type": 64, "layer": 1, "sub_layer": 1},
        }
        kind = "exit: leads into something solid"
        for listed, cases in ((True, solid), (False, free)):
            for what, fields in cases.items():
                with self.subTest(what):
                    self.add_map(
                        "a",
                        thing("exit", 0, 0, hp=1, sp=1),
                        thing("grass", 1, 1),
                        thing("gem", 1, 1, **fields),
                    )
                    world = self.convert()
                    found = [("/a", 0, 0, "exit")] if listed else []
                    self.assertEqual(
                        [tuple(item[1:]) for item in world.findings if item.kind == kind],
                        found,
                    )
                    self.assertEqual(self.objects(world)[0]["portal"]["at"], [1, 1])
        self.add_map("a", thing("exit", 0, 0, hp=1, sp=1))
        world = self.convert()
        self.assertEqual([item.kind for item in world.findings], [kind])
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
                "artifact": {"weight": 5, "is_random": False},
                "carries": [{"proto": "event_obj"}],
                "name": "ruby",
                "text": "end\n",
            },
        )
        self.assertEqual(fields["ogre"]["name"], "ogre")
        self.assertEqual(fields["ogre"]["carries"], [{"proto": "gem"}])
        self.assertEqual(fields["ogre_b"]["part_of"], "ogre")
        self.assertEqual(fields["ogre_b"]["part_at"], [1, 0])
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
        # The areas of the weather are those of the real world.
        sky = {"defs/proto/gem.jsonc": {"type": "proto", "id": "gem", "fields": {"is_fire": True}}}
        no_weather = mock.patch.object(weather, "add", return_value=weather.Weather(sky, {}))
        no_weather.start()
        self.addCleanup(no_weather.stop)
        # So are the places with water,
        no_water = mock.patch.object(water, "add", return_value=water.Water({}, {"tiles": {}, "rivers": {}}))
        no_water.start()
        self.addCleanup(no_water.stop)
        # the children, and the places of the teens.
        nobody_new = mock.patch.object(young, "add", return_value={})
        nobody_new.start()
        self.addCleanup(nobody_new.stop)
        # And whoever has a look of their own.
        face = {"defs/proto/face.jsonc": {"type": "proto", "id": "face", "fields": {}}}
        no_faces = mock.patch.object(faces, "add", return_value=faces.Added(face, {"guard": 1}))
        given = no_faces.start()
        self.addCleanup(no_faces.stop)
        marked = {"defs/proto/gem.jsonc": {"type": "proto", "id": "gem", "fields": {"age_group": "child"}}}
        no_children = mock.patch.object(ages, "add", return_value=marked)
        children = no_children.start()
        self.addCleanup(no_children.stop)
        convert(self.root, output, None)
        (output / "world" / "stale").touch()
        convert(self.root, output, None)
        self.assertFalse((output / "world" / "stale").exists())
        # The ages come last: they see what the weather changed, and are written.
        path = "defs/proto/gem.jsonc"
        self.assertEqual(children.call_args.args[0][path], sky[path])
        self.assertIn("age_group", (output / "world" / path).read_text(encoding="utf-8"))
        # The looks come before the ages, and are written and counted.
        self.assertEqual(given.call_args.args[0][path], sky[path])
        self.assertIn("defs/proto/face.jsonc", children.call_args.args[0])
        self.assertTrue((output / "world" / "defs/proto/face.jsonc").is_file())
        report = json.loads((output / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["faces"], {"guard": 1})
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
                self.compare(output, world)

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
            self.compare(output, world)
        path.write_text(original, encoding="utf-8")
        path = output / "classic-maps.json"
        text = path.read_text(encoding="utf-8")
        self.assertIn('"at": [2, 0]', text)
        path.write_text(text.replace('"at": [2, 0]', '"at": [9, 0]'), encoding="utf-8")
        with self.assertRaisesRegex(ConversionError, "not placed next to it"):
            self.compare(output, world)

    def test_the_comparison_notices_a_change(self):
        self.add_map("a", thing("grass"), thing("gem", 1, 1, weight=5), thing("gem", 1, 1))
        world = self.convert()
        output = self.check_written(world)
        path = output / "planes/overworld/layers/0/0_0.jsonc"
        original = json.loads(path.read_text(encoding="utf-8"))
        for change in (
            lambda chunk: chunk["objects"].reverse(),
            lambda chunk: chunk["objects"].pop(),
            lambda chunk: chunk["objects"][0].update(at=[0, 1]),
            lambda chunk: chunk["objects"][0]["fields"].update(weight_kg=6),
            lambda chunk: chunk["objects"][0]["fields"].update(level=0),
            lambda chunk: chunk["objects"][0]["fields"].update(is_secret=False),
            lambda chunk: chunk["objects"][0]["fields"].clear(),
            lambda chunk: chunk["terrain"].pop("floor"),
        ):
            chunk = json.loads(json.dumps(original))
            change(chunk)
            path.write_text(json.dumps(chunk), encoding="utf-8")
            with self.assertRaises(ConversionError):
                self.compare(output, world)

    def test_the_document_of_names_is_current(self):
        root = Path(__file__).resolve().parents[2]
        written = (root / "docs/WORLD_FIELDS.md").read_text(encoding="utf-8")
        self.assertEqual(written, document(names()))

    def test_values_become_plain_units(self):
        own, definition = self.fields(
            "dam 27",
            "speed 0.053",
            "direction 7",
            "terrain_flag 65535",
            "material_real 2",
            type=80,
            maxhp=100,
            speed=-0.25,
            anim_speed=3,
            weight=1250,
            material=3,
            material_real=65,
            terrain_flag=65,
        )
        self.assertEqual(
            definition,
            {
                "kind": "monster",
                "max_health": 10,
                "monster": {
                    "base_actions_per_second": 2,
                    "starts_at_random_moment": True,
                },
                "animation_step_seconds": 0.375,
                "weight_kg": 1.25,
                "made_of": ["paper", "iron"],
                "material": "iron",
                "can_move_on": ["ground", "shallow_water"],
            },
        )
        ground = ["ground", "water", "underwater", "fire", "inside_fire", "clouds"]
        self.assertEqual(
            own,
            {
                "damage": 2.7,
                "monster": {
                    "base_actions_per_second": 0.424,
                    "starts_at_random_moment": False,
                },
                "direction": "west",
                "can_move_on": [*ground, "shallow_water"],
                "material": "paper_81",
            },
        )
        self.assertEqual(
            self.world.documents["defs/material/iron.jsonc"]["fields"],
            {"name": "iron", "quality_percent": 100, "made_of": "iron"},
        )

    def test_a_field_is_named_after_what_it_does_for_its_kind(self):
        self.assertEqual(
            self.fields(type=119, hp=5, sp=6)[1],
            {"kind": "waypoint", "waypoint": {"x": 5, "y": 6}},
        )
        self.assertEqual(
            self.fields(type=77, hidden=1)[1], {"kind": "wall", "is_secret": True}
        )
        own, _ = self.fields("layer 5", type=77, hidden=1)
        self.assertEqual(own, {"is_roof": True, "is_secret": False})

    def test_a_new_kind_renames_what_the_object_inherits(self):
        # Nothing reads the level or picture number of a miscellaneous object.
        own, definition = self.fields("type 91", "maxhp 10", type=79, level=3, state=1)
        self.assertEqual(definition, {"kind": "misc", "group": "materials"})
        self.assertEqual(
            own,
            {
                "kind": "gate",
                "gate": {"returns_after_seconds": 2.5, "start_picture": 1},
                "level": 3,
            },
        )

    def test_a_missing_spell_is_the_first_one(self):
        _, definition = self.fields(type=62)
        self.assertEqual(definition["wall_caster"], {"spell": "spell_firestorm"})
        self.assertNotIn("wall_caster", self.fields(type=62, dam=-1)[1])
        with self.assertRaisesRegex(ConversionError, "cannot be unset"):
            self.fields("dam -1", type=62, dam=1)
        # Without a long range spell, the short range one serves both.
        self.assertEqual(
            self.fields(type=110, hp=-1, sp=1)[1]["ability"],
            {
                "short_range_spell": "spell_icestorm",
                "long_range_spell": "spell_icestorm",
                "not_on_itself_in_combat": True,
            },
        )

    def test_the_comparison_notices_a_missing_first_spell(self):
        self.fields(type=62)
        path = self.output / "defs/proto/thing.jsonc"
        definition = json.loads(path.read_text(encoding="utf-8"))
        del definition["fields"]["wall_caster"]
        path.write_text(json.dumps(definition), encoding="utf-8")
        with self.assertRaisesRegex(ConversionError, "wall_caster.spell is missing"):
            self.compare(self.output, self.world)

    def test_what_no_longer_holds_is_not_inherited(self):
        own, _ = self.fields("layer 3", type=77, layer=5, hidden=1)
        self.assertEqual(own, {"is_secret": True, "is_roof": False})
        with self.assertRaisesRegex(ConversionError, "only_holds_kind cannot be unset"):
            self.fields("sub_type 1", type=122, food=5)
        with self.assertRaisesRegex(ConversionError, "gone cannot be unset"):
            self.fields("sub_type 0", type=122, sub_type=1, food=1)
        with self.assertRaisesRegex(ConversionError, "cannot be unset"):
            self.fields("dam -1", type=62)
        # The long range spell follows the short range one.
        own, _ = self.fields("sp 0", type=110, hp=-1, sp=1)
        self.assertEqual(set(own["ability"].values()), {"spell_firestorm"})
        self.assertEqual(self.fields("level 3", type=80, level=3)[0], {})

    def test_a_named_spell_counts_more_than_its_number(self):
        _, definition = self.fields(type=111, sp=-1, spell_id="spell_icestorm")
        self.assertEqual(definition["casts"], {"spell": "spell_icestorm"})

    def test_either_setting_draws_an_object_double(self):
        own, definition = self.fields("draw_double 0", type=77, draw_double_always=1)
        self.assertEqual(definition, {"kind": "wall", "is_drawn_double": True})
        self.assertEqual(own, {})

    def test_settings_nothing_uses_are_left_out_and_listed(self):
        own, definition = self.fields("is_dust 1", type=20, cursed=1)
        self.assertEqual((own, definition), ({}, {"kind": "door"}))
        self.assertEqual(
            [(*item[:3], places) for item, places in self.world.left_out.items()],
            [
                ("door", "cursed", "1", ["thing"]),
                ("door", "is_dust", "1", ["/a 0,0 thing"]),
            ],
        )
        with self.assertRaisesRegex(ConversionError, "settings left out"):
            compare(self.output, self.source)

    def test_what_has_no_name_or_meaning_is_refused(self):
        for prototype in (
            {"type": 3, "speed_left": 1},
            {"type": 199},
            {"type": 77, "direction": 9},
            {"type": 77, "is_floor": 2},
            {"type": 77, "material": 8192},
            {"type": 77, "material_real": 3},
            {"type": 62, "dam": 52},
            {"type": 79, "other_arch": "dragon"},
        ):
            with self.subTest(prototype), self.assertRaises(ConversionError):
                self.fields(**prototype)

    def test_artifacts_say_what_they_apply_to(self):
        for allowed, expected in (
            ("all", {}),
            ("chest, gem", {"only_on": ["chest", "gem"]}),
            ("!chest, all", {"never_on": ["chest"]}),
        ):
            self.add("arch/all.art", ARTIFACTS.replace("none", allowed))
            self.add_map("a")
            world = self.convert()
            fields = world.documents["defs/proto/ruby.jsonc"]["fields"]
            self.assertEqual(fields["artifact"], {"weight": 5, **expected})
            self.check_written(world)

    def test_map_settings_become_zone_settings(self):
        self.add_map("a", difficulty=3, no_harm=1, swap_time=500)
        world = self.convert()
        self.assertEqual(
            world.documents["planes/overworld/zones.jsonc"]["zones"][0]["properties"],
            {
                "region": "isle",
                "difficulty": 3,
                "forbids_harmful_magic": True,
                "unload_after_seconds": 62.5,
            },
        )
        self.check_written(world)

    def definition(self, kind, name):
        path = f"defs/{kind}/{name}.jsonc"
        return self.world.documents[path]["fields"]

    def rewrite(self, kind, name, change):
        """Change a written definition, which the comparison has to notice."""

        path = self.output / f"defs/{kind}/{name}.jsonc"
        text = path.read_text(encoding="utf-8")
        document = json.loads(text)
        change(document["fields"])
        path.write_text(json.dumps(document), encoding="utf-8")
        with self.assertRaises(ConversionError):
            self.compare(self.output, self.world)
        path.write_text(text, encoding="utf-8")

    def test_treasure_lists_become_definitions(self):
        self.add("arch/loot.trs", TREASURES)
        self.add_map("a", thing("thing", randomitems="Tried"))
        self.add("arch/thing.arc", "Object thing\ntype 4\nlayer 3\nend\n")
        self.world = self.convert()
        self.output = self.check_written(self.world)
        placed = self.objects(self.world)[0]["fields"]
        self.assertEqual(placed, {"treasure": {"list": "tried"}})
        self.assertEqual(
            self.definition("treasure_list", "tried"),
            {
                "entries": [
                    {
                        "item": "gem",
                        "chance_percent": 100,
                        "count_up_to": 5,
                        "name": "small gem",
                    },
                    {
                        "list": "picked",
                        "treasure_style": "fire",
                        "artifact_chance_percent": 25,
                        "chance_one_in": 42,
                        "quality_percent": 80,
                        "quality_spread": 15,
                        "then": [
                            {
                                "item": "gem",
                                "chance_percent": 8,
                                "treasure_style": "fire",
                                "artifact_chance_percent": 0,
                            },
                            {
                                "item": "ruby",
                                "chance_percent": 100,
                                "treasure_style": "fire",
                                "artifact_chance_percent": 0,
                            },
                        ],
                        "otherwise": [
                            {
                                "is_nothing": True,
                                "chance_percent": 100,
                                "treasure_style": "fire",
                                "artifact_chance_percent": 25,
                            }
                        ],
                    },
                    {
                        "item": "gem",
                        "chance_percent": 100,
                        "treasure_style": "cold",
                        "artifact_chance_percent": 25,
                    },
                ]
            },
        )
        self.assertEqual(
            self.definition("treasure_list", "picked"),
            {
                "picks_one": True,
                "entries": [
                    {"item": "gem", "weight": 3, "magic_bonus_up_to": 4},
                    {"item": "ruby", "weight": 100, "artifact_chance_percent": 40},
                    {"list": "tried", "weight": 100, "minimum_level": 7},
                ],
            },
        )
        self.assertEqual(
            [(item.kind, item.field, item.value) for item in self.world.left_out],
            [
                ("picked item", "magic_chance", "20"),
                ("picked list", "material_quality", "80"),
            ],
        )
        for change in (
            lambda fields: fields["entries"].pop(),
            lambda fields: fields["entries"].reverse(),
            lambda fields: fields.update(picks_one=True),
            lambda fields: fields["entries"][0].update(chance_percent=99),
            lambda fields: fields["entries"][0].pop("chance_percent"),
            lambda fields: fields["entries"][0].update(chance_one_in=2),
            lambda fields: fields["entries"][1].pop("otherwise"),
            lambda fields: fields["entries"][1]["then"][1].pop("treasure_style"),
            lambda fields: fields["entries"][2].update(treasure_style="fire"),
        ):
            self.rewrite("treasure_list", "tried", change)
        (self.output / "defs/treasure_list/picked.jsonc").unlink()
        with self.assertRaises(ConversionError):
            self.compare(self.output, self.world)

    def test_unclear_treasure_is_refused(self):
        self.add_map("a")
        for text, message in (
            ("treasure a\narch gem\n", "no end"),
            ("treasure a\nchance 5\narch gem\nend\n", "comes before"),
            ("treasure a\narch gem\nlist a\nend\n", "both an item and a list"),
            ("treasure a\narch gem\nmore\nend\n", "without an item"),
            ("treasure a\narch gem\nnrof 1\nnrof 2\nend\n", "repeated"),
            ("treasure a\narch gem\nend\n" * 2, "repeated"),
            ("treasureone a\narch gem\nyes\narch gem\nend\nend\n", "picks one"),
            ("treasure a\narch gem\nno\narch gem\nend\nno\narch gem\nend\nend\n", "second no"),
            ("treasure a\narch gem\nchance_fix 4\nchance 5\nend\n", "both chance and"),
            ("treasure a\narch gem\nluck 4\nend\n", "luck has no name"),
            ("treasure a\narch gem\nnrof few\nend\n", "nrof few has no meaning"),
            ("treasure a\narch gem\nchance 150\nend\n", "chance 150 has no meaning"),
            ("treasure a\narch gem\nchance 1_0\nend\n", "chance 1_0 has no meaning"),
            ("treasure a\narch gem\nchance_fix 0\nend\n", "chance_fix 0 has no"),
            ("treasure a\narch gem\nnrof -2\nend\n", "nrof -2 has no meaning"),
            ("treasure a\narch gone\nend\n", "unknown archetype or artifact: gone"),
            ("treasure a\nlist gone\nend\n", "unknown treasure list: gone"),
        ):
            with self.subTest(message=message, text=text):
                self.add("arch/loot.trs", text)
                with self.assertRaisesRegex(ConversionError, message):
                    self.convert()

    def test_factions_become_definitions(self):
        self.add("maps/isle/isle.factions", FACTIONS)
        self.fields("faction Guards", type=80)
        self.assertEqual(
            self.objects(self.world)[0]["fields"], {"faction": {"name": "guards"}}
        )
        defaults = {
            "gains_percent": 100,
            "kill_reputation": -25,
            "hostile_up_to_reputation": -500,
        }
        self.assertEqual(
            self.definition("faction", "town"),
            {**defaults, "gains_percent": 5, "is_alliance": True, "enemies": ["thieves"]},
        )
        self.assertEqual(
            self.definition("faction", "guards"),
            {
                **defaults,
                "kill_reputation": -1000,
                "parents": [
                    {"faction": "town", "share_percent": 10, "shares_kills_the_same": True},
                    {"faction": "thieves", "share_percent": 100},
                ],
            },
        )
        self.assertEqual(
            [(item.kind, item.field, item.value) for item in self.world.left_out],
            [("parent", "attention", "25%")],
        )
        for change in (
            lambda fields: fields["parents"].reverse(),
            lambda fields: fields["parents"].pop(),
            lambda fields: fields["parents"][0].update(share_percent=100),
            lambda fields: fields["parents"][0].pop("shares_kills_the_same"),
            lambda fields: fields.pop("gains_percent"),
            lambda fields: fields.update(kill_reputation=-25),
            lambda fields: fields.update(enemies=["town"]),
        ):
            self.rewrite("faction", "guards", change)

    def test_unclear_factions_are_refused(self):
        self.add_map("a")
        for text, message in (
            ("faction a\n", "no end"),
            ("modifier 5%\n", "outside a faction"),
            ("faction a\nspill 5%\nend\n", "spill without a parent"),
            ("faction a\nend\nfaction a\nend\n", "second faction a"),
            ("faction a\nmodifier 5\nend\n", "modifier 5 has no meaning"),
            ("faction a\nalliance no\nend\n", "alliance no has no meaning"),
            ("faction a\nluck 5\nend\n", "luck has no name"),
            ("faction a\nenemy b\nend\n", "unknown faction: b"),
            ("faction a\nparent a\nattention 00%\nend\n", "attention 00% has no name yet"),
        ):
            with self.subTest(message=message):
                self.add("maps/all.factions", text)
                with self.assertRaisesRegex(ConversionError, message):
                    self.convert()

    def check_written(self, world):
        output = self.root.parent / "world"
        write(world, output)
        count = self.compare(output, world)
        self.assertEqual(count, sum(len(item.things) for item in self.source.maps.values()))
        return output


if __name__ == "__main__":
    unittest.main()
