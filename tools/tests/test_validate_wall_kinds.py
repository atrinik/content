from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from tools.validate_wall_kinds import ROOT, _unsupported, looks, main, validate


ARCHETYPES = """Object stone
face wall_stone.d.111
type 77
layer 5
end
Object marble
face wall_marble.d.131-03
type 77
layer 5
end
Object block
face fwall_rock.d.101
type 77
layer 5
end
Object roof
animation roof_brick
type 77
layer 5
end
Object statue
face statue.101
layer 5
end
"""
ANIMATION = "anim roof_brick\nfacings 3\ntrans.101\nroof_brick.111\nroof_brick.121\nmina\n"
PICTURES = (
    "walls/wall_stone.d.111",
    "walls/wall_stone.d.131",
    "walls/wall_marble.d.131-03",
    "walls/wall_marble.d.131-c-03-00",
    "walls/fwall_rock.d.101",
    "walls/roof/roof_brick.111",
    "walls/roof/roof_brick.121",
    "indoor/statue.101",
)
# The start of a PNG file of 8 by 8 pixels, which is all that the check reads.
ROCK = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x08\x00\x00\x00\x08"
# The same with alpha.
RELIEF = ROCK + b"\x08\x06"
TABLE = {
    "version": 1,
    "materials": {
        "stone": {"cap": "stone", "planned": True},
        "rock": {"cap": "none", "planned": True},
    },
    "dyes": {"green": [0.8, 1, 0.6]},
    "sides": {
        "usual": {"111": {"edges": ["south"]}, "131": {"edges": ["east"]}},
        "swapped": {"111": {"edges": ["east"]}, "131": {"edges": ["south"]}},
        "roof": {"111": {"fall": "south"}},
    },
    "families": [
        {
            "family": "stone-wall", "pictures": ["wall_stone.d"], "shape": "wall",
            "sides": "usual", "thickness": 0.25, "height": 24, "material": "stone",
            "colours": {"03": "green"},
            "except": [{"pictures": ["wall_marble.d"], "sides": "swapped"}],
        },
        {"family": "rock", "pictures": ["fwall_rock.d"], "shape": "rock", "height": 24, "material": "rock"},
        {
            "family": "roof", "pictures": ["roof_brick"], "shape": "roof", "sides": "roof",
            "height": 24, "eave": 3, "material": "stone",
        },
    ],
}

