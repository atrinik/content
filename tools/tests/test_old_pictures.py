from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from tools import old_pictures
from tools.old_pictures import NEW, OLD, WAITS, Count, Pictures, Row, World, compare, main, read


ROOT = Path(__file__).resolve().parents[2]
PROTOS = {
    "grass": {"layer": "floor", "image": "grassd_1.101"},
    "deep": {"layer": "floor", "image": "water_dk.101"},
    "tree": {"layer": "wall", "image": "tree_big.101"},
    "statue": {"layer": "wall", "image": "statue_of_nobody.101"},
    "small_statue": {"base": "statue", "layer": "wall"},
    "wall": {"layer": "wall", "kind": "wall", "image": "wall_stone1.d.111"},
    "kobold": {"layer": "living", "kind": "monster", "animation": "kobold", "image": "kobold.131",
               "is_animated": True},
    "somebody": {"layer": "living", "kind": "monster", "animation": "human_male"},
    "spawn_point": {"layer": "sys", "kind": "spawn_point"},
    "trap": {"layer": "item", "image": "spikes.101", "is_hidden_from_players": True},
    "loot": {"layer": "item", "image": "some_item.101"},
    "big_a": {"layer": "wall", "image": "gazer_big.101", "part": {"shape": 3, "number": 0}},
    "big_b": {"layer": "wall", "image": "gazer_big.101", "part": {"shape": 3, "number": 1}},
}


def thing(proto: str, x: int, y: int, **rest: object) -> dict:
    return {"at": [x, y], "proto": proto, **rest}


class OldPicturesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.art = Pictures(ROOT)

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.protos = dict(PROTOS)
        self.objects = [
            thing("tree", 0, 0),
            thing("tree", 1, 1),
            thing("statue", 0, 1),
            thing("wall", 1, 0),
        ]

    def count(self) -> Count:
        world = self.root / "world"
        for name, fields in self.protos.items():
            self.put(world / "defs/proto" / f"{name}.jsonc", {"id": name, "fields": fields})
        self.put(world / "planes/town/zones.jsonc", {"zones": [
            {"id": "here", "properties": {"region": "brynknot"}},
            {"id": "far", "properties": {"region": "asteria"}},
        ]})
        self.put(world / "planes/town/layers/0/0_0.jsonc", {
            "terrain": {
                "floor": {"palette": {"g": "grass", "w": "deep"}, "rows": ["gg", "w."]},
                "zone": {"palette": {"h": "here", "f": "far"}, "rows": ["hh", "ff"]},
            },
            "objects": self.objects,
        })
        return Count(World(world), self.art)

    @staticmethod
    def put(path: Path, value: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    def states(self, *names: str) -> dict[str, set[str]]:
        rows = self.count().rows
        return {name: {look.state for look in rows if look.picture == name} for name in names}

    def test_a_kind_of_water_is_the_same_picture(self) -> None:
        before = self.count().rows
        self.protos["deep"] = {"layer": "floor", "image": "water_dk_dark.101"}
        self.assertEqual(self.count().rows, before)

    def test_counts_by_picture_and_area(self) -> None:
        kept = self.count().kept
        self.assertEqual(kept["grassd_1.101", WAITS], ("Ground", Row(2, 2)))
        self.assertEqual(kept["water_dk.101", OLD], ("Water and lava", Row(1, 0)))
        self.assertEqual(kept["tree_big.101", WAITS], ("Trees", Row(2, 1)))
        self.assertEqual(kept["some_item.101", OLD][1], Row(0, 0))
        self.assertNotIn("spikes.101", {picture for picture, _ in kept})

    def test_a_wall_is_new_unless_it_is_more_than_that(self) -> None:
        self.assertEqual(self.states("wall_stone1.d.111"), {"wall_stone1.d.111": {NEW}})
        self.objects.append(thing("wall", 1, 1, fields={"light": {"strength": 3}}))
        self.assertEqual(self.states("wall_stone1.d.111"), {"wall_stone1.d.111": {NEW, OLD}})

    def test_a_colour_without_light_and_a_walls_steps(self) -> None:
        self.objects = [thing("wall", 1, 1, fields={"light": {"color": "a060ff"}})]
        self.assertEqual(self.states("wall_stone1.d.111"), {"wall_stone1.d.111": {NEW}})
        self.objects = [thing("wall", 1, 1, fields={"animation_step_seconds": 0.5})]
        self.assertIn(OLD, self.states("wall_stone1.d.111")["wall_stone1.d.111"])

    def test_carried_things_are_listed_as_on_no_map(self) -> None:
        key = {"proto": "loot", "fields": {"image": "other_item.101"}}
        bag = {"proto": "loot", "inventory": [key]}
        self.objects.append(thing("statue", 0, 0, inventory=[bag]))
        self.assertEqual(self.count().kept["other_item.101", OLD][1], Row(0, 0))

    def test_creatures_that_do_not_move_show_their_picture(self) -> None:
        still = {"image": "axe.101", "is_animated": False}
        self.objects.append(thing("kobold", 0, 0, fields=still))
        shown = {(look.picture, look.state) for look, row in self.count().rows.items() if row.everywhere}
        self.assertIn(("axe.101", WAITS), shown)
        self.assertNotIn(("kobold", WAITS), shown)

    def test_children_are_new_and_creatures_with_a_figure_wait(self) -> None:
        living = {"layer": "living", "kind": "monster", "is_animated": True}
        self.protos |= {name: {**living, "animation": name} for name in ("childm2", "rat_a")}
        self.assertEqual(self.states("childm2", "rat_a"), {"childm2": {NEW}, "rat_a": {WAITS}})

    def test_creatures_count_where_they_come_from(self) -> None:
        self.objects.append(thing("spawn_point", 0, 0, inventory=[
            {"proto": "kobold", "count": 3}, {"proto": "somebody"}, {"proto": "loot"},
        ]))
        count = self.count()
        self.assertEqual(count.kept["kobold", WAITS], ("Creatures and people", Row(3, 3)))
        self.assertEqual(count.kept["some_item.101", OLD][1], Row(0, 0))
        self.assertEqual({look.state for look in count.rows if look.picture == "human_male"}, {NEW})

    def test_a_lamp_that_is_out_shows_its_own_picture(self) -> None:
        lamp = {"layer": "item", "kind": "lamp", "image": "lamp_unlit.101", "animation": "lamp"}
        self.protos |= {"lamp": {**lamp, "is_animated": False}, "burning": {**lamp, "is_animated": True}}
        self.objects = [thing("lamp", 0, 0)]
        shown = {look.picture: row for look, row in self.count().rows.items()}
        self.assertEqual([shown[name].everywhere for name in ("lamp_lit1.101", "lamp_unlit.101")], [0, 1])
        self.objects = [thing("lamp", 0, 0, fields={"is_animated": True})]
        shown = {look.picture: row for look, row in self.count().rows.items()}
        self.assertEqual([shown[name].everywhere for name in ("lamp_lit1.101", "lamp_unlit.101")], [1, 0])

    def test_a_picture_for_the_bag_is_on_no_map(self) -> None:
        self.protos["scroll"] = {"layer": "item", "image": "food.101", "inventory_picture": "scroll_fire.101"}
        self.objects = [thing("scroll", 0, 0)]
        rows = {look.picture: (look.state, row) for look, row in self.count().rows.items()}
        self.assertEqual(rows["scroll_fire.101"], (WAITS, Row(0, 0)))

    def test_furniture_and_items_with_a_new_picture_wait(self) -> None:
        self.protos["bed"] = {"layer": "wall", "image": "bed_1a.111"}
        self.protos["axe"] = {"layer": "item", "image": "axe.101"}
        self.assertEqual(self.states("bed_1a.111", "axe.101"), {"bed_1a.111": {WAITS}, "axe.101": {WAITS}})

    def test_a_large_thing_counts_once(self) -> None:
        self.objects += [thing("big_a", 0, 0), thing("big_b", 1, 0)]
        self.assertEqual(self.count().kept["gazer_big.101", OLD][1].everywhere, 1)

    def test_a_definition_has_the_picture_of_its_base(self) -> None:
        self.objects.append(thing("small_statue", 0, 0))
        self.assertEqual(self.count().kept["statue_of_nobody.101", OLD][1], Row(2, 1))

    def test_the_list_need_not_follow_the_numbers(self) -> None:
        listed = self.listed()
        self.objects += [thing("tree", 0, 1), thing("statue", 1, 1)]
        self.assertEqual(compare(self.count(), listed), ([], []))

    def test_a_picture_that_was_on_no_map_has_to_be_listed(self) -> None:
        listed = self.listed()
        self.objects.append(thing("loot", 0, 0))
        lacks, loses = compare(self.count(), listed)
        self.assertEqual([line.split("\t")[0] for line in lacks], ["some_item.101"])
        self.assertEqual([line.split("\t")[3] for line in loses], ["0"])

    def test_a_new_picture_and_one_that_is_gone(self) -> None:
        listed = self.listed()
        self.protos["pillar"] = {"layer": "wall", "image": "pillar_new.101"}
        self.objects = [each for each in self.objects if each["proto"] != "tree"]
        lacks, loses = compare(self.count(), listed)
        self.assertIn("pillar_new.101", {line.split("\t")[0] for line in lacks})
        self.assertEqual([line.split("\t")[0] for line in loses], ["tree_big.101"])

    def listed(self) -> dict[tuple[str, str], str]:
        old_pictures.write(self.count(), self.root / "list.tsv")
        return read(self.root / "list.tsv")

    def test_the_line_and_the_table(self) -> None:
        count = self.count()
        waits = "(2 have a replacement that is not drawn yet)"
        self.assertEqual(
            count.line(),
            f"Old pictures left: 2 {waits} in the first area, 4 {waits} on all maps.",
        )
        self.assertIn("| Trees | 0 / 0 | 1 / 2 | 0 / 0 | 1 / 1 |", old_pictures.table(count))

    def test_a_broken_list_is_refused(self) -> None:
        path = self.root / "list.tsv"
        for text in ("", "picture\n", "\t".join(old_pictures.HEADER) + "\na\tb\n"):
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                read(path)

    def test_a_folder_without_a_world_is_refused(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
            main([str(self.root), "--root", str(ROOT)])
        self.assertIn("no converted world", err.getvalue())

    def test_the_command_says_what_to_change(self) -> None:
        self.count()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main([str(self.root), "--root", str(ROOT)]), 1)
        self.assertIn("Take out in tools/old_pictures.tsv", out.getvalue())


class ListTests(unittest.TestCase):
    def test_the_list_can_be_read(self) -> None:
        self.assertTrue(read(ROOT / old_pictures.LIST))


if __name__ == "__main__":
    unittest.main()
