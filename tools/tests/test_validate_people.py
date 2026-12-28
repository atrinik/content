from __future__ import annotations

import copy
import unittest

from tools.content_contracts.contracts import ContractError, load_json, validate_instance
from tools.figure_files import read_figure
from tools.validate_choices import read_shapes
from tools.validate_people import (
    FIGURES, PEOPLE, ROOT, SCHEMA, SIZES, check, check_adults, check_images, main, validate,
)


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
        self.assertEqual(validate(ROOT), {"ok": True, "diagnostics": [], "scan": {"people": 15, "adults": 85}})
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


class AdultsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = ROOT / FIGURES
        cls.shapes = read_shapes(ROOT)
        cls.looks, cls.choices, cls.outfits = (
            load_json(folder / name) for name in ("looks.json", "choices.json", "outfits.json")
        )
        cls.real = load_json(ROOT / PEOPLE)["adults"]

    def setUp(self):
        self.bodies = {name: {"sits": {}} for name in ("thelra_man", "thelra_woman", "woman")}
        self.bodies["woman"]["pieces"] = {name: {"whole": True} for name in ("dress_summer", "underclothes_soft")}
        self.look = {
            "figure": "thelra_man",
            "chosen": {"skin": "fawn", "hair_style": "long", "hair_colour": "white", "tail": "long"},
            "wears": [["shirt", "charcoal", "walnut"], ["trousers", "charcoal"], ["boots", "walnut"]],
            "weapon": ["staff", "walnut", "walnut", "gold"],
        }

    def codes(self, others=()) -> set[str]:
        found = check_adults({"bo": self.look}, self.shapes, self.looks, self.choices, self.outfits, self.bodies, others)
        return {one["code"] for one in found}

    def test_a_look_that_fits(self):
        self.assertEqual(self.codes(), set())
        self.assertEqual(self.codes({"bo"}), {"in-another-list-as-well"})
        self.bodies.pop("thelra_man")
        self.assertEqual(self.codes(), {"cannot-sit"})

    def test_the_thelra_of_the_world(self):
        # As the owner has chosen them: the usual ears, a tail for about half of them, and no horns.
        thelra = [look["chosen"] for look in self.real.values() if look["figure"].startswith("thelra_")]
        self.assertEqual(len(thelra), 37)
        self.assertEqual({chosen["ears"] for chosen in thelra}, {"upright_large"})
        self.assertEqual(sum("tail" in chosen for chosen in thelra), 19)
        self.assertFalse([chosen for chosen in thelra if "horns" in chosen])

    def test_the_humans_and_drow_of_the_world(self):
        skins = next(option["values"] for option in self.choices["options"] if option["name"] == "skin")
        drow = {value["name"] for value in skins if value["name"].startswith("drow_")}
        self.assertEqual(len(drow), 3)
        for name, look in self.real.items():
            with self.subTest(name=name):
                self.assertEqual(look["chosen"]["skin"] in drow, name.startswith("drow_"))
        # Five faces in one uniform. Women have gloves as well.
        guards = [self.real[name] for name in ("guard", "guard_2", "guard_3", "guard_4", "guard_5")]
        self.assertEqual(len({str(guard["chosen"]) for guard in guards}), 5)
        for guard in guards:
            self.assertEqual([line for line in guard["wears"] if line[0] != "gloves"], guards[0]["wears"])
            self.assertEqual(guard["weapon"], guards[0]["weapon"])

    def test_only_a_player_can_look_like_an_adult(self):
        for figure in ("teen", "rat", "nobody"):
            self.look["figure"] = figure
            self.assertEqual(self.codes(), {"unknown-figure"})

    def test_finds_choices_that_are_not_there(self):
        for option, value, code in (
            ("hat", "red", "unknown-option"),
            ("body", "man", "unknown-option"),
            ("skin", "woad", "unknown-value"),
            ("hair_style", "hair_long", "unknown-value"),
            ("ears", "round_large", "unknown-piece"),
            ("ears", "none", "none-does-not-fit"),
            ("skin", "none", "none-does-not-fit"),
            ("streaks", "none", "none-does-not-fit"),
        ):
            with self.subTest(option=option, value=value):
                before = dict(self.look["chosen"])
                self.look["chosen"][option] = value
                self.assertEqual(self.codes(), {code})
                self.look["chosen"] = before
        self.look["chosen"].update(hair_style="none", tail="none")
        self.assertEqual(self.codes(), set())

    def test_finds_clothes_that_are_not_there(self):
        for line, code in (
            ("no_such_item", "unknown-item"),
            (["kilt", "woad"], "unknown-piece"),
            (["cloak", "woad"], "number-of-colours"),
            (["gloves", "woad", "woad"], "number-of-colours"),
            (["gloves", "green"], "unknown-colour"),
            (["staff", "walnut", "walnut", "gold"], "not-for-this-place"),
            (["hair_long", "woad"], "not-for-this-place"),
            (["tail", "woad", "woad"], "not-for-this-place"),
            ("crossbow", "shows-nothing"),
        ):
            with self.subTest(line=line):
                self.look["wears"].append(line)
                self.assertEqual(self.codes(), {code})
                self.look["wears"].pop()
        for held in ("weapon", "ranged"):
            self.look[held] = ["gloves", "walnut"]
            self.assertEqual(self.codes(), {"not-for-this-place"})
            del self.look[held]

    def test_items_can_be_named(self):
        self.look["wears"].append("amulet")
        self.assertEqual(self.codes(), set())

    def test_nobody_is_without_clothes(self):
        for number in range(3):
            taken = self.look["wears"].pop(number)
            self.assertEqual(self.codes(), {"without-clothes"})
            self.look["wears"].insert(number, taken)
        # The arms of a woman end where her gloves begin.
        self.look["figure"] = "thelra_woman"
        self.assertEqual(self.codes(), {"without-clothes"})
        self.look["wears"].append(["gloves", "walnut"])
        self.assertEqual(self.codes(), set())

    def test_a_woman_can_have_bare_hands_and_a_dress(self):
        self.look["figure"] = "woman"
        self.look["chosen"].pop("tail")
        self.look["wears"] = [["shirt", "madder", "walnut"], ["skirt_long", "madder", "rust"], ["boots", "walnut"]]
        self.assertEqual(self.codes(), set())
        self.look["wears"] = [["dress_summer", "sky", "gold"]]
        self.assertEqual(self.codes(), set())
        self.looks = {**self.looks, "items": {**self.looks["items"], "dress": [["dress_summer", "sky", "gold"]]}}
        self.look["wears"] = ["dress"]
        self.assertEqual(self.codes(), set())
        # The first piece at a place shows, so here the dress does not.
        self.look["wears"].insert(0, ["shirt", "madder", "walnut"])
        self.assertEqual(self.codes(), {"without-clothes"})
        # Nobody goes out in underclothes, or with a skirt alone.
        for line in (["underclothes_soft", "sky", "bone"], ["skirt_long", "madder", "rust"]):
            self.look["wears"] = [line]
            self.assertEqual(self.codes(), {"without-clothes"}, line)

    def test_a_body_can_have_plain_clothes_of_its_own(self):
        own = {"outfits": [], "areas": {"robe": ["cloth"] * 4}}
        self.outfits = {**self.outfits, "bodies": {**self.outfits["bodies"], "thelra_man": own}}
        self.assertEqual(self.codes(), {"without-clothes"})
        self.look["wears"].append(["robe", "woad", "gold", "gold", "walnut"])
        self.assertEqual(self.codes(), set())

    def test_nobody_has_more_parts_than_a_client_draws(self):
        # The body, four pieces of clothes, a staff, hair, ears and a tail are nine. Then two layers, a beard and horns.
        self.look["chosen"].update(streaks="red", tips="red", beard="short", horns="small")
        self.look["wears"] += [
            ["gloves", "walnut"], ["cloak", "woad", "bone", "gold"], ["amulet", "gold", "gold"], ["crown", "gold", "ruby"],
            ["pauldrons", "steel", "steel"], ["greaves", "steel", "steel", "steel"], ["robe", "woad", "gold", "gold", "walnut"],
        ]
        self.assertEqual(self.codes(), set())
        self.look["wears"].append(["gauntlets", "steel", "steel"])
        self.assertEqual(self.codes(), {"too-many-parts"})

    def test_the_form(self):
        schema, table = load_json(ROOT / SCHEMA), load_json(ROOT / PEOPLE)
        look = table["adults"]["thelra_teldach"]
        validate_instance(table, schema)
        for change in ({"wears": []}, {"name": "Teldach"}, {"chosen": {"skin": "fawn"}}, {"weapon": ["staff"]}):
            with self.subTest(change=change):
                table["adults"]["thelra_teldach"] = {**look, **change}
                with self.assertRaises(ContractError):
                    validate_instance(table, schema)


if __name__ == "__main__":
    unittest.main()