# The looks of mixed trees, rocks and other things, in the order that decides which one stands where.
KEPT = {
    "au_tree1.101": ("tree-ball", "tree-ball-b", "tree-ball-2"),
    "au_tree2.101": ("tree-airy-big", "tree-airy-big-b", "tree-airy-big-2"),
    "au_tree3.101": ("autumn-fir-boughs", "autumn-fir-needles", "autumn-fir-dense"),
    "border_top_e1.101": ("pool-rim-east-side", "pool-rim-east-side-b"),
    "border_top_n1.101": ("pool-rim-north-side", "pool-rim-north-side-b"),
    "border_top_s1.101": ("pool-rim-south-side", "pool-rim-south-side-b"),
    "border_top_w1.101": ("pool-rim-west-side", "pool-rim-west-side-b"),
    "crystal_purple.101": ("crystals-purple", "crystals-purple-2"),
    "crystal_purple_s.101": ("crystals-small-purple", "crystals-small-purple-2"),
    "crystal_red.101": ("crystals-red", "crystals-red-2"),
    "crystal_red_s.101": ("crystals-small-red", "crystals-small-red-2"),
    "lo_tree1.101": ("tree-old-round", "tree-old-round-2"),
    "lo_tree2.101": ("tree-old-bent", "tree-old-bent-2"),
    "lo_tree3.101": ("tree-old-slim", "tree-old-slim-2"),
    "lo_tree4.101": ("willow-with-roots", "willow-with-roots-b", "willow-with-roots-c"),
    "lo_tree5.101": ("tree-ancient-moss", "tree-ancient-moss-2", "tree-ancient-moss-3"),
    "lo_tree6.101": ("tree-ancient-rocks", "tree-ancient-rocks-2", "tree-ancient-rocks-3"),
    "lo_tree7.101": ("tree-giant", "tree-giant-2", "tree-giant-3"),
    "pillar_blue7.101": ("ice-slim", "ice-slim-2", "ice-slim-3"),
    "reed_small_m1.101": ("reeds-1", "reeds-2", "reeds-3", "reeds-4", "reeds-5", "reeds-6"),
    "reed_small_m10.101": ("reeds-side-1", "reeds-side-2", "reeds-side-3"),
    "reed_small_m11.101": ("reeds-side-1-4", "reeds-side-2-4", "reeds-side-3-4"),
    "reed_small_m2.101": ("reeds-corner-1", "reeds-corner-2", "reeds-corner-3"),
    "reed_small_m3.101": ("reeds-corner-1-4", "reeds-corner-2-4", "reeds-corner-3-4"),
    "reed_small_m4.101": ("reeds-corner-1-3", "reeds-corner-2-3", "reeds-corner-3-3"),
    "reed_small_m5.101": ("reeds-corner-1-2", "reeds-corner-2-2", "reeds-corner-3-2"),
    "reed_small_m6.101": ("reeds-few-1", "reeds-few-2"),
    "reed_small_m7.101": ("reeds-few-2-2", "reeds-few-1-2"),
    "reed_small_m8.101": ("reeds-side-1-3", "reeds-side-2-3", "reeds-side-3-3"),
    "reed_small_m9.101": ("reeds-side-1-2", "reeds-side-2-2", "reeds-side-3-2"),
    "rock1.101": ("rock-low", "rock-low-2"),
    "rock2.101": ("rock-in-dry-grass", "rock-in-dry-grass-2"),
    "rock_big1.101": ("boulder-1", "boulder-2", "boulder-3", "boulder-1-2"),
    "rock_big1_snow.101": ("boulder-1-snow-half", "boulder-2-snow-half"),
    "rock_big1_snow2.101": ("boulder-1-snow-deep", "boulder-2-snow-deep"),
    "rock_big1_snow3.101": ("boulder-2-snow-half-2", "boulder-1-snow-half-2"),
    "rock_big3.101": ("boulder-2-2", "boulder-3-2", "boulder-1-3", "boulder-2-3"),
    "rock_big3_snow.101": ("boulder-1-snow-half-3", "boulder-2-snow-half-3"),
    "rock_big3_snow2.101": ("boulder-2-snow-little", "boulder-1-snow-little"),
    "rock_big3_snow3.101": ("boulder-2-snow-deep-2", "boulder-1-snow-deep-2"),
    "rock_wall1.101": ("spire-blue", "spire-blue-2", "spire-blue-3"),
    "rock_wall6.101": ("crag-blue-1", "crag-blue-2", "crag-blue-3"),
    "rock_wall7.101": ("crag-blue-2-2", "crag-blue-3-2", "crag-blue-1-2"),
    "rock_wall8.101": ("crag-blue-3-3", "crag-blue-1-3", "crag-blue-2-3"),
    "snowy_autree2.101": ("tree-ball-snow", "tree-ball-snow-2"),
    "snowy_burnedtree1.101": ("burnt-tree-snow-1", "burnt-tree-snow-2", "burnt-tree-snow-3"),
    "snowy_burnedtree2.101": ("burnt-tree-white-1", "burnt-tree-white-2", "burnt-tree-white-3"),
    "snowy_pinetree1.101": ("snowy-fir-boughs-narrow", "snowy-fir-needles-narrow", "snowy-fir-dense"),
    "snowy_pinetree2.101": (
        "snowy-fir-boughs-narrow-white", "snowy-fir-needles-narrow-white", "snowy-fir-dense-white",
    ),
    "snowy_tree1.101": ("tree-leafy-snow", "tree-leafy-snow-2"),
    "snowy_tree2.101": ("tree-leafy-snow-3", "tree-leafy-snow-4"),
    "snowy_tree_big1.101": ("snowy-fir-boughs", "snowy-fir-needles", "snowy-fir-dense-wide"),
    "snowy_tree_big2.101": ("snowy-fir-boughs-white", "snowy-fir-needles-white", "snowy-fir-dense-wide-white"),
    "snowy_treeb1.101": ("snowy-blue-fir-boughs-small", "snowy-blue-fir-needles-small"),
    "trash_wood1.101": ("broken-boards", "broken-boards-2"),
    "trash_wood2.101": ("broken-boards-few", "broken-boards-few-2"),
    "tree20.101": ("tree-loose-yellow", "tree-loose-b-yellow"),
    "tree21.101": ("tree-loose-orange", "tree-loose-b-orange"),
    "tree22.101": ("tree-loose-lime", "tree-loose-b-lime"),
    "tree23.101": ("tree-loose-green", "tree-loose-b-green"),
    "tree24.101": ("tree-loose-copper", "tree-loose-b-copper"),
    "tree25.101": ("tree-loose-gold", "tree-loose-b-gold"),
    "tree26.101": ("tree-leafy-thin", "tree-leafy-thin-2"),
    "tree27.101": ("tree-bare", "tree-bare-2"),
    "tree28.101": ("tree-leafy-green", "tree-leafy-b-green", "tree-leafy-green-2"),
    "tree29.101": ("tree-leafy-gold", "tree-leafy-b-gold", "tree-leafy-gold-2"),
    "tree31.101": ("tree-leafy-lime", "tree-leafy-b-lime", "tree-leafy-lime-2"),
    "tree32.101": ("blue-fir-boughs-dark", "blue-fir-needles-dark", "blue-fir-dense-dark"),
    "tree33.101": ("spruce-needles-dark", "spruce-boughs-dark", "spruce-dense-dark"),
    "tree34.101": ("tree-red", "tree-red-2"),
    "tree35.101": ("spruce-needles-small", "spruce-boughs-small", "spruce-dense-small"),
    "tree39.101": ("shrub-tree-orange", "shrub-tree-b-orange"),
    "tree40.101": ("shrub-tree-yellow", "shrub-tree-b-yellow"),
    "tree41.101": ("shrub-tree-pale", "shrub-tree-b-pale"),
    "tree42.101": ("shrub-tree-pale-2", "shrub-tree-b-pale-2"),
    "tree44.101": ("blue-fir-boughs-green", "blue-fir-needles-green", "blue-fir-dense-green"),
    "tree45.101": ("spruce-needles", "spruce-boughs", "spruce-dense"),
    "tree47.101": ("palm", "palm-2"),
    "tree48.101": ("blue-fir-boughs-small", "blue-fir-needles-small"),
    "tree_a_03.101": ("cypress-green", "cypress-b-green"),
    "tree_a_03.102": ("cypress-green", "cypress-b-green"),
    "tree_a_03.103": ("cypress-green", "cypress-b-green"),
    "tree_a_03.104": ("cypress-green", "cypress-b-green"),
    "tree_a_04.101": ("birch-small-green", "birch-small-b-green"),
    "tree_a_04.102": ("birch-small-green", "birch-small-b-green"),
    "tree_a_04.103": ("birch-small-green", "birch-small-b-green"),
    "tree_a_04.104": ("birch-small-green", "birch-small-b-green"),
    "tree_a_07.101": ("cypress-olive", "cypress-b-olive"),
    "tree_a_07.102": ("cypress-olive", "cypress-b-olive"),
    "tree_a_07.103": ("cypress-olive", "cypress-b-olive"),
    "tree_a_07.104": ("cypress-olive", "cypress-b-olive"),
    "tree_a_08.101": ("birch-small-blue", "birch-small-b-blue"),
    "tree_a_08.102": ("birch-small-blue", "birch-small-b-blue"),
    "tree_a_08.103": ("birch-small-blue", "birch-small-b-blue"),
    "tree_a_08.104": ("birch-small-blue", "birch-small-b-blue"),
    "tree_b.101": ("sapling", "sapling-2"),
    "tree_big2.101": ("tree-airy", "tree-airy-b", "tree-airy-2"),
    "tree_big4.101": ("fir-needles-small", "fir-boughs-small", "fir-dense-small"),
    "tree_big4b.101": ("fir-needles", "fir-boughs", "fir-dense-wide"),
    "tree_big5.101": ("fir-needles-small-2", "fir-boughs-small-2", "fir-dense-small-2"),
    "tree_big5b.101": ("fir-needles-narrow", "fir-boughs-narrow", "fir-dense"),
    "tree_big7.101": ("poplar", "poplar-b"),
    "tree_big7b.101": ("poplar-2", "poplar-b-2"),
    "tree_burned4.101": ("burnt-tree-1", "burnt-tree-2", "burnt-tree-3"),
    "tree_huge.101": ("tree-huge", "tree-huge-2"),
    "tree_huge2.101": ("tree-huge-3", "tree-huge-4"),
    "wall_black1_d1.111": ("broken-dark-1-111-1", "broken-dark-1-111-2"),
    "wall_black1_d1.131": ("broken-dark-1-131-1", "broken-dark-1-131-2"),
    "wall_black1_d2.111": ("broken-dark-2-111-1", "broken-dark-2-111-2"),
    "wall_black1_d2.131": ("broken-dark-2-131-1", "broken-dark-2-131-2"),
    "wall_ruin_c1.111": (
        "broken-ruin-1-111-1", "broken-ruin-1-111-2", "broken-ruin-1-111-3", "broken-ruin-1-111-4", "broken-ruin-1-111-5",
    ),
    "wall_ruin_c1.131": (
        "broken-ruin-1-131-1", "broken-ruin-1-131-2", "broken-ruin-1-131-3", "broken-ruin-1-131-4", "broken-ruin-1-131-5",
    ),
    "wall_ruin_c2.111": ("broken-ruin-2-111-1", "broken-ruin-2-111-2", "broken-ruin-2-111-3"),
    "wall_ruin_c2.131": ("broken-ruin-2-131-1", "broken-ruin-2-131-2", "broken-ruin-2-131-3"),
    "wall_ruin_c3.111": ("broken-ruin-3-111-1", "broken-ruin-3-111-2", "broken-ruin-3-111-3"),
    "wall_ruin_c3.131": ("broken-ruin-3-131-1", "broken-ruin-3-131-2", "broken-ruin-3-131-3"),
    "water_floor.101": ("puddle-1", "puddle-2", "puddle-3", "puddle-4", "puddle-5"),
}


