from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from tools import figure_files
from tools.content_contracts.contracts import ContractError
from tools.figure_files import added_places, main, read_figure, split
from tools.tests.test_validate_figures import png
from tools.validate_choices import read_shapes
from tools.validate_figures import SHARED_FILES, validate
from tools.world_conversion.dyes import read_figures


NAMES = ("body", "hair", "hair_braid", "braid_tips", "robe", "over", "low")


def frames(sheet: int, x: int = 0) -> dict:
    return {"stand": [[[sheet, x, 0, 4, 6, 2, 1], None] for _ in range(8)]}


def shape(sheet: int, x: int = 0, **more) -> dict:
    return {"place": "head", "areas": ["cloth"], "art": {"person": {"frames": frames(sheet, x)}}, **more}


def whole(size: str = "") -> dict:
    """Return a figure file with plain hair, a style with tips, a robe and a cloak with a stand-in."""

    return {
        "format": "tilewright.figure/1",
        "pixels": 1 if size else 2,
        "frame": [10, 12],
        "feet": [5, 11],
        "sheets": [
            {"size": [8, 6], "color": f"{name}{size}.png", "guide": f"{name}{size}.guide.png"} for name in NAMES
        ],
        "actions": {"stand": {"millis": [100, 100]}},
        "rest": "stand",
        "places": [{"name": "head", "lift": 1}],
        "bodies": {"man": {"build": "person", "art": {"frames": frames(0)}, "wears": ["skin"]}},
        "shapes": {
            "skin": shape(0, 4),
            "hair": shape(1),
            "hair_braid": shape(2),
            "hair_braid_tips": shape(3),
            "robe": shape(4),
            "cloak": shape(5, instead="cloak_over"),
            "cloak_over": shape(6),
            "belt": shape(4, 4),
        },
    }


def with_a_gap(size: str = "") -> dict:
    """Return the figure file with tips that show only in the first of two pictures of a side."""

    figure = whole(size)
    figure["shapes"]["hair_braid"]["art"]["person"]["frames"]["stand"][3][1] = [2, 4, 0, 4, 6, 2, 1]
    return figure


