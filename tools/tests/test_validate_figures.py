from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest

from tools.validate_figures import SHARED_FILES, main, validate


def png(width: int, height: int) -> bytes:
    """Return the start of a PNG file, which is all that the check reads."""

    return b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + width.to_bytes(4, "big") + height.to_bytes(4, "big")


STAND = [[[0, 0, 0, 4, 6, 2, 1], None] for _ in range(8)]
FIGURE = {
    "format": "tilewright.figure/1",
    "pixels": 2,
    "frame": [10, 12],
    "feet": [5, 11],
    "sheets": [{"size": [8, 6], "color": "man.body.png", "guide": "man.body.guide.png"}],
    "actions": {"stand": {"millis": [100, 100]}},
    "rest": "stand",
    "places": [{"name": "head", "lift": 1}],
    "bodies": {"man": {"build": "person", "art": {"frames": {"stand": STAND}}}},
    "shapes": {
        "hat": {
            "place": "head", "areas": ["cloth"],
            "art": {"person": {"frames": {"stand": [[[0, 4, 0, 4, 6, 6, 6], None] for _ in range(8)]}}},
        }
    },
}


class ValidateFiguresTest(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.root = Path(temporary_directory.name)
        self.folder = self.root / "figures" / "man"
        self.folder.mkdir(parents=True)
        for name in SHARED_FILES:
            (self.root / "figures" / name).write_text("Ann", encoding="utf-8")
        self.whole = copy.deepcopy(FIGURE)
        self.half = copy.deepcopy(FIGURE)
        self.half["pixels"] = 1
        self.half["sheets"][0].update(color="man.body.half.png", guide="man.body.half.guide.png")
        for name in ("man.body", "man.body.half"):
            for end in (".png", ".guide.png"):
                (self.folder / (name + end)).write_bytes(png(8, 6))

    def report(self) -> dict:
        for name, figure in (("man.figure.json", self.whole), ("man.half.figure.json", self.half)):
            (self.folder / name).write_text(json.dumps(figure), encoding="utf-8")
        return validate(self.root)

    def codes(self) -> list[str]:
        return sorted({item["code"] for item in self.report()["diagnostics"]})

    def test_accepts_whole_figures(self):
        report = self.report()
        self.assertEqual(report["diagnostics"], [])
        self.assertEqual(report["scan"], {"bodies": 1, "pictures": 4})

    def test_finds_pictures_that_are_missing_or_of_another_size(self):
        code = ["sheet-missing-or-of-another-size"]
        guide = self.folder / "man.body.guide.png"
        for data in (png(8, 7), b"version https://git-lfs.github.com/spec/v1\n"):
            guide.write_bytes(data)
            self.assertEqual(self.codes(), code)
        guide.unlink()
        self.assertEqual(self.codes(), code)
        guide.symlink_to(self.folder / "man.body.png")
        self.assertEqual(self.codes(), code)

    def test_a_figure_file_names_only_pictures_beside_it(self):
        (self.root / "figures" / "up.png").write_bytes(png(8, 6))
        self.whole["sheets"][0]["color"] = "../up.png"
        self.assertIn("sheet-missing-or-of-another-size", self.codes())

    def test_finds_frames_outside_their_picture_or_box(self):
        for frame in (
            [1, 0, 0, 4, 6, 2, 1], [-1, 0, 0, 4, 6, 2, 1], [0, 5, 0, 4, 6, 2, 1], [0, 0, 1, 4, 6, 2, 1],
            [0, -1, 0, 4, 6, 2, 1], [0, 0, 0, 0, 6, 2, 1], [0, 0, 0, 4, 6, 7, 1], [0, 0, 0, 4, 6, 2, 7],
            [0, 0, 0, 4, 6, -1, 1], [0, 0, 0, 4, 6, 2, -1],
        ):
            self.whole = copy.deepcopy(FIGURE)
            self.whole["shapes"]["hat"]["art"]["person"]["frames"]["stand"][0][0] = frame
            self.assertEqual(self.codes(), ["frame-outside"], frame)

    def test_finds_actions_with_other_frames_or_facings(self):
        frames = self.whole["bodies"]["man"]["art"]["frames"]
        frames["stand"][0].append(None)
        self.assertEqual(self.codes(), ["half-size-differs", "number-of-frames"])
        frames["stand"] = [STAND[0]] * 7
        self.assertEqual(self.codes(), ["half-size-differs", "unknown-action-or-facings"])
        frames.clear()
        frames["dance"] = [STAND[0]] * 8
        self.assertEqual(self.codes(), ["half-size-differs", "nothing-to-see", "unknown-action-or-facings"])

    def test_every_piece_can_be_seen_from_all_sides_in_all_actions(self):
        hats = [figure["shapes"]["hat"]["art"]["person"]["frames"] for figure in (self.whole, self.half)]
        for nothing in (None, [None, None]):
            for frames in hats:
                frames["stand"][3] = nothing
            self.assertEqual(self.codes(), ["nothing-to-see"])
        for frames in hats:
            frames["stand"][3] = STAND[0]
        self.assertEqual(self.codes(), [])
        for frames in hats:
            frames.clear()
        self.assertEqual(self.codes(), ["nothing-to-see"])

    def test_a_soft_layer_shows_from_one_side_at_least(self):
        choices = self.root / "figures" / "choices.json"
        choices.write_text(json.dumps({"options": [{"layers": [{"ending": "_tips"}]}, {}]}), encoding="utf-8")
        for name in ("hat_tips", "hat_tips_low", "hat_tip"):
            for figure in (self.whole, self.half):
                figure["shapes"] = {"hat": figure["shapes"]["hat"], name: copy.deepcopy(FIGURE["shapes"]["hat"])}
            frames = self.half["shapes"][name]["art"]["person"]["frames"]
            frames["stand"][1:] = [None] * 7
            soft = name != "hat_tip"
            self.assertEqual(self.codes(), [] if soft else ["half-size-differs", "nothing-to-see"], name)
            frames["stand"][0] = [None, None]
            self.assertEqual(self.codes(), ["nothing-to-see"] if soft else ["half-size-differs", "nothing-to-see"], name)
            self.half["shapes"][name]["areas"] = []
            self.assertIn("half-size-differs", self.codes())
        choices.write_text("[]", encoding="utf-8")
        self.assertIn("nothing-to-see", self.codes())

    def points(self, entry, frames: int = 2, facings: int = 8, action: str = "stand") -> None:
        for figure in (self.whole, self.half):
            tip = {action: [[entry] * frames, *[None] * (facings - 1)]}
            figure["shapes"]["hat"]["art"]["person"]["points"] = {"tip": tip}

    def test_points_have_a_place_for_each_frame(self):
        for entry in ([2.5, 3, 1], [-4, 20.1, 0], None):
            self.points(entry)
            self.assertEqual(self.codes(), [], entry)
        for entry in ([2, 3, 2], [2, 3, True], [2, "3", 1], [True, 3, 1]):
            self.points(entry)
            self.assertEqual(self.codes(), ["bad-point"], entry)
        self.points([2, 3])
        self.assertEqual(self.codes(), ["bad-figure-file"])
        self.points([2, 3, 1], frames=3)
        self.assertEqual(self.codes(), ["number-of-frames"])
        for changes in ({"facings": 7}, {"action": "dance"}):
            self.points([2, 3, 1], **changes)
            self.assertEqual(self.codes(), ["unknown-action-or-facings"], changes)

    def test_both_sizes_have_the_same_points(self):
        self.points([2, 3, 1])
        art = self.half["shapes"]["hat"]["art"]["person"]
        art["points"]["tip"]["stand"] = [[[1, 1.5, 1]] * 2, *[None] * 7]
        self.assertEqual(self.codes(), [])
        # At the edge of the body, a pixel decides what lies in front, and each size has its own.
        art["points"]["tip"]["stand"] = [[[1, 1.5, 0]] * 2, *[None] * 7]
        self.assertEqual(self.codes(), [])
        art["points"]["tip"]["stand"] = [None] * 8
        self.assertEqual(self.codes(), ["half-size-differs"])
        art.pop("points")
        self.assertEqual(self.codes(), ["half-size-differs"])

    def test_both_sizes_have_the_same_pieces(self):
        for change in (
            lambda figure: figure["shapes"].pop("hat"),
            lambda figure: figure["shapes"]["hat"]["areas"].append("cloth"),
            lambda figure: figure["shapes"]["hat"].update(takes=["hair"]),
            lambda figure: figure["shapes"]["hat"]["art"]["person"]["frames"]["stand"].__setitem__(1, STAND[0][:1] * 2),
            lambda figure: figure["shapes"]["hat"]["art"]["person"]["frames"]["stand"][0].__setitem__(1, STAND[0][0]),
            lambda figure: figure["bodies"]["man"].update(areas=["leather"]),
            lambda figure: figure["places"][0].update(lift=2),
            lambda figure: figure.update(rest="walk"),
            lambda figure: figure["actions"]["stand"].update(millis=[100, 90]),
        ):
            self.whole = copy.deepcopy(FIGURE)
            change(self.whole)
            self.assertEqual(self.codes(), ["half-size-differs"])

    def breathe(self, millis: list[int], still: int, mode: str = "loop") -> list[str]:
        """Let the half size show only the first frame, for `still` milliseconds."""

        self.whole, self.half = copy.deepcopy(FIGURE), {**copy.deepcopy(FIGURE), "pixels": 1}
        self.points([2, 3, 1])
        for figure in (self.whole, self.half):
            figure["actions"]["stand"] = {"millis": millis, "mode": mode}
        self.half["actions"]["stand"]["millis"] = [still]
        for piece in (self.half["bodies"]["man"]["art"], self.half["shapes"]["hat"]["art"]["person"]):
            for facings in (piece["frames"], *piece.get("points", {}).values()):
                facings["stand"] = [frames and frames[:1] for frames in facings["stand"]]
        self.half["sheets"][0].update(color="man.body.half.png", guide="man.body.half.guide.png")
        return self.codes()

    def test_the_half_size_may_show_one_frame_of_a_loop(self):
        self.assertEqual(self.breathe([100, 100], 200), [])
        for changes in (([100, 100], 100), ([100, 100], 200, "once")):
            self.assertEqual(self.breathe(*changes), ["half-size-differs"], changes)
        self.breathe([100, 100], 200)
        self.half["shapes"]["hat"]["art"]["person"]["points"]["tip"]["stand"][0] = [None]
        self.assertEqual(self.codes(), ["half-size-differs"])

    def sit(self, name=".sit", **changes) -> list[str]:
        """Add a second set of actions, with pictures of its own."""

        for end, figure in ((name, self.whole), (f"{name}.half", self.half)):
            names = {"color": f"man.body{end}.png", "guide": f"man.body{end}.guide.png"}
            for name in names.values():
                (self.folder / name).write_bytes(png(8, 6))
            figure = {**figure, "sheets": [{"size": [8, 6], **names}], **changes}
            (self.folder / f"man{end}.figure.json").write_text(json.dumps(figure), encoding="utf-8")
        return self.codes()

    def test_a_body_can_have_more_sets_of_actions(self):
        self.assertEqual(self.sit(), [])
        self.assertEqual(validate(self.root)["scan"], {"bodies": 1, "pictures": 8})
        self.assertEqual(self.sit(places=[{"name": "head", "lift": 2}]), ["other-pieces"])
        self.assertEqual(self.sit(shapes={}), ["other-pieces"])
        self.assertEqual(self.sit(shapes={"hat": {**self.whole["shapes"]["hat"], "art": {}}}), ["other-pieces"])
        self.sit()
        (self.folder / "man.sit.half.figure.json").unlink()
        self.assertEqual(self.codes(), ["bad-figure-file"])
        (self.folder / "man.sit.figure.json").unlink()
        self.assertEqual(self.codes(), ["file-of-no-figure"])

    def test_all_bodies_have_the_same_sets_of_actions(self):
        self.sit()
        woman = self.root / "figures" / "woman"
        woman.mkdir()
        for path in self.folder.iterdir():
            if ".sit" not in path.name:
                (woman / path.name.replace("man.f", "woman.f").replace("man.half.f", "woman.half.f")).write_bytes(path.read_bytes())
        self.assertEqual(self.codes(), ["bodies-with-other-sets-of-actions"])

    def test_not_every_body_needs_a_seat_or_a_bow(self):
        self.sit()
        woman = self.root / "figures" / "woman"
        woman.mkdir()
        for path in self.folder.iterdir():
            name = path.name.replace("man.", "woman.", 1) if path.name.endswith(".json") else path.name
            (woman / name).write_bytes(path.read_bytes())
        self.assertEqual(self.codes(), [])
        self.assertEqual(self.sit(".seat"), [])
        self.assertEqual(self.sit(".seat", shapes={}), [])
        self.assertEqual(
            self.sit(".seat", shapes={"hat": {**self.whole["shapes"]["hat"], "art": {}}}), ["other-pieces"]
        )
        self.assertEqual(self.sit(".seat", shapes={}, places=[]), ["other-pieces"])
        self.assertEqual(self.sit(".seat", places=[{"name": "head", "lift": 2}]), ["other-pieces"])
        self.sit(".seat")
        self.assertEqual(self.sit(".kneel"), ["bodies-with-other-sets-of-actions"])

    def test_a_smaller_set_names_only_pieces_that_it_has(self):
        body = copy.deepcopy(self.whole["bodies"]["man"])
        for figure in (self.whole, self.half):
            figure["bodies"]["man"]["wears"] = ["hat"]
        self.assertEqual(self.sit(".seat"), [])
        self.assertIn("names-a-missing-piece", self.sit(".seat", shapes={}))
        self.assertEqual(self.sit(".seat", shapes={}, bodies={"man": {**body, "wears": []}}), [])
        self.assertEqual(self.sit(".seat", bodies={"man": {**body, "wears": []}}), ["other-pieces"])
        for figure in (self.whole, self.half):
            figure["shapes"]["hat"]["instead"] = "cap"
        self.assertEqual(self.sit(".seat"), ["names-a-missing-piece"])

    def with_bow(self, **changes) -> list[str]:
        """Add a set with a bow, which has no hat."""

        times = {"idle": 1, "walk": 2, "draw": 2, "shoot": 3, "lower": 2}
        frames = {action: [[[0, 0, 0, 4, 6, 2, 1]] * count] * 8 for action, count in times.items()}
        self.bow = {"place": "head", "areas": ["cloth"]}
        for figure in (self.whole, self.half):
            figure["shapes"]["bow"] = {**self.bow, "art": {"person": {"frames": {"stand": STAND}}}}
        art = {"frames": frames, "points": {"arrow": {"shoot": [[[3, 1, 1], None, None]] * 8}}}
        return self.sit(".shoot", **{
            "actions": {action: {"millis": [100] * count} for action, count in times.items()},
            "rest": "idle",
            "bodies": {"man": {"build": "person", "art": {"frames": frames}}},
            "shapes": {"bow": {**self.bow, "art": {"person": art}}},
            **changes,
        })

    def test_a_set_with_a_bow_may_lack_pieces(self):
        self.assertEqual(self.with_bow(), [])
        path = self.folder / "man.shoot.figure.json"
        real = json.loads(path.read_text(encoding="utf-8"))
        for change, codes in (
            (lambda bow: bow["shapes"]["bow"].update(areas=["metal"]), ["half-size-differs", "other-pieces"]),
            (lambda bow: bow["shapes"].update(cap=bow["shapes"]["bow"]), ["half-size-differs", "other-pieces"]),
            (lambda bow: bow["shapes"].pop("bow"), ["half-size-differs", "no-bow"]),
            (lambda bow: bow["shapes"]["bow"].update(art={}), ["half-size-differs", "no-bow", "other-pieces"]),
            (lambda bow: bow["bodies"]["man"].update(playable=False), ["bow-of-the-young", "half-size-differs", "other-pieces"]),
            (lambda bow: bow["actions"].pop("lower"), None),
        ):
            bow = copy.deepcopy(real)
            change(bow)
            path.write_text(json.dumps(bow), encoding="utf-8")
            with self.subTest(codes=codes):
                if codes is None:
                    self.assertIn("other-actions-than-with-a-bow", self.codes())
                else:
                    self.assertEqual(self.codes(), codes)

    def test_the_arrow_flies_off_in_the_first_picture_of_shoot(self):
        self.with_bow()
        path = self.folder / "man.shoot.figure.json"
        real = json.loads(path.read_text(encoding="utf-8"))
        place = [3, 1, 1]
        for arrow in (
            None,
            {"shoot": [[None, place, None]] * 8},
            {"shoot": [[place, None, None]] * 7 + [None]},
            {"shoot": [[place, None, None]] * 8, "draw": [[None, place]] * 8},
        ):
            bow = copy.deepcopy(real)
            points = bow["shapes"]["bow"]["art"]["person"]["points"]
            points.pop("arrow")
            if arrow:
                points["arrow"] = arrow
            path.write_text(json.dumps(bow), encoding="utf-8")
            with self.subTest(arrow=arrow):
                self.assertIn("arrow-at-another-time", self.codes())

    def test_a_bad_figure_file_is_a_finding_and_no_crash(self):
        self.report()
        for text in ("{", "[]", "{}", json.dumps({**FIGURE, "sheets": [1]}), json.dumps({**FIGURE, "bodies": []})):
            (self.folder / "man.figure.json").write_text(text, encoding="utf-8")
            codes = {item["code"] for item in validate(self.root)["diagnostics"]}
            self.assertEqual(codes, {"bad-figure-file"}, text)
        for millis in (["a", "b"], [None, 1], "ab", [[1], [2]], {"a": 1, "b": 2}, 2):
            self.whole["actions"]["stand"]["millis"] = millis
            self.assertEqual(self.codes(), ["bad-figure-file"], millis)
        self.whole["actions"]["stand"]["millis"] = [100, 100]
        self.whole["format"] = "tilewright.figure/2"
        self.assertEqual(self.codes(), ["unknown-format"])

    def test_each_size_has_its_own_pixels(self):
        self.whole["pixels"], self.half["pixels"] = 1, 2
        found = [(item["code"], item["file"]) for item in self.report()["diagnostics"]]
        self.assertEqual(
            found, [("wrong-pixels", "man/man.figure.json"), ("wrong-pixels", "man/man.half.figure.json")]
        )

    def test_a_large_creature_may_have_one_size(self):
        self.whole = self.half
        for name in ("man.body.png", "man.body.guide.png"):
            (self.folder / name).unlink()
        self.assertEqual(self.codes(), ["wrong-pixels"], "People need both sizes.")
        lists = self.root / "figures" / "creatures.json"
        lists.write_text(json.dumps({"figures": {"man": {}}}), encoding="utf-8")
        report = self.report()
        self.assertEqual((report["diagnostics"], report["scan"]["pictures"]), ([], 2))
        self.whole = {**self.half, "actions": {"stand": {"millis": [100, 50]}}}
        self.assertEqual(self.codes(), ["half-size-differs", "wrong-pixels"], "Only files that are the same.")

    def test_finds_missing_and_left_over_files(self):
        self.report()
        (self.folder / "man.half.figure.json").unlink()
        codes = sorted({item["code"] for item in validate(self.root)["diagnostics"]})
        self.assertEqual(codes, ["bad-figure-file"])
        self.report()
        for name in ("man.json", "woman.sit.figure.json", "a.figure.json"):
            (self.folder / name).write_text("{}", encoding="utf-8")
            self.assertEqual(self.codes(), ["file-of-no-figure"], name)
            (self.folder / name).unlink()
        (self.root / "figures" / "COPYING").unlink()
        self.assertEqual(self.codes(), ["missing-file"])

    def test_the_command_fails_only_when_asked_to(self):
        self.whole["frame"] = [1, 1]
        self.report()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--root", str(self.root)]), 0)
            self.assertEqual(main(["--root", str(self.root), "--check"]), 1)

    def test_a_folder_without_figures_is_a_finding(self):
        with tempfile.TemporaryDirectory() as empty:
            codes = {item["code"] for item in validate(Path(empty))["diagnostics"]}
        self.assertEqual(codes, {"missing-file", "no-figures"})


if __name__ == "__main__":
    unittest.main()