class ValidateWallKindsTest(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.root = Path(temporary_directory.name)
        for folder in ("arch", "maps", "materials"):
            (self.root / folder).mkdir()
        (self.root / "arch" / "test.arc").write_text(ARCHETYPES, encoding="utf-8")
        (self.root / "arch" / "test.anim").write_text(ANIMATION, encoding="utf-8")
        for picture in PICTURES:
            self.draw(picture)
        self.table = copy.deepcopy(TABLE)
        self.place("arch stone\nend\narch marble\nend\narch block\nend\narch roof\ndirection 1\nend\narch statue\nend\n")

    def draw(self, picture: str) -> None:
        path = self.root / "arch" / f"{picture}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")

    def place(self, things: str) -> None:
        (self.root / "maps" / "town").write_text(
            "arch map\nwidth 1\nheight 1\nend\n" + things, encoding="utf-8"
        )

    def report(self) -> dict:
        (self.root / "materials" / "kinds.json").write_text(json.dumps(self.table), encoding="utf-8")
        return validate(self.root)

    def codes(self) -> list[str]:
        return sorted({item["code"] for item in self.report()["diagnostics"]})

    def test_accepts_a_whole_table(self):
        report = self.report()
        self.assertEqual(report["diagnostics"], [])
        self.assertEqual(report["scan"]["shapes"], 4)

    def test_an_exception_changes_only_its_own_fields(self):
        found = dict(looks(self.table))
        self.assertEqual(found["wall_marble.d"]["sides"], "swapped")
        self.assertEqual(found["wall_marble.d"]["material"], "stone")
        self.assertEqual(found["wall_stone.d"]["sides"], "usual")

    def test_finds_a_used_wall_that_is_not_in_the_table(self):
        self.table["families"][0]["except"] = [{"pictures": ["wall_stone_w"], "opening": "window"}]
        self.draw("walls/wall_stone_w.111")
        self.table["sides"].pop("swapped")
        self.table["dyes"].pop("green")
        self.table["families"][0].pop("colours")
        self.assertEqual(self.codes(), ["not-in-table"])

    def test_ignores_pictures_of_other_folders_and_unused_ones(self):
        self.draw("walls/wall_new.111")
        self.assertEqual(self.codes(), [])

    def test_finds_a_picture_named_twice_or_not_in_the_art(self):
        self.table["families"][1]["pictures"] += ["wall_stone.d", "wall_ston.d"]
        self.assertEqual(self.codes(), ["no-such-picture", "picture-twice"])

    def test_finds_a_number_that_the_sides_lack(self):
        del self.table["sides"]["swapped"]["131"]
        self.assertEqual(self.codes(), ["unknown-number"])

    def test_uses_the_picture_of_the_direction(self):
        self.place("arch stone\nend\narch roof\ndirection 2\nend\n")
        self.assertEqual(self.codes(), ["unknown-number"])

    def test_finds_an_unknown_dye_of_a_piece(self):
        self.place("arch marble\nface wall_marble.d.131-c-03-00\nend\n")
        self.assertEqual(self.codes(), [])
        self.place("arch marble\nface wall_marble.d.131-04\nend\n")
        self.assertEqual(self.codes(), ["unknown-colour"])
        self.place("arch marble\nface wall_marble.d.131x\nend\n")
        self.assertEqual(self.codes(), ["unknown-ending"])

    def test_finds_unknown_and_unused_names(self):
        self.table["families"][1].update(material="rok", dye="gren")
        self.table["families"][2]["sides"] = "rof"
        self.assertEqual(
            self.codes(), ["unknown-dye", "unknown-material", "unknown-sides", "unused"]
        )

    def test_finds_fields_that_do_not_fit_the_shape(self):
        del self.table["families"][0]["thickness"]
        self.table["families"][1]["opening"] = "window"
        self.table["families"][2]["sides"] = "usual"
        self.table["sides"].pop("roof")
        self.assertEqual(
            self.codes(), ["field-of-another-shape", "missing-field", "sides-of-another-shape"]
        )

    def test_an_upper_wall_begins_above_its_foot(self):
        wall = self.table["families"][0]
        wall.update(shape="upper-wall", bottom=6, top="battlements")
        self.assertEqual(self.codes(), [])
        wall["bottom"] = 23
        self.assertEqual(self.codes(), [])
        wall["bottom"] = 24
        self.assertEqual(self.codes(), ["bottom-not-below-height"])
        for bottom in (0, 4.5):
            wall["bottom"] = bottom
            self.assertEqual(self.codes(), ["schema"])
        wall["bottom"] = 6
        wall["except"][0].update(shape="picture", why="Round.")
        self.assertEqual(self.codes(), ["field-of-another-shape"])
        wall["except"][0] = {"pictures": ["wall_marble.d"], "sides": "swapped"}
        wall.pop("bottom")
        self.assertEqual(self.codes(), ["missing-field"])
        wall.update(shape="wall", bottom=6)
        self.assertEqual(self.codes(), ["field-of-another-shape"])
        wall.update(shape="upper-wall", opening="window")
        self.assertEqual(self.codes(), ["field-of-another-shape"])

    def test_a_picture_needs_a_reason(self):
        self.table["families"][1]["except"] = [{"pictures": ["wall_new"], "shape": "picture"}]
        self.draw("walls/wall_new.111")
        self.assertEqual(self.codes(), ["missing-field"])

    def test_the_schema_refuses_unknown_fields_and_values(self):
        self.table["families"][0]["hight"] = 24
        self.assertEqual(self.codes(), ["schema"])
        self.table = copy.deepcopy(TABLE)
        self.table["dyes"]["green"] = [0.8, 1.2, 0.6]
        self.assertEqual(self.codes(), ["schema"])

    def test_materials_are_planned_or_have_whole_files(self):
        self.table["materials"]["rock"].pop("planned")
        self.assertEqual(self.codes(), ["material-without-files"])
        folder = self.root / "materials"
        (folder / "rock.png").write_bytes(ROCK)
        self.describe()
        self.assertEqual(self.codes(), [])
        self.table["materials"]["rock"]["planned"] = True
        self.assertEqual(self.codes(), [], "Its files may be there before a client draws them.")
        (folder / "rock.png").write_bytes(ROCK[:-1] + b"\x09")
        (folder / "old").mkdir()
        (folder / "old" / "other.webp").write_bytes(b"")
        damaged = ["changed-file", "file-of-no-material", "record-of-another-file"]
        self.assertEqual(self.codes(), damaged)
        del self.table["materials"]["rock"]["planned"]
        self.assertEqual(self.codes(), damaged)
        (folder / "rock.png").unlink()
        self.assertEqual(self.codes(), ["file-of-no-material", "missing-file", "record-of-another-file"])

    def describe(self, **changes) -> None:
        facts = {
            "use": "color", "scale": 1, "width": 8, "height": 8,
            "bytes": len(ROCK), "sha256": hashlib.sha256(ROCK).hexdigest(),
        }
        about = {
            "name": "rock", "map_color": "#9e9a93", "repeat": {"width": 8, "height": 8},
            "files": {"rock.png": facts}, **changes,
        }
        (self.root / "materials" / "rock.json").write_text(json.dumps(about), encoding="utf-8")
        self.record()

    def record(self) -> None:
        folder = self.root / "materials"
        (folder / "COPYING").write_text("Free.", encoding="utf-8")
        (folder / "credits.md").write_text("Ann", encoding="utf-8")
        outputs = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in folder.iterdir() if path.name.startswith(("rock", "credits"))
        }
        (folder / "materials.provenance.json").write_text(json.dumps({"outputs": outputs}), encoding="utf-8")

    def test_finds_records_that_do_not_fit_the_files(self):
        del self.table["materials"]["rock"]["planned"]
        folder = self.root / "materials"
        (folder / "rock.png").write_bytes(ROCK)
        self.describe()
        self.assertEqual(self.codes(), [])
        (folder / "credits.md").write_text("Bob", encoding="utf-8")
        self.assertEqual(self.codes(), ["record-of-another-file"])
        for text in ("{", "[]", '{"outputs": []}'):
            (folder / "materials.provenance.json").write_text(text, encoding="utf-8")
            self.assertEqual(self.codes(), ["bad-record"])
        self.record()
        record = folder / "materials.provenance.json"
        outputs = json.loads(record.read_text(encoding="utf-8"))["outputs"]
        del outputs["rock.png"]
        record.write_text(json.dumps({"outputs": outputs}), encoding="utf-8")
        self.assertEqual(self.codes(), ["record-of-another-file"])
        record.unlink()
        self.assertEqual(self.codes(), ["missing-file"])
        self.record()
        (folder / "COPYING").unlink()
        self.assertEqual(self.codes(), ["missing-file"])

    def ground(self, relief: bytes = RELIEF, **changes) -> Path:
        """Write one kind of ground, "rock" like a material of walls, and its record."""

        folder = self.root / "materials" / "ground"
        folder.mkdir(exist_ok=True)
        pictures = {"rock.png": ("color", ROCK), "rock-relief.png": ("relief", relief)}
        about = {
            "name": "rock", "map_color": "#9e9a93", "repeat": {"width": 8, "height": 8},
            "tile": {"width": 4, "height": 2},
            "height": {"file": "relief", "channel": "alpha", "flat": 128, "steps_per_pixel": 12},
            "files": {
                file: {
                    "use": use, "scale": 1, "width": 8, "height": 8,
                    "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                }
                for file, (use, data) in pictures.items()
            },
            **changes,
        }
        for file, (_, data) in pictures.items():
            (folder / file).write_bytes(data)
        about = {key: value for key, value in about.items() if value is not None}
        (folder / "rock.json").write_text(json.dumps(about), encoding="utf-8")
        (folder / "COPYING").write_text("Free.", encoding="utf-8")
        (folder / "credits.md").write_text("Ann", encoding="utf-8")
        outputs = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in folder.iterdir() if path.name.startswith(("rock", "credits"))
        }
        (folder / "materials.provenance.json").write_text(json.dumps({"outputs": outputs}), encoding="utf-8")
        self.floors({"statue.101": {"kind": "rock", "tint": [0.5, 1, 2], "turn": "y"}})
        return folder

    def floors(self, floors: dict, **changes) -> None:
        table = {"version": 1, "floors": floors, **changes}
        (self.root / "materials" / "ground-kinds.json").write_text(json.dumps(table), encoding="utf-8")

    def test_ground_has_a_folder_of_its_own(self):
        self.ground()
        report = self.report()
        self.assertEqual(report["diagnostics"], [])
        self.assertEqual((report["scan"]["ground"], report["scan"]["materials_ready"]), (1, 0))

    def test_floors_have_a_picture_and_a_kind(self):
        self.ground()
        self.assertEqual(self.report()["scan"]["floors"], 1)
        for floors, code in (
            ({"statue": {"kind": "rock"}}, "no-such-floor"),
            ({"statue.102": {"kind": "rock"}}, "no-such-floor"),
            ({"statue.101": {"kind": "stone"}}, "unknown-ground"),
            ({"wall_stone.d.111": {"kind": "rock"}}, "floor-in-both-tables"),
            ({"statue.101": {}}, "ground-schema"),
            ({"statue.101": {"kind": "../ground/rock"}}, "ground-schema"),
            ({"statue.101": {"kind": "rock", "tint": [1, 1, 2.1]}}, "ground-schema"),
            ({"statue.101": {"kind": "rock", "tint": [-1, 1, 1]}}, "ground-schema"),
            ({"statue.101": {"kind": "rock", "tint": [1, 1]}}, "ground-schema"),
            ({"statue.101": {"kind": "rock", "tint": [1, 1, 1, 1]}}, "ground-schema"),
            ({"statue.101": {"kind": "rock", "turn": "z"}}, "ground-schema"),
            ({"statue.101": {"kind": "rock", "tint_": [1, 1, 1]}}, "ground-schema"),
        ):
            self.floors(floors)
            self.assertEqual(self.codes(), [code], floors)
        for changes in ({"version": 2}, {"walls": {}}):
            self.floors({}, **changes)
            self.assertEqual(self.codes(), ["ground-schema"], changes)

    def things(self, floors=None, sets=None, place=None, sheet=None, **changes) -> None:
        """Write one thing, a table and their record, beside one kind of ground."""

        self.ground()
        self.draw("floors/field.101")
        folder = self.root / "materials" / "things"
        folder.mkdir(exist_ok=True)
        size = {"size": [8, 8], "color": "sheet.png", "relief": "sheet-relief.png"}
        whole = [1, 1, 4, 5, 2.5, 5]
        about = {
            "format": 1, "detail": 2, "sheets": {"full": size, "half": size},
            "kinds": {"tuft": {"lies": False, "variants": [{"full": place or whole, "half": whole}]}},
            **(sheet or {}),
        }
        (folder / "ground-things.json").write_text(json.dumps(about), encoding="utf-8")
        (folder / "sheet.png").write_bytes(RELIEF)
        (folder / "sheet-relief.png").write_bytes(ROCK)
        for file in ("COPYING", "credits.md"):
            (folder / file).write_text("Free.", encoding="utf-8")
        outputs = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in folder.iterdir() if path.name not in ("COPYING", "materials.provenance.json")
        }
        (folder / "materials.provenance.json").write_text(json.dumps({"outputs": outputs}), encoding="utf-8")
        table = {
            "version": 1,
            "sets": {"grass": {"way": "spread", "count": 2, "mix": {"tuft": 1}}} if sets is None else sets,
            "floors": {"statue.101": {"set": "grass"}} if floors is None else floors,
            **changes,
        }
        (self.root / "materials" / "thing-kinds.json").write_text(json.dumps(table), encoding="utf-8")

    def test_things_grow_on_floors_of_both_tables(self):
        self.things()
        report = self.report()
        self.assertEqual(report["diagnostics"], [])
        self.assertEqual(report["scan"]["thing_floors"], 1)
        rows = {"way": "rows", "count": 6, "mix": {"tuft": 1}, "fewer": "few"}
        few = {"way": "rows", "count": 2, "mix": {"tuft": 3}}
        self.things({"field.101": {"kind": "rock", "turn": "y", "set": "rows"}}, {"rows": rows, "few": few})
        self.assertEqual(self.codes(), [])
        self.things({"statue.101": {"set": "grass"}, "field.101": {"kind": "rock"}})
        self.assertEqual(self.codes(), [])

    def test_floors_with_things_name_what_is_there(self):
        grass = {"statue.101": {"set": "grass"}}
        for floor, look, codes in (
            ("field.102", {"kind": "rock"}, ["no-such-floor"]),
            ("field.101", {"kind": "stone"}, ["unknown-ground"]),
            ("field.101", {"set": "grass"}, ["ground-not-in-one-table"]),
            ("statue.101", {"kind": "rock", "set": "grass"}, ["ground-not-in-one-table"]),
            ("statue.101", {"set": "grass", "turn": "x"}, ["turn-without-ground"]),
            ("statue.101", {}, ["floor-without-anything", "unused"]),
            ("field.101", {"kind": "rock", "set": "gras"}, ["unknown-set"]),
            ("field.101", {"kind": "rock", "turn": "z"}, ["thing-schema"]),
        ):
            self.things({**grass, floor: look})
            self.assertEqual(self.codes(), codes, look)

    def test_sets_have_what_their_way_needs(self):
        whole = {"way": "spread", "count": 2, "mix": {"tuft": 1}}
        for changes, codes in (
            ({"count": None}, ["missing-field"]),
            ({"way": "chance"}, ["field-of-another-way", "missing-field"]),
            ({"share": 0.5}, ["field-of-another-way"]),
            ({"way": "rows"}, ["rows-without-turn"]),
            ({"mix": {}}, ["empty-mix"]),
            ({"mix": {"tuft": 1, "tree": 1}}, ["unknown-thing"]),
            ({"mix": {"tuft": 0}}, ["thing-schema"]),
            ({"fewer": "grass"}, ["unknown-set"]),
            ({"fewer": "none"}, ["unknown-set"]),
            ({"count": 0}, ["thing-schema"]),
            ({"way": "chance", "count": None, "share": 0.5}, []),
            ({"way": "chance", "count": None, "share": 0}, ["thing-schema"]),
        ):
            look = {key: value for key, value in {**whole, **changes}.items() if value is not None}
            self.things(sets={"grass": look})
            self.assertEqual(self.codes(), codes, changes)
        self.things(sets={"grass": whole, "more": whole})
        self.assertEqual(self.codes(), ["unused"])
        self.things(sets={"grass": whole, "more": {**whole, "fewer": "less"}, "less": {**whole, "fewer": "more"}})
        self.assertEqual([item["name"] for item in self.report()["diagnostics"]], ["less", "more"])
        self.things(sets={"grass": {**whole, "fewer": "less"}, "less": {**whole, "way": "rows"}})
        self.assertEqual(self.codes(), ["fewer-of-another-way"])

    def test_a_bad_table_of_ground_is_one_finding(self):
        self.things()
        for floors in (None, 5, []):
            self.floors(floors)
            self.assertEqual(self.codes(), ["ground-schema"], floors)
        (self.root / "materials" / "ground-kinds.json").write_text("[", encoding="utf-8")
        self.assertEqual(self.codes(), ["ground-schema"])

    def test_things_are_inside_their_sheet(self):
        for place in ([5, 1, 4, 5, 2, 2], [1, 4, 4, 5, 2, 2], [1, 1, 4, 5, 4.5, 2], [1, 1, 4, 5, 2, 6],
                      [1, 1, 0, 5, 0, 2], [1.5, 1, 4, 5, 2, 2]):
            self.things(place=place)
            self.assertEqual(self.codes(), ["place-of-thing"], place)
        self.things(place=[1, 1, 4, 5, 2])
        self.assertEqual(self.codes(), ["sheet-schema"])

    def test_finds_sheets_that_are_missing_changed_or_left_over(self):
        folder = self.root / "materials" / "things"
        self.things()
        (folder / "sheet.png").write_bytes(ROCK)
        self.assertEqual(self.codes(), ["picture-without-alpha", "record-of-another-file"])
        (folder / "sheet.png").unlink()
        self.assertEqual(self.codes(), ["missing-file", "record-of-another-file"])
        self.things()
        (folder / "old.png").write_bytes(ROCK)
        self.assertEqual(self.codes(), ["file-of-no-material"])
        (folder / "old.png").unlink()
        (folder / "COPYING").unlink()
        self.assertEqual(self.codes(), ["missing-file"])
        self.things()
        (self.root / "materials" / "thing-kinds.json").unlink()
        self.assertEqual(self.codes(), ["thing-schema"])
        size = {"size": [8, 9], "color": "sheet.png", "relief": "sheet-relief.png"}
        self.things(sheet={"sheets": {"full": size, "half": size}})
        self.assertEqual(self.codes(), ["size-of-picture"])

    def objects(
        self, pictures=None, kinds=("bed", "tree", "bow", "fir"), nothing=None, place=None, mixes=None, lying=(),
    ) -> None:
        """Write a piece of furniture, a plant, their table and their record."""

        self.draw("indoors/bed.101")
        self.draw("outdoors/tree.101")
        self.draw("ship/bow.101")
        self.draw("ship/bow_end.101")
        self.draw("trees/fir.101")
        folder = self.root / "materials" / "objects"
        folder.mkdir(exist_ok=True)
        for name, kind in zip(("indoors", "outdoors", "ship-and-more", "firs"), kinds, strict=True):
            size = {"size": [8, 8], "color": f"{name}.png", "relief": f"{name}-relief.png"}
            whole = [1, 1, 4, 5, 2, 5]
            about = {
                "format": 1, "detail": 2, "sheets": {"full": size, "half": size},
                "kinds": {kind: {"lies": kind in lying, "variants": [{"full": place or whole, "half": whole}]}},
            }
            (folder / f"{name}.json").write_text(json.dumps(about), encoding="utf-8")
            (folder / f"{name}.png").write_bytes(RELIEF)
            (folder / f"{name}-relief.png").write_bytes(ROCK)
        for file in ("COPYING", "credits.md"):
            (folder / file).write_text("Free.", encoding="utf-8")
        outputs = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in folder.iterdir() if path.name not in ("COPYING", "materials.provenance.json")
        }
        (folder / "materials.provenance.json").write_text(json.dumps({"outputs": outputs}), encoding="utf-8")
        pictures = pictures or {"bed.101": {"kind": "bed"}, "tree.101": {"kind": "tree"}}
        pictures = {"bow.101": {"kind": "bow"}, **pictures}
        table = {"version": 1, "pictures": pictures, **({} if nothing is None else {"shows_nothing": nothing})}
        (self.root / "materials" / "object-kinds.json").write_text(json.dumps(table), encoding="utf-8")
        mixes = mixes or {"fir.101": self.mix(("fir", 60), ("bow", 40))}
        table = {"version": 1, "pictures": mixes}
        (self.root / "materials" / "object-mixes.json").write_text(json.dumps(table), encoding="utf-8")

    @staticmethod
    def mix(*looks) -> dict:
        return {"seed": 7, "of": [{"look": look, "weight": weight} for look, weight in looks]}

    def test_some_old_pictures_get_several_looks(self):
        good = self.mix(("fir", 60), ("tree", 40))
        for mixes, code in (
            ({"fir.101": good, "gone.101": good}, "no-such-picture"),
            ({"fir.101": good, "bow.101": good}, "picture-in-two-tables"),
            ({"fir.101": self.mix(("fir", 60), ("tree", 41))}, "weights-not-100"),
            ({"fir.101": self.mix(("fir", 60), ("tree", 20), ("gone", 20))}, "unknown-object"),
            ({"fir.101": self.mix(("fir", 60), ("fir", 40))}, "look-twice"),
            ({"fir.101": self.mix(("fir", 100))}, "object-schema"),
            ({"fir.101": self.mix(("fir", 100), ("tree", 0))}, "object-schema"),
            ({"fir.101": {**good, "seed": 2**53}}, "object-schema"),
            ({"bow_end.101": good}, "picture-in-two-tables"),
        ):
            self.objects(mixes=mixes, nothing=["bow_end.101"])
            self.assertEqual(self.codes(), [code], mixes)
        self.objects(lying=("fir",))
        self.assertEqual(self.codes(), ["some-looks-lie"])
        self.objects(lying=("fir", "bow"))
        self.assertEqual(self.codes(), [])

    def test_trees_keep_their_looks(self):
        """A tree must never change, so neither may the seeds, the weights and the order of the looks."""

        def mix(z):
            z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9 % 2**64
            z = (z ^ z >> 27) * 0x94D049BB133111EB % 2**64
            return z ^ z >> 31

        def pick(entry, level, x, y):
            value = mix(entry["seed"])
            for part in (level, x, y):
                value = mix(value ^ part % 2**64)
            rest = value % sum(part["weight"] for part in entry["of"])
            for part in entry["of"]:
                rest -= part["weight"]
                if rest < 0:
                    return part["look"]

        # The squares of the table in docs/OBJECT_PICTURES.md.
        squares = [(0, 0, 0), (0, 1, 0), (0, 0, 1), (0, -1, -1), (0, 24, 0), (0, 1000, 2000), (1, 48, 1656), (-1, 48, 1656)]
        mixes = json.loads((ROOT / "materials" / "object-mixes.json").read_text(encoding="utf-8"))["pictures"]
        for picture, looks in KEPT.items():
            weights, picks = {
                2: ((50, 50), "01010100"), 3: ((34, 33, 33), "11120200"), 4: ((25, 25, 25, 25), "12121310"),
                5: ((20, 20, 20, 20, 20), "23131311"),
                6: ((17, 17, 17, 17, 16, 16), "23241411"),
            }[len(looks)]
            self.assertEqual(
                [(part["look"], part["weight"]) for part in mixes[picture]["of"]], [*zip(looks, weights, strict=True)]
            )
            self.assertEqual([pick(mixes[picture], *square) for square in squares], [looks[int(at)] for at in picks])
        self.assertEqual(sorted(KEPT), sorted(mixes), "Add a new mix here, too.")

    def test_objects_replace_old_pictures(self):
        self.objects()
        self.assertEqual(self.codes(), [])
        self.objects({"bed.101": {"kind": "bed", "raised": "tree", "lowers": 8}})
        self.assertEqual(self.codes(), [])
        self.objects({"bed.101": {"kind": "bed", "doubled": "tree"}})
        self.assertEqual(self.codes(), [])
        self.objects({"bed.101": {"kind": "bed", "doubled": "bed"}, "tree.101": {"kind": "tree"}})
        self.assertEqual(self.codes(), [])
        bed = {"bed.101": {"kind": "bed"}}
        for more, code in (
            ({"gone.101": {"kind": "tree"}}, "no-such-picture"),
            ({"tree.101": {"kind": "tree", "raised": "gone"}}, "unknown-object"),
            ({"tree.101": {"kind": "tree", "doubled": "gone"}}, "unknown-object"),
            ({"tree.101": {"kind": "tree", "raised": "tree", "doubled": "tree"}}, "raised-and-doubled"),
            ({}, "unused"),
            ({"tree.101": {"raised": "tree"}}, "object-schema"),
        ):
            self.objects({**bed, **more})
            self.assertEqual(self.codes(), [code], more)
        self.objects({"bed.101": {"kind": "bed"}}, kinds=("bed", "bed", "bow", "fir"))
        self.assertEqual(self.codes(), ["object-in-two-sheets"])

    def test_some_old_pictures_show_nothing(self):
        self.objects(nothing=["bow_end.101"])
        self.assertEqual(self.codes(), [])
        for nothing, code in ((["gone.101"], "no-such-picture"), (["bow.101"], "shows-something"), ([1], "object-schema")):
            self.objects(nothing=nothing)
            self.assertEqual(self.codes(), [code], nothing)

    def test_the_files_of_objects_are_whole(self):
        folder = self.root / "materials" / "objects"
        self.objects(place=[5, 1, 4, 5, 2, 2])
        self.assertEqual(self.codes(), ["place-of-thing"])
        self.objects()
        (folder / "outdoors.png").write_bytes(ROCK)
        found = validate(self.root)["diagnostics"]
        self.assertIn("objects/outdoors.png", [one.get("file") for one in found if one["code"] == "picture-without-alpha"])
        (folder / "outdoors.png").unlink()
        self.assertEqual(self.codes(), ["missing-file", "record-of-another-file"])
        self.objects()
        (folder / "old.png").write_bytes(ROCK)
        self.assertEqual(self.codes(), ["file-of-no-material"])
        (folder / "old.png").unlink()
        (folder / "outdoors.json").unlink()
        self.assertEqual(self.codes(), ["file-of-no-material", "record-of-another-file", "unknown-object"])
        (folder / "outdoors.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.codes(), ["sheet-schema"])
        self.objects()
        (self.root / "materials" / "object-kinds.json").unlink()
        self.assertEqual(self.codes(), ["object-schema"])

    def items(self, **changes) -> None:
        """Write one item, what it was coloured from, and their record."""

        folder = self.root / "materials" / "items"
        folder.mkdir(exist_ok=True)
        size = [8, 8, 4, 7.5]
        about = {
            "format": 1, "detail": 2, "pictures": {"pot_red": {"full": size, "half": size}},
            "undyed": {"pot": {"full": size, "half": size, "material": "cloth", "level": 130}},
            **changes,
        }
        (folder / "items.json").write_text(json.dumps(about), encoding="utf-8")
        self.icons({"wall_stone.d.111": "pot_red"})
        for name in ("pot", "pot-half", *(name + end for name in about["pictures"] for end in ("", "-half"))):
            (folder / f"{name}.png").write_bytes(RELIEF)
        for name in ("pot-guide", "pot-half-guide"):
            (folder / f"{name}.png").write_bytes(ROCK)
        for file in ("COPYING", "credits.md"):
            (folder / file).write_text("Free.", encoding="utf-8")
        outputs = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in folder.iterdir() if path.name not in ("COPYING", "materials.provenance.json")
        }
        (folder / "materials.provenance.json").write_text(json.dumps({"outputs": outputs}), encoding="utf-8")

    def water(self) -> dict:
        """Write water of one pixel for each side of a tile, and return its list."""

        def draw(file: str, *facts: int) -> dict:
            return self.listed("water", file, *facts)

        about = {
            "version": 1,
            "kinds": {
                kind: [
                    {
                        "map_color": "#4a9094",
                        "full": draw(f"{kind}-{depth}.png", 4, 2, 2), "half": draw(f"{kind}-{depth}-half.png", 2, 1, 2),
                    }
                    for depth in (1, 2, 3)
                ]
                for kind in ("lively", "calm", "dark")
            },
            "waves": {**draw("waves.png", 8, 8, 6), "moment": [4, 2], "columns": 2, "moments": 8},
            "rings": {**draw("rings.png", 2, 8, 6), "moment": [2, 1], "columns": 1, "moments": 8},
        }
        self.write_list("water", about)
        return about

    def listed(self, place: str, file: str, width: int, height: int, colours: int) -> dict:
        """Write a picture into a folder whose list has the hashes, and return what the list says of it."""

        data = ROCK[:16] + width.to_bytes(4, "big") + height.to_bytes(4, "big") + bytes((8, colours)) + ROCK[26:]
        (self.root / "materials" / place).mkdir(exist_ok=True)
        (self.root / "materials" / place / file).write_bytes(data)
        return {"file": file, "size": [width, height], "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    def write_list(self, place: str, about: dict) -> None:
        folder = self.root / "materials" / place
        for file in ("COPYING", "credits.md"):
            (folder / file).write_text("Free.", encoding="utf-8")
        (folder / f"{place}.json").write_text(json.dumps(about), encoding="utf-8")

    def test_the_pictures_of_lava_and_its_light_are_whole(self):
        self.ground()
        (self.root / "materials" / "rock.png").write_bytes(ROCK)
        self.describe()

        def codes(name="rock", place="ground", side=8, half=4, colours=6, **lights) -> list[str]:
            """Write lava, and lights over the ground and the wall, which have 8 x 8 pixels."""

            def draw(*facts) -> dict:
                return self.listed("lava", *facts)

            light = {"full": draw("light.png", side, side, colours), "half": draw("light-half.png", half, half, 6)}
            other = {"full": draw("other.png", 8, 8, 6), "half": draw("other-half.png", 4, 4, 6)}
            self.write_list("lava", {
                "version": 1,
                "kinds": {"lava": [
                    {"map_color": "#863e1f", "full": draw(f"{n}.png", 4, 2, 2), "half": draw(f"{n}-half.png", 2, 1, 2)}
                    for n in (1, 2, 3)
                ]},
                "waves": {**draw("waves.png", 8, 8, 6), "moment": [4, 2], "columns": 2, "moments": 8},
                "light": {"ground": {"rock": other}, "walls": {"rock": other}, place: {name: light}, **lights},
            })
            return self.codes()

        self.assertEqual(codes(), [])
        self.assertEqual(codes(name="moss"), ["light-that-fits-no-picture"])
        self.assertEqual(codes(place="walls"), [])
        self.assertEqual(codes(place="walls", name="moss"), ["light-that-fits-no-picture"])
        self.assertEqual(codes(name="../rock"), ["bad-name"])
        self.assertEqual(codes(walls={}), ["empty-list", "file-of-no-material"])
        self.assertEqual(codes(side=16, half=8), ["light-that-fits-no-picture"])
        self.assertEqual(codes(half=8), ["half-of-another-size"])
        self.assertEqual(codes(colours=2), ["picture-with-other-colours"])
        self.assertEqual(codes(place="roofs"), ["lava-schema"])

    def test_loose_slabs_fit_their_ground_and_name_old_pictures(self):
        self.ground()

        def codes(ground="rock", name="statue.101", side=8, colours=6, **fray) -> list[str]:
            fray = {"of": "rock", **(fray or {"edges": ["north", "west"]})}
            stones = {ground: self.listed("slabs", "stones.png", side, side, colours)}
            self.write_list("slabs", {"version": 1, "stones": stones, "frays": {name: fray}})
            return self.codes()

        self.assertEqual(codes(), [])
        self.assertEqual(codes(corner="back"), [])
        self.assertEqual(codes(corner="top"), ["slabs-schema"])
        self.assertEqual(codes(corner="back", edges=["north"]), ["slabs-schema"])
        self.assertEqual(codes(edges=["north", "south"]), ["edges-that-do-not-meet"])
        self.assertEqual(codes(edges=["north", "north"]), ["edges-that-do-not-meet"])
        self.assertEqual(codes(name="statue.102"), ["no-such-picture"])
        self.assertEqual(codes(of="moss", edges=["north"]), ["ground-without-stones", "unused-stones"])
        self.assertEqual(codes(ground="moss", of="moss", edges=["north"]), ["stones-that-fit-no-ground"])
        self.assertEqual(codes(side=16), ["stones-that-fit-no-ground"])
        self.assertEqual(codes(ground="../rock", of="rock", edges=["north"]), ["bad-name", "ground-without-stones", "unused-stones"])
        self.write_list("slabs", {"version": 1, "stones": {}, "frays": {}})
        (self.root / "materials" / "slabs" / "stones.png").unlink()
        self.assertEqual(self.codes(), ["empty-list"])
        self.assertEqual(codes(colours=2), ["picture-with-other-colours"])
        (self.root / "materials" / "slabs" / "stones.png").write_bytes(ROCK)
        self.assertEqual(self.codes(), ["changed-file"])

    def test_the_pictures_of_water_are_whole(self):
        folder = self.root / "materials" / "water"
        self.water()
        self.assertEqual(self.codes(), [])
        (folder / "waves.png").write_bytes(b"version https://git-lfs.github.com/spec/v1\n")
        (folder / "calm-1.png").unlink()
        rings = (folder / "rings.png").read_bytes()
        (folder / "rings.png").write_bytes(rings[:-1] + bytes((rings[-1] ^ 1,)))
        for file in ("COPYING", "credits.md"):
            (folder / file).unlink()
        (folder / "old.png").write_bytes(ROCK)
        self.assertEqual(
            [(one["code"], one["file"]) for one in self.report()["diagnostics"]],
            [
                ("missing-file", "water/COPYING"), ("missing-file", "water/credits.md"),
                ("missing-file", "water/calm-1.png"), ("changed-file", "water/waves.png"),
                ("changed-file", "water/rings.png"), ("file-of-no-material", "water/old.png"),
            ],
        )

    def test_the_list_of_water_fits_its_pictures(self):
        def of(about: dict, *keys) -> dict:
            for key in keys:
                about = about[key]
            return about

        calm = ("kinds", "calm", 0)
        for keys, change, code in (
            ((*calm, "half"), {"size": [2, 2]}, ["half-of-another-size", "size-of-picture"]),
            ((*calm, "full"), {"file": "calm-2.png"}, ["file-of-no-material", "picture-twice"]),
            ((*calm, "full"), {"file": "../rock.png"}, ["water-schema"]),
            (calm, {"map_color": "blue"}, ["water-schema"]),
            (("kinds",), {"frozen": []}, ["water-schema"]),
            (("kinds",), {"calm": []}, ["water-schema"]),
            (("waves",), {"columns": 3}, ["moments-outside-the-picture"]),
            (("waves",), {"moments": 6}, ["moments-outside-the-picture"]),
            (("waves",), {"moments": 9}, ["moments-outside-the-picture"]),
            ((), {"version": 2}, ["water-schema"]),
        ):
            with self.subTest(keys=keys, change=change):
                about = self.water()
                of(about, *keys).update(change)
                (self.root / "materials" / "water" / "water.json").write_text(json.dumps(about), encoding="utf-8")
                self.assertEqual(self.codes(), code)
        # Water is opaque, and what moves on it is not.
        about = self.water()
        waves = self.root / "materials" / "water" / "waves.png"
        data = waves.read_bytes()[:25] + bytes((2,)) + waves.read_bytes()[26:]
        waves.write_bytes(data)
        about["waves"].update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        (waves.parent / "water.json").write_text(json.dumps(about), encoding="utf-8")
        self.assertEqual(self.codes(), ["picture-with-other-colours"])

    def icons(self, pictures: dict, **more) -> None:
        table = {"version": 1, "pictures": pictures, **more}
        (self.root / "materials" / "item-kinds.json").write_text(json.dumps(table), encoding="utf-8")

    def test_an_old_picture_of_an_item_gets_a_new_one(self):
        self.items()
        self.assertEqual(self.codes(), [])
        for pictures, found in (
            ({"gone.101": "pot_red"}, "no-such-picture"), ({"wall_stone.d.111": "gone"}, "unknown-item"),
            ({"wall_stone.d.111": {"kind": "pot_red"}}, "icon-schema"), ({"wall_stone.d.111": "pot"}, "unknown-item"),
        ):
            with self.subTest(found):
                self.icons(pictures)
                self.assertEqual(self.codes(), [found])
        for names, found in ((["wall_stone.d.111"], []), (["bed.101"], ["no-icon-for-the-bag"]), ([1], ["icon-schema"])):
            with self.subTest(only_in_bags=names):
                self.icons({"wall_stone.d.111": "pot_red"}, only_in_bags=names)
                self.assertEqual(self.codes(), found)
        self.icons({"wall_stone.d.111": "pot_red"})
        path = self.root / "materials" / "items" / "items.json"
        whole = path.read_text(encoding="utf-8")
        path.write_text('{"version": 1, "pictures": null}', encoding="utf-8")
        self.assertIn("icon-schema", self.codes())
        path.write_text(whole, encoding="utf-8")
        (self.root / "materials" / "item-kinds.json").unlink()
        self.assertEqual(self.codes(), ["icon-schema"])

    def test_items_have_both_sizes_and_a_foot(self):
        folder = self.root / "materials" / "items"
        self.items()
        self.assertEqual(self.codes(), [])
        (folder / "pot_red-half.png").write_bytes(ROCK)
        self.assertEqual(self.codes(), ["picture-without-alpha", "record-of-another-file"])
        (folder / "pot_red-half.png").unlink()
        self.assertEqual(self.codes(), ["missing-file", "record-of-another-file"])
        self.items()
        (folder / "pot_blue.png").write_bytes(RELIEF)
        self.assertEqual(self.codes(), ["file-of-no-material"])
        (folder / "pot_blue.png").unlink()
        good = [8, 8, 4, 7.5]
        self.items(pictures={"pot_red": {"full": [8, 9, 4, 7], "half": good}})
        self.assertEqual(self.codes(), ["size-of-picture"])
        self.items(pictures={"pot_red": {"full": good, "half": [8, 8, 9, 7]}})
        self.assertEqual(self.codes(), ["foot-outside-the-picture"])
        self.items(pictures={"pot_red": {"full": good}})
        self.assertEqual(self.codes(), ["items-schema"])

    def test_a_picture_for_bags_is_there_and_has_no_other_one(self):
        whole = {"full": [8, 8, 4, 7.5], "half": [8, 8, 4, 7.5]}
        for red, blue, found in (
            ("pot_blue", {}, []), ("gone", {}, ["bad-picture-in-bag"]), ("pot_red", {}, ["bad-picture-in-bag"]),
            ("pot_blue", {"in_bag": "pot_red"}, ["bad-picture-in-bag"]),
        ):
            self.items(pictures={"pot_red": {**whole, "in_bag": red}, "pot_blue": {**whole, **blue}})
            self.assertEqual(self.codes(), found, (red, blue))

    def test_ground_needs_its_table(self):
        self.ground()
        (self.root / "materials" / "ground-kinds.json").unlink()
        self.assertEqual(self.codes(), ["ground-schema"])

    def test_ground_needs_a_tile_and_a_height(self):
        for changes, code in (
            ({"tile": None}, "ground-without-tile-or-height"),
            ({"height": None}, "ground-without-tile-or-height"),
            ({"tile": {"width": 3, "height": 2}}, "repeat-within-a-tile"),
            ({"tile": {"width": 0, "height": 2}}, "material-schema"),
            ({"height": {"file": "relief", "channel": "blue", "flat": 128, "steps_per_pixel": 12}}, "material-schema"),
            ({"name": "stone"}, "material-of-another-name"),
            ({"relief": ROCK + b"\x08\x02"}, "relief-without-height"),
        ):
            self.ground(**changes)
            self.assertEqual(self.codes(), [code], changes)

    def test_ground_needs_a_relief_of_full_size(self):
        folder = self.ground()
        whole = json.loads((folder / "rock.json").read_text(encoding="utf-8"))["files"]
        self.ground(files={"rock.png": whole["rock.png"]})
        self.assertIn("height-without-relief", self.codes())
        self.ground(files={**whole, "rock-relief.png": {**whole["rock-relief.png"], "scale": 0.5}})
        self.assertIn("height-without-relief", self.codes())

    def test_a_relief_of_walls_needs_no_height(self):
        del self.table["materials"]["rock"]["planned"]
        relief = ROCK + b"\x08\x02"
        (self.root / "materials" / "rock.png").write_bytes(relief)
        facts = {
            "scale": 1, "width": 8, "height": 8,
            "bytes": len(relief), "sha256": hashlib.sha256(relief).hexdigest(),
        }
        (self.root / "materials" / "rock-relief.png").write_bytes(relief)
        self.describe(files={"rock.png": {"use": "color", **facts}, "rock-relief.png": {"use": "relief", **facts}})
        self.assertEqual(self.codes(), [])

    def test_findings_in_ground_name_the_folder(self):
        folder = self.ground()
        (folder / "credits.md").write_text("Bob", encoding="utf-8")
        self.assertEqual(
            self.report()["diagnostics"], [{"code": "record-of-another-file", "file": "ground/credits.md"}]
        )
        (folder / "materials.provenance.json").write_text("[]", encoding="utf-8")
        self.assertEqual(
            [(item["code"], item["file"]) for item in self.report()["diagnostics"]],
            [("bad-record", "ground/materials.provenance.json")],
        )

    def test_finds_ground_files_that_are_missing_changed_or_left_over(self):
        folder = self.ground()
        (folder / "rock-relief.png").write_bytes(RELIEF + b"\x01")
        self.assertEqual(self.codes(), ["changed-file", "record-of-another-file"])
        (folder / "rock-relief.png").unlink()
        self.assertEqual(self.codes(), ["missing-file", "record-of-another-file"])
        folder = self.ground()
        (folder / "sand.png").write_bytes(ROCK)
        self.assertEqual(self.codes(), ["file-of-no-material"])
        (folder / "sand.png").unlink()
        # A kind that is gone, but not from the record.
        (folder / "rock.json").unlink()
        self.assertEqual(self.codes(), ["file-of-no-material", "record-of-another-file", "unknown-ground"])
        for file in ("COPYING", "credits.md", "materials.provenance.json"):
            folder = self.ground()
            (folder / file).unlink()
            found = [item for item in self.report()["diagnostics"] if item["code"] == "missing-file"]
            self.assertEqual([item["file"] for item in found], [f"ground/{file}"])

    def test_a_badly_described_material_is_a_finding_and_no_crash(self):
        del self.table["materials"]["rock"]["planned"]
        (self.root / "materials" / "rock.png").write_bytes(ROCK)
        for text in ("{", "[]", '{"name": "rock"}'):
            (self.root / "materials" / "rock.json").write_text(text, encoding="utf-8")
            self.record()
            self.assertEqual(self.codes(), ["material-schema"])
        for changes in ({"files": ["rock.png"]}, {"files": {"rock.png": {"use": "color"}}}, {"map_color": "grey"}):
            self.describe(**changes)
            self.assertEqual(self.codes(), ["material-schema"])
        self.describe(name="stone")
        self.assertEqual(self.codes(), ["material-of-another-name"])
        self.describe(files={})
        self.assertEqual(self.codes(), ["file-of-no-material", "material-without-picture", "record-of-another-file"])

    def test_finds_a_picture_of_another_size(self):
        del self.table["materials"]["rock"]["planned"]
        (self.root / "materials" / "rock.png").write_bytes(ROCK)
        self.describe(repeat={"width": 6, "height": 6}, margin=2)
        self.assertEqual(self.codes(), [])
        self.describe(repeat={"width": 8, "height": 4})
        self.assertEqual(self.codes(), ["size-of-picture"])
        self.describe(margin=2)
        self.assertEqual(self.codes(), ["size-of-picture"])
        # The description agrees with itself, but not with the file.
        for data, size in ((ROCK, 16), (b"GIF89a" + ROCK[6:], 8)):
            (self.root / "materials" / "rock.png").write_bytes(data)
            facts = {
                "use": "color", "scale": 1, "width": size, "height": size,
                "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            }
            self.describe(repeat={"width": size, "height": size}, files={"rock.png": facts})
            self.assertEqual(self.codes(), ["size-of-picture"])

    def test_names_of_a_piece_that_stays_a_picture_are_checked_too(self):
        self.table["families"].append(
            {
                "family": "new", "pictures": ["wall_new"], "shape": "picture", "why": "Broken.",
                "material": "rok", "dye": "gren", "sides": "rof",
            }
        )
        self.draw("walls/wall_new.111")
        self.assertEqual(self.codes(), ["unknown-dye", "unknown-material", "unknown-sides"])

    def test_finds_bad_names_numbers_and_colours(self):
        self.table["materials"]["stone"].update(cap="ston", worn="ston")
        self.assertEqual(self.codes(), ["unknown-material"])
        for change, code in (
            (lambda t: t["dyes"].update({"Green": [1, 1, 1]}), "bad-name"),
            (lambda t: t["materials"].update({"own": {"cap": "none", "planned": True}}), "bad-name"),
            (lambda t: t["sides"]["usual"].update({"11": {"edges": []}}), "bad-sides"),
            (lambda t: t["sides"]["usual"].update({"141": {"edges": ["south", "south"]}}), "bad-sides"),
            (lambda t: t["sides"]["usual"].update({"141": {"without": "back"}}), "bad-sides"),
            (lambda t: t["families"][0]["colours"].update({"00": "green"}), "bad-colour"),
            (lambda t: t["families"][1].update(family="roof"), "family-twice"),
            (lambda t: t["families"][2].update(eave=25), "eave-above-height"),
            (lambda t: t["families"][1].update(why="It is grey."), "field-of-another-shape"),
        ):
            self.table = copy.deepcopy(TABLE)
            change(self.table)
            self.assertIn(code, self.codes())

    def test_looks_at_every_picture_of_an_animation_without_facings(self):
        (self.root / "arch" / "wave.anim").write_text(
            "anim wave\nwall_stone.d.111\nwall_wave.101\nmina\n", encoding="utf-8"
        )
        self.draw("walls/wall_wave.101")
        self.assertEqual(self.codes(), [])
        self.place("arch stone\nend\narch marble\nanimation wave\nend\n")
        self.assertEqual(self.codes(), ["not-in-table"])

    def test_refuses_schema_keywords_that_would_be_ignored(self):
        self.assertEqual(_unsupported({"type": "object", "properties": {"a": {"uniqueItems": True}}}), {"uniqueItems"})
        self.assertEqual(_unsupported({"oneOf": [{"items": {"if": {}}}]}), {"if"})

    def test_the_command_fails_only_when_asked_to(self):
        self.table["families"][1]["pictures"].append("wall_ston.d")
        self.report()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--root", str(self.root)]), 0)
            self.assertEqual(main(["--root", str(self.root), "--check"]), 1)


if __name__ == "__main__":
    unittest.main()