class FigureFilesTest(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.root = Path(temporary_directory.name)
        self.folder = self.root / "figures" / "man"
        self.folder.mkdir(parents=True)
        for name in SHARED_FILES:
            (self.root / "figures" / name).write_text("Ann", encoding="utf-8")
        self.has_of_its_own()
        self.files = {}
        for size in ("", ".half"):
            figure = whole(size)
            for sheet in figure["sheets"]:
                for use in ("color", "guide"):
                    (self.folder / sheet[use]).write_bytes(png(8, 6))
            small, parts = split(figure, f"man{size}")
            self.files |= {f"man{size}.figure.json": small, **parts}
        self.path = self.folder / "man.figure.json"
        self.write()

    def has_of_its_own(self, *shapes: str) -> None:
        own = [{"option": 4, "shape": name} for name in shapes]
        peoples = [{"bodies": [{"figure": "man", "own": own}, {"figure": "woman", "own": [{"shape": "robe"}]}]}]
        (self.root / "figures" / "choices.json").write_text(json.dumps({"peoples": peoples}), encoding="utf-8")

    def write(self) -> None:
        for name, value in self.files.items():
            (self.folder / name).write_text(json.dumps(value), encoding="utf-8")

    def found(self) -> list[dict]:
        return validate(self.root)["diagnostics"]

    def refuses(self, words: str) -> None:
        self.write()
        with self.assertRaisesRegex(ContractError, words):
            read_figure(self.path)
        self.assertEqual({item["code"] for item in self.found()}, {"bad-figure-file"})

    def test_each_kind_of_piece_gets_a_part(self):
        self.assertEqual(
            {label: list(part["shapes"]) for label, part in self.files["man.figure.json"]["parts"].items()},
            {
                "cloak": ["cloak", "cloak_over"],
                "hair_braid": ["hair_braid", "hair_braid_tips"],
                # They share a sheet.
                "robe": ["robe", "belt"],
            },
        )
        self.assertEqual(list(self.files["man.figure.json"]["shapes"]), ["skin", "hair"])

    def test_equal_places_are_written_once(self):
        tips = self.files["man.hair_braid.json"]["shapes"]["hair_braid_tips"]
        self.assertEqual(tips["art"], {"person": {"like": "hair_braid", "sheets": {"0": 1}}})

    def test_a_split_file_reads_like_the_whole_one(self):
        figure, parts = read_figure(self.path)
        self.assertEqual(sorted(parts), ["man.cloak.json", "man.hair_braid.json", "man.robe.json"])
        self.assertEqual(added_places(whole(), figure), [])
        self.assertEqual(set(figure["shapes"]), set(whole()["shapes"]))
        self.assertEqual(split(figure, "man")[1].keys(), set(parts))

    def test_the_comparison_finds_every_other_value(self):
        for change in (
            lambda figure: figure.update(rest="walk"),
            lambda figure: figure["shapes"].pop("robe"),
            lambda figure: figure["shapes"]["robe"].update(areas=["steel"]),
            lambda figure: figure["shapes"]["robe"]["art"]["person"].update(points={"tip": {}}),
            lambda figure: figure["shapes"]["robe"]["art"]["person"]["frames"]["stand"][2].__setitem__(0, [4, 0, 0, 4, 6, 2, 2]),
            lambda figure: figure["shapes"]["robe"]["art"]["person"]["frames"]["stand"][2].__setitem__(0, None),
            lambda figure: figure["bodies"]["man"]["art"]["frames"]["stand"][2].__setitem__(0, [1, 0, 0, 4, 6, 2, 1]),
        ):
            other = whole()
            change(other)
            with self.assertRaises(ContractError):
                added_places(whole(), other)

    def test_a_layer_may_show_less_than_what_it_lies_on(self):
        figure = with_a_gap()
        small, parts = split(figure, "man")
        self.files = {"man.figure.json": small, **parts}
        self.write()
        self.assertEqual(added_places(figure, read_figure(self.path)[0]), [("braid_tips.png", [4, 0, 4, 6, 2, 1])])

    def test_a_side_without_a_picture_stays_visible_to_the_check(self):
        for size in ("", ".half"):
            figure = whole(size)
            figure["shapes"]["hair_braid_tips"]["art"]["person"]["frames"]["stand"][3] = None
            small, parts = split(figure, f"man{size}")
            self.files |= {f"man{size}.figure.json": small, **parts}
        self.write()
        self.assertEqual({(item["code"], item["facing"]) for item in self.found()}, {("nothing-to-see", 3)})

    def test_all_checks_see_the_pieces_of_parts(self):
        self.assertEqual(self.found(), [])
        self.assertEqual(validate(self.root)["scan"], {"bodies": 1, "pictures": 28})
        self.assertEqual(set(read_shapes(self.root)["man"]), set(whole()["shapes"]))
        self.assertEqual(read_figures(self.root)["man"]["cloak_over"], ["cloth"])

    def test_finds_what_is_wrong_in_a_part(self):
        good = copy.deepcopy(self.files)
        robe = ("shapes", "robe", "art", "person", "frames", "stand")

        def at(name: str, *keys):
            value = self.files[name]
            for key in keys:
                value = value[key]
            return value

        for change, code in (
            (lambda: at("man.robe.json", *robe, 0).__setitem__(0, [0, 5, 0, 4, 6, 2, 1]), "frame-outside"),
            (lambda: at("man.robe.json", *robe, 0).__setitem__(0, [1, 0, 0, 4, 6, 2, 1]), "frame-outside"),
            (lambda: at("man.robe.json", *robe).__setitem__(3, None), "nothing-to-see"),
            (lambda: at("man.robe.json", *robe, 0).append(None), "number-of-frames"),
            (lambda: at("man.robe.json", "shapes", "robe").update(areas=[]), "half-size-differs"),
            (lambda: at("man.robe.json", "sheets", 0).update(size=[9, 6]), "sheet-missing-or-of-another-size"),
            # Not a sheet of the figure file, though the parts have more.
            (lambda: at("man.figure.json", "bodies", "man", "art", "frames", "stand", 0, 0).__setitem__(0, 3), "frame-outside"),
        ):
            self.files = copy.deepcopy(good)
            change()
            self.write()
            self.assertIn(code, {item["code"] for item in self.found()})

    def test_refuses_parts_that_do_not_fit(self):
        good = copy.deepcopy(self.files)
        for words, change in {
            "not a part": lambda f, p: p.update(format="tilewright.figure/1"),
            "not a part of": lambda f, p: p.update(actions={}),
            "other pixels": lambda f, p: p.update(pixels=1),
            "other pixels, frame": lambda f, p: p.update(feet=[5, 10]),
            "other shapes": lambda f, p: p["shapes"].pop("belt"),
            "other shapes or places": lambda f, p: p["shapes"]["robe"].update(place="feet"),
            "is in another part": lambda f, p: p["shapes"]["robe"].update(instead="cloak"),
            "is in two files": lambda f, p: f["parts"]["cloak"]["shapes"].update(robe="head"),
            "in two files": lambda f, p: f["parts"]["cloak"]["shapes"].update(hair="head"),
            "a file of its own": lambda f, p: f["parts"]["cloak"].update(file="man.robe.json"),
            "beside the figure file": lambda f, p: f["parts"]["robe"].update(file="../man.robe.json"),
            "wears a shape of a part": lambda f, p: f["bodies"]["man"].update(wears=["robe"]),
            "the instead of one": lambda f, p: f["shapes"]["hair"].update(instead="robe"),
            "other fields": lambda f, p: f["parts"]["cloak"].update(size=1),
            "loaded twice": lambda f, p: p["sheets"].append(f["sheets"][0]),
            "KeyError": lambda f, p: p["shapes"]["robe"].pop("art"),
        }.items():
            self.files = copy.deepcopy(good)
            change(self.files["man.figure.json"], self.files["man.robe.json"])
            self.refuses(words)
        self.files = good
        self.write()
        (self.folder / "man.robe.json").unlink()
        with self.assertRaises(ContractError):
            read_figure(self.path)

    def test_refuses_a_likeness_that_does_not_fit(self):
        good = copy.deepcopy(self.files)
        for words, change in {
            "no art of its own": lambda tips, part: tips.update(like="robe"),
            "no art of its own in": lambda tips, part: tips.update(like="hair_braid_tips"),
            "of its own in this": lambda tips, part: tips.update(points={}),
            "other sheets": lambda tips, part: tips.update(sheets={}),
            "other sheets than": lambda tips, part: tips.update(sheets={"00": 1}),
            "no sheet 2": lambda tips, part: tips.update(sheets={"0": 2}),
            "another size": lambda tips, part: part["sheets"][1].update(size=[8, 7]),
        }.items():
            self.files = copy.deepcopy(good)
            part = self.files["man.hair_braid.json"]
            change(part["shapes"]["hair_braid_tips"]["art"]["person"], part)
            self.refuses(words)

    def test_finds_a_part_that_no_figure_file_names(self):
        (self.folder / "man.hood.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.found(), [{"code": "file-of-no-figure", "file": "man/man.hood.json"}])

    def split_again(self) -> str:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([str(self.path)]), 0)
        return output.getvalue()

    def test_splitting_again_changes_nothing(self):
        self.split_again()
        before = {path.name: path.read_bytes() for path in self.folder.iterdir()}
        self.assertIn("3 parts", self.split_again())
        self.assertEqual({path.name: path.read_bytes() for path in self.folder.iterdir()}, before)

    def test_what_a_body_has_of_its_own_stays_in_the_figure_file(self):
        self.has_of_its_own("cloak", "hair_braid")
        self.assertIn("2 parts", self.split_again())
        small = json.loads(self.path.read_text(encoding="utf-8"))
        # The stand-in comes along, and the tips are only for those who choose them.
        self.assertEqual(set(small["shapes"]), {"skin", "hair", "hair_braid", "cloak", "cloak_over"})
        self.assertEqual(list(small["parts"]), ["hair_braid", "robe"])
        self.assertEqual(added_places(whole(), read_figure(self.path)[0]), [])

    def test_the_real_bodies_have_their_own_pieces_in_the_figure_file(self):
        figures = Path(__file__).resolve().parents[2] / "figures"
        choices = json.loads((figures / "choices.json").read_text(encoding="utf-8"))
        # A body that belongs to no people, such as that of a child, has nothing there.
        bodies = {row["figure"] for people in choices["peoples"] for row in people["bodies"]}
        self.assertLessEqual({"man", "woman", "dwarf_man", "dwarf_woman", "thelra_man", "thelra_woman"}, bodies)
        for path in sorted(path for body in bodies for path in figures.glob(f"{body}/*.figure.json")):
            own = figure_files.own_shapes(figures, path.parent.name)
            self.assertTrue(own, path.name)
            self.assertLessEqual(own, json.loads(path.read_text(encoding="utf-8"))["shapes"].keys(), path.name)

    def test_splitting_removes_a_part_that_is_gone(self):
        figure = whole()
        for name in ("robe", "belt"):
            figure["shapes"].pop(name)
        small, parts = split(figure, "man")
        # As if the robe had had a part of another name.
        small["parts"]["cape"] = {**small["parts"].pop("cloak"), "file": "man.cape.json"}
        self.files = {"man.figure.json": small, "man.cape.json": parts["man.cloak.json"], "man.hair_braid.json": parts["man.hair_braid.json"]}
        for path in self.folder.glob("*.json"):
            path.unlink()
        self.write()
        self.split_again()
        self.assertEqual(
            sorted(path.name for path in self.folder.glob("*.json")),
            ["man.cloak.json", "man.figure.json", "man.hair_braid.json"],
        )

    def test_writes_nothing_where_a_layer_would_show_more(self):
        for path in self.folder.glob("*.json"):
            path.unlink()
        self.files = {"man.figure.json": with_a_gap()}
        self.write()
        with mock.patch.object(figure_files, "_hidden", return_value=False) as hidden:
            with self.assertRaisesRegex(ContractError, "not clear"):
                main([str(self.path)])
        hidden.assert_called_once_with(self.folder / "braid_tips.png", [[4, 0, 4, 6, 2, 1]])
        self.assertEqual([path.name for path in self.folder.glob("*.json")], ["man.figure.json"])

    def test_a_full_disk_loses_nothing(self):
        for path in self.folder.glob("*.json"):
            path.unlink()
        self.files = {"man.figure.json": whole()}
        self.write()
        write, count = Path.write_text, []

        def full(path: Path, *text, **more) -> int:
            count.append(path)
            if len(count) == 7:  # The first four are read back to compare them.
                raise OSError("No space left on device")
            return write(path, *text, **more)

        with mock.patch.object(Path, "write_text", full), self.assertRaises(OSError):
            main([str(self.path)])
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), whole())
        self.assertEqual([path.name for path in self.folder.iterdir() if path.suffix != ".png"], ["man.figure.json"])

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "only splitting needs Pillow")
    def test_sees_whether_a_picture_is_clear(self):
        from PIL import Image

        picture = Image.new("RGBA", (8, 6))
        picture.putpixel((5, 2), (0, 0, 0, 1))
        path = self.folder / "body.png"
        picture.save(path)
        self.assertTrue(figure_files._hidden(path, [[0, 0, 5, 6, 0, 0]]))
        self.assertFalse(figure_files._hidden(path, [[0, 0, 5, 6, 0, 0], [5, 0, 1, 6, 0, 0]]))


if __name__ == "__main__":
    unittest.main()
