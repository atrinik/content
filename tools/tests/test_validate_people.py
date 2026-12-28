from __future__ import annotations

import copy
import unittest

from tools.content_contracts.contracts import ContractError, load_json, validate_instance
from tools.figure_files import read_figure
from tools.validate_people import FIGURES, PEOPLE, ROOT, SCHEMA, SIZES, check, check_images, main, validate


class ValidatePeopleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = ROOT / FIGURES
        cls.files = {
            name: {end: read_figure(folder / name / (name + end))[0] for end in SIZES}
            for name in ("child", "teen", "man")
        }
        cls.outfits = load_json(folder / "outfits.json")
        cls.real_choices = load_json(folder / "choices.json")
        cls.real = load_json(ROOT / PEOPLE)

    def setUp(self):
        self.people = copy.deepcopy(self.real["people"])
        self.choices = copy.deepcopy(self.real_choices)
        self.look = self.people["childf1"]

    def codes(self) -> set[str]:
        return {found["code"] for found in check(self.people, self.files, self.outfits, self.choices)}

    def test_the_real_file_fits(self):
        self.assertEqual(validate(ROOT), {"ok": True, "diagnostics": [], "scan": {"people": 15}})
        self.assertEqual(self.codes(), set())
        self.assertEqual(main(["--check"]), 0)

    def test_finds_what_is_not_there(self):
        self.look = self.people["childm2"]
        for field, value, code in (
            ("figure", "baby", "unknown-figure"),
            ("figure", "teen", "unknown-body"),
            ("body", "child_robe", "unknown-body"),
            ("hair", "hair_bun", "unknown-hair"),
            ("skin", "green", "unknown-colour"),
            ("hair_colour", "woad", "unknown-colour"),
            ("clothes", ["plum", "slate", "black"], "unknown-colour"),
        ):
            with self.subTest(field=field, value=value):
                before = self.look[field]
                self.look[field] = value
                self.assertEqual(self.codes(), {code})
                self.look[field] = before

    def test_nobody_looks_undressed(self):
        for body, clothes, codes in (
            ("child_dress", ["bone", "plum", "charcoal"], {"colour-like-skin"}),
            ("child_dress", ["plum", "sand", "charcoal"], {"colour-like-skin"}),
            ("child_dress", ["plum", "plum", "walnut"], {"colour-like-skin"}),
            ("child_shirt", ["plum", "bone", "charcoal"], {"colour-like-skin"}),
            ("child_dress", ["plum", "bone", "charcoal"], set()),
        ):
            with self.subTest(body=body, clothes=clothes):
                self.look.update(body=body, clothes=clothes)
                self.assertEqual(self.codes(), codes)

    def test_players_cannot_be_young(self):
        human = self.choices["peoples"][0]
        human["animations"].append({"animation": "childf1", "body": 1})
        self.assertEqual(self.codes(), {"in-choices-as-well"})
        human["animations"].pop()
        human["bodies"].append({**human["bodies"][0], "figure": "teen"})
        self.assertEqual(self.codes(), {"players-could-choose-it"})

    def test_the_young_have_no_body_of_an_adult(self):
        self.look.update(figure="man", body="man", hair="hair_short")
        self.assertIn("body-of-another-age", self.codes())

    def test_whoever_has_no_old_animation_has_an_old_picture(self):
        people = {"kid": {}, "teen_ann": {"image": "woman.131"}}
        codes = lambda: [one["code"] for one in check_images(people, {"kid": ()}, {"woman.131"})]
        self.assertEqual(codes(), [])
        people["teen_ann"]["image"] = "queen.131"
        self.assertEqual(codes(), ["unknown-image"])
        people["teen_ann"] = {}
        people["kid"] = {"image": "woman.131"}
        self.assertEqual(codes(), ["image-or-animation"] * 2)

    def test_the_form(self):
        schema = load_json(ROOT / SCHEMA)
        for change in ({"clothes": ["plum", "bone"]}, {"name": "Naia"}, {"skin": None}):
            table = copy.deepcopy(self.real)
            table["people"]["childf1"].update(change)
            with self.subTest(change), self.assertRaises(ContractError):
                validate_instance(table, schema)


if __name__ == "__main__":
    unittest.main()
