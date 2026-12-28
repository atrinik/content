from __future__ import annotations

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.content_contracts.contracts import load_json
from tools.validate_bodies import BODIES, FIGURES, ROOT, SCHEMA, _read_counts, check, check_clothes, main, validate


class ValidateBodiesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real = load_json(ROOT / BODIES)["bodies"]
        cls.counts = _read_counts(ROOT)

    def setUp(self):
        self.bodies = copy.deepcopy(self.real)
        self.figures = copy.deepcopy(self.counts)
        self.man = self.bodies["man"]["sits"]

    def codes(self) -> set[str]:
        return {found["code"] for found in check(self.bodies, self.figures)}

    def test_the_real_file_fits(self):
        self.assertEqual(validate(ROOT), {"ok": True, "diagnostics": [], "scan": {"bodies": 7, "poses": 19}})

    def test_the_man_and_the_woman_sit_as_before(self):
        # Every client draws lots from `first` and `next`, so another order would show other poses.
        man, woman = self.real["man"], self.real["woman"]
        self.assertEqual([man["head"], man["sits"]["lower"], woman["head"], woman["sits"]["lower"]], [33, 11, 32, 10])
        self.assertEqual(man["sits"]["first"], [1, 2, 3])
        self.assertEqual(man["sits"]["next"], {"1": [3], "2": [3], "3": [1, 2]})
        self.assertEqual(
            man["sits"]["ways"],
            {"1": [["sit_1", 0, 8]], "2": [["sit_2", 0, 8]], "3": [["sit_1", 0, 5], ["sit_1_3", 0, 3]]},
        )
        self.assertEqual(woman["sits"]["first"], [2, 4, 5, 6])
        self.assertEqual(woman["sits"]["next"], {"2": [4, 5], "4": [2, 6], "5": [2], "6": [4]})
        self.assertEqual(
            woman["sits"]["ways"],
            {
                "2": [["sit_2", 0, 8]],
                "4": [["sit_2", 0, 7], ["turn_2_4", 1, 4]],
                "5": [["sit_2", 0, 7], ["turn_2_5", 1, 4]],
                "6": [["sit_2", 0, 7], ["turn_2_4", 1, 3], ["turn_4_6", 0, 4]],
            },
        )

    def test_every_folder_has_an_entry_and_no_other(self):
        self.bodies["dwarf"] = self.bodies.pop("man")
        self.assertEqual(self.codes(), {"body-without-entry", "entry-without-body"})

    def test_a_head_is_above_the_ground(self):
        self.man["lower"] = 33
        self.assertEqual(self.codes(), {"head-below-the-feet"})

    def test_a_way_has_pictures_that_are_there(self):
        for stretch, code in (
            (["sit_1", 0, 9], "pictures-outside-the-action"),
            (["sit_1", 3, 3], "pictures-outside-the-action"),
            (["sit_1", -1, 3], "pictures-outside-the-action"),
            (["sit_7", 0, 8], "unknown-action"),
            (["sit_2", 0, 8], "ends-in-another-pose"),
            (["sit_1", 0, 7], "ends-in-another-pose"),
            (["sit_1", 0], "bad-stretch"),
            (["sit_1", 0, True], "bad-stretch"),
            ([0, "sit_1", 8], "bad-stretch"),
        ):
            self.man["ways"]["1"] = [stretch]
            self.assertEqual(self.codes(), {code}, stretch)

    def test_both_sizes_have_the_actions(self):
        self.man.pop("barefoot")
        for action, code in (("rest_2", "unknown-action"), ("turn_3_2", "change-without-pictures")):
            for file in self.figures["man"]:
                self.figures = copy.deepcopy(self.counts)
                self.figures["man"][file].pop(action)
                self.assertEqual([(one["code"], one["file"]) for one in check(self.bodies, self.figures)][0], (code, file))

    def test_who_is_barefoot_has_a_number_for_each_picture(self):
        barefoot = self.man["barefoot"]
        for pictures, codes in (
            ([1] * 7, {"barefoot-for-other-pictures"}),
            ([1], {"barefoot-for-other-pictures"}),
            ([0] * 8, set()),
        ):
            barefoot["sit_1"] = pictures
            self.assertEqual(self.codes(), codes, pictures)
        # The half size shows only one picture of this loop.
        barefoot["rest_2"] = [2, 2, 2, 1]
        self.assertEqual(self.codes(), {"barefoot-for-other-pictures"})
        # The whole size may not do that.
        barefoot["rest_2"] = [2, 2, 2]
        self.figures["man"]["man.sit.figure.json"]["rest_2"] = 1
        self.assertEqual(self.codes(), {"barefoot-for-other-pictures"})
        self.man["barefoot"] = {"sit_7": [1]}
        self.assertEqual(self.codes(), {"unknown-action"})

    def test_what_dresses_the_whole_body_is_named(self):
        def shape(place, takes=(), **more):
            return {"place": place, "takes": list(takes), **more}

        figure = {
            "bodies": {"man": {}},
            "shapes": {
                "gown": shape("shirt", ["upper", "lower", "sleeves"]),
                "vest": shape("shirt", ["upper", "sleeves"]),
                "skirt": shape("trousers", ["lower"]),
                "drawers": shape("under_low", ["lower"], instead="drawers_boots"),
                "drawers_boots": shape("under_low", ["lower"]),
            },
        }

        def codes(*names):
            about = {"sits": {}, "pieces": {name: {"whole": True} for name in names}}
            return [(found["code"], found.get("piece")) for found in check_clothes(about, figure)]

        self.assertEqual(codes("gown", "drawers"), [])
        self.assertEqual(codes("gown"), [("whole-is-missing", "drawers")])
        for wrong in ("vest", "skirt", "drawers_boots", "hat"):
            self.assertEqual(codes("gown", "drawers", wrong), [("not-whole", wrong)])

    def test_children_and_teens_get_none_of_it(self):
        figure = {"bodies": {"child_shirt": {"playable": False}}, "shapes": {}}
        self.assertEqual(list(check_clothes({"sits": {}}, figure)), [])
        self.assertEqual([one["code"] for one in check_clothes({"sits": {"barefoot": {}}}, figure)], ["clothes-of-the-young"])

    def test_a_change_needs_pictures_in_one_direction(self):
        self.man["next"]["1"] = [3, 2]
        self.assertEqual(self.codes(), {"change-without-pictures"})
        for counts in self.figures["man"].values():
            counts["turn_2_1"] = 4
        self.assertEqual(self.codes(), set())

    def test_every_pose_can_be_reached_and_left(self):
        self.man["first"] = [1]
        self.assertEqual(self.codes(), set())
        self.man["next"]["3"] = [1]
        self.assertEqual(self.codes(), {"never-reached"})
        for change in (
            lambda sits: sits["next"].pop("3"),
            lambda sits: sits["ways"].pop("3"),
            lambda sits: sits["first"].append(4),
            lambda sits: sits["next"]["1"].append(4),
        ):
            self.bodies = copy.deepcopy(self.real)
            change(self.bodies["man"]["sits"])
            self.assertEqual(self.codes(), {"poses-differ"})

    def test_a_pose_is_a_number_and_there_once(self):
        self.man["first"].append(1)
        self.assertEqual(self.codes(), {"pose-there-twice"})
        self.man["ways"]["01"] = self.man["ways"].pop("1")
        self.assertEqual(self.codes(), {"bad-pose"})

    def test_the_command_finds_a_bad_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / SCHEMA).parent.mkdir(parents=True)
            shutil.copy(ROOT / SCHEMA, root / SCHEMA)
            for body in self.counts:
                (root / FIGURES / body).mkdir(parents=True)
                for file in (ROOT / FIGURES / body).glob("*.json"):
                    shutil.copy(file, root / FIGURES / body / file.name)
            good = {"version": 1, "bodies": self.real}
            (root / BODIES).write_text(json.dumps(good), encoding="utf-8")
            self.assertEqual(main(["--root", folder, "--check"]), 0)
            for bad in (
                {**good, "version": 2},
                {**good, "more": 1},
                {**good, "bodies": {**self.real, "man": {"head": 33}}},
                {**good, "bodies": {**self.real, "man": {**self.real["man"], "head": 33.5}}},
                {**good, "bodies": {**self.real, "man": {**self.real["man"], "pieces": {"trunks": {"whole": False}}}}},
                [],
            ):
                (root / BODIES).write_text(json.dumps(bad), encoding="utf-8")
                self.assertEqual([one["code"] for one in validate(root)["diagnostics"]], ["bad-file"], bad)
            self.assertEqual(main(["--root", folder, "--check"]), 1)
            # What the form allows is compared with the figure files.
            man = {**self.real["man"], "pieces": {"hat": {"whole": True}}}
            (root / BODIES).write_text(json.dumps({**good, "bodies": {**self.real, "man": man}}), encoding="utf-8")
            found = validate(root)["diagnostics"]
            self.assertIn({"code": "not-whole", "piece": "hat", "body": "man"}, found)
            self.assertIn({"code": "whole-is-missing", "piece": "trunks", "body": "man"}, found)
            self.assertEqual(main(["--root", folder]), 0)


if __name__ == "__main__":
    unittest.main()
