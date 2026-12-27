from __future__ import annotations

import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from tools.content_contracts.contracts import ContractError, load_json, validate_instance
from tools.validate_choices import CHOICES, KEPT, OUTFITS, SCHEMA, add, check, compare, lines_now, not_offered, read_shapes
from tools.world_conversion.choices import player_looks
from tools.world_conversion.source import Values, load_prototypes


ROOT = Path(__file__).resolve().parents[2]
BODY, SKIN, HAIR_COLOUR, HAIR_STYLE, HIGHLIGHT = 1, 2, 3, 4, 5


class ValidateChoicesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real = load_json(ROOT / CHOICES)
        cls.shapes = read_shapes(ROOT)
        cls.outfits = load_json(ROOT / OUTFITS)
        cls.players = player_looks(Values(load_prototypes(ROOT)))

    def setUp(self):
        self.choices = copy.deepcopy(self.real)
        self.figures = copy.deepcopy(self.shapes)
        self.human, self.half_elf, self.dwarf, self.thelra = self.choices["peoples"]

    def option(self, number: int) -> dict:
        return next(option for option in self.choices["options"] if option["number"] == number)

    def offer(self, people: dict, number: int, values: list[int]) -> None:
        rest = [row for row in people["offers"] if row["option"] != number]
        people["offers"] = [*rest, {"option": number, "values": values}]

    def draw(self, shape: str, *bodies: str) -> None:
        for body in bodies:
            low, areas = f"{shape}_low", ["cloth"] * 4
            self.figures[body][shape] = {**self.figures[body]["hair"], "instead": low, "areas": areas}
            self.figures[body][low] = {**self.figures[body]["hair_low"], "areas": areas}

    def codes(self) -> set[str]:
        return {found["code"] for found in check(self.choices, self.figures, self.outfits, self.players)}

    def test_the_real_list_fits(self):
        self.assertEqual(self.codes(), set())
        self.assertEqual(list(compare(load_json(ROOT / KEPT), lines_now(self.choices))), [])

    def test_who_has_chosen_nothing_looks_as_before(self):
        bodies = {
            row["animation"]: next(body for body in people["bodies"] if body["body"] == row["body"])
            for people in self.choices["peoples"]
            for row in people["animations"]
        }
        self.assertEqual(
            {animation: body["figure"] for animation, body in bodies.items()},
            {"human_male": "man", "half_elf_male": "man", "human_female": "woman", "half_elf_female": "woman"},
        )
        for body in bodies.values():
            self.assertEqual(body["own"], [{"option": HAIR_STYLE, "shape": "hair"}])

    def test_a_style_is_offered_only_if_every_body_has_it(self):
        self.offer(self.human, HAIR_STYLE, [0, 1])
        self.assertEqual(self.codes(), {"offered-without-picture"})
        self.draw("hair_parted", "man")
        self.assertEqual(self.codes(), {"offered-without-picture"})
        self.assertEqual(not_offered(self.choices, self.figures), [])
        self.draw("hair_parted", "woman")
        self.assertEqual(self.codes(), set())
        # The half-elves have the same bodies, but nobody has said that they can choose it.
        self.assertEqual(not_offered(self.choices, self.figures), [{"people": "half_elf", "shape": "hair_parted"}])

    def test_a_style_has_all_areas_and_a_version_for_under_a_hat(self):
        self.offer(self.human, HAIR_STYLE, [1])
        for wrong in (
            lambda pieces: pieces.pop("hair_parted_low"),
            lambda pieces: pieces["hair_parted"].pop("instead"),
            lambda pieces: pieces["hair_parted"].update(instead="hair_low"),
            lambda pieces: pieces["hair_parted"].update(place="head"),
            lambda pieces: pieces["hair_parted"].update(areas=["cloth"]),
            lambda pieces: pieces["hair_parted_low"].update(areas=["cloth"]),
        ):
            self.draw("hair_parted", "man", "woman")
            self.assertEqual(self.codes(), set())
            wrong(self.figures["woman"])
            self.assertEqual(self.codes(), {"offered-without-picture"})

    def test_a_body_without_own_hair_needs_the_same_pictures(self):
        for body in self.human["bodies"]:
            body["own"] = []
        self.offer(self.human, HAIR_STYLE, [1])
        self.draw("hair_parted", "man", "woman")
        self.assertEqual(self.codes(), set())
        self.figures["man"].pop("hair_parted_low")
        self.assertEqual(self.codes(), {"offered-without-picture"})

    def test_whoever_is_bald_can_get_hair_again(self):
        self.offer(self.human, HAIR_STYLE, [0])
        self.assertEqual(self.codes(), {"none-does-not-fit"})
        self.offer(self.human, HAIR_STYLE, [0, 1])
        self.draw("hair_parted", "man", "woman")
        self.assertEqual(self.codes(), set())
        self.offer(self.human, HAIR_COLOUR, [0, *range(1, 21)])
        self.assertEqual(self.codes(), {"none-does-not-fit"})

    def test_a_people_without_bodies_is_offered_nothing(self):
        self.offer(self.dwarf, SKIN, [value["number"] for value in self.option(SKIN)["values"]])
        self.assertIn("offers-without-all-bodies", self.codes())
        self.dwarf["offers"] = []
        self.human["bodies"].pop()
        self.assertIn("offers-without-all-bodies", self.codes())

    def test_finds_what_is_not_there(self):
        self.offer(self.human, SKIN, [*range(1, 12)])
        self.assertEqual(self.codes(), {"unknown-value"})
        self.offer(self.human, SKIN, [*range(1, 11)])
        self.offer(self.human, 9, [1])
        self.assertEqual(self.codes(), {"unknown-option"})
        self.human["offers"].pop()
        self.offer(self.human, SKIN, [*range(1, 11), 1])
        self.assertEqual(self.codes(), {"value-offered-twice"})
        self.offer(self.human, SKIN, [*range(1, 11)])
        self.human["offers"].append(self.human["offers"][0])
        self.assertEqual(self.codes(), {"option-offered-twice"})
        self.human["offers"].pop()
        self.human["bodies"][0]["own"][0]["shape"] = "wig"
        self.assertEqual(self.codes(), {"own-shape-is-not-drawn"})
        self.human["bodies"][0].update(figure="ogre", own=[])
        self.assertEqual(self.codes(), {"no-such-figure"})

    def test_names_are_unique_within_their_list_only(self):
        shared = {value["name"] for value in self.option(SKIN)["values"]}
        shared &= {value["name"] for value in self.option(HAIR_COLOUR)["values"]}
        self.assertEqual(shared, {"brown", "honey"})
        for key, value in (("name", "ivory"), ("number", 1)):
            self.choices = copy.deepcopy(self.real)
            self.option(SKIN)["values"][1][key] = value
            self.assertEqual(self.codes(), {"there-twice"})

    def test_values_fit_their_kind(self):
        self.option(SKIN)["values"][0]["shape"] = "ivory"
        self.assertEqual(self.codes(), {"value-of-another-kind"})
        self.choices = copy.deepcopy(self.real)
        self.option(HAIR_STYLE)["free_colours"] = True
        self.assertEqual(self.codes(), {"option-of-another-kind"})
        self.choices = copy.deepcopy(self.real)
        self.option(HAIR_STYLE)["coloured_by"] = BODY
        self.assertEqual(self.codes(), {"coloured-by-no-colour"})
        self.choices = copy.deepcopy(self.real)
        self.option(BODY)["kind"] = "shape"
        self.assertIn("not-one-option-for-the-body", self.codes())

    def test_only_free_colours_need_no_values(self):
        self.option(HIGHLIGHT)["values"] = []
        self.assertIn("option-without-values", self.codes())
        self.option(HIGHLIGHT)["free_colours"] = True
        self.assertNotIn("option-without-values", self.codes())
        self.offer(self.human, SKIN, [])
        self.assertIn("nothing-offered", self.codes())

    def add_way(self, **changes) -> dict:
        streaks = {"number": 1, "name": "streaks", "areas": [2, 4]}
        way = {"number": 6, "name": "highlight_way", "kind": "areas", "on": HAIR_STYLE, "coloured_by": HIGHLIGHT}
        self.choices["options"].append({**way, "values": [streaks], **changes})
        return streaks

    def test_highlights_have_the_colours_of_hair(self):
        self.assertEqual(self.option(HIGHLIGHT)["values"], self.option(HAIR_COLOUR)["values"])
        self.assertEqual(len(self.option(HAIR_STYLE)["areas"]), 4)
        self.option(HIGHLIGHT)["values"][0]["colour"] = "#010203"
        self.assertEqual(self.codes(), {"highlights-with-other-colours"})

    def test_highlights_are_offered_only_where_they_show(self):
        self.offer(self.human, HIGHLIGHT, [1, 2])
        self.assertEqual(self.codes(), {"offered-but-nothing-shows-it"})
        self.add_way()
        self.offer(self.human, 6, [0, 1])
        self.assertEqual(self.codes(), {"offered-but-nothing-shows-it"})
        self.draw("hair_parted", "man", "woman")
        self.offer(self.human, HAIR_STYLE, [1])
        self.assertEqual(self.codes(), set())
        self.human["offers"] = [row for row in self.human["offers"] if row["option"] != HIGHLIGHT]
        self.assertEqual(self.codes(), {"offered-but-nothing-shows-it"})
        self.offer(self.human, HIGHLIGHT, [1, 2])
        self.offer(self.human, 6, [0])
        self.assertEqual(self.codes(), {"none-does-not-fit"})
        self.offer(self.human, 6, [1])
        self.assertEqual(self.codes(), {"none-is-missing"})

    def test_a_way_names_areas_that_the_shapes_have(self):
        streaks = self.add_way()
        self.assertEqual(self.codes(), set())
        for areas in ([2, 2], [5]):
            streaks["areas"] = areas
            self.assertEqual(self.codes(), {"unknown-areas"})
        self.choices["options"].pop()
        self.add_way(on=SKIN)
        self.assertEqual(self.codes(), {"areas-of-no-shape"})

    def test_everybody_can_go_back_to_the_colours_of_the_name(self):
        self.option(HAIR_COLOUR)["values"][1]["colour"] = "#000000"
        self.assertEqual(self.codes(), {"colour-of-outfits-differs", "highlights-with-other-colours"})
        self.choices = copy.deepcopy(self.real)
        self.offer(self.choices["peoples"][1], SKIN, [1])
        self.assertEqual(self.codes(), {"colour-of-outfits-not-offered"})
        # Bodies that outfits.json does not have can have skins of their own.
        for row, name in zip(self.choices["peoples"][1]["bodies"], ("man", "woman")):
            row["figure"] = f"new_{name}"
            self.figures[row["figure"]] = self.figures[name]
        self.assertEqual(self.codes(), set())

    def test_new_characters_have_a_people_and_the_body_of_their_gender(self):
        self.assertEqual(len(self.players), 8)
        self.thelra["race"] = "demon"
        self.assertEqual(self.codes(), {"look-without-people"})
        self.choices = copy.deepcopy(self.real)
        rows = self.choices["peoples"][0]["animations"]
        rows[0]["body"], rows[1]["body"] = rows[1]["body"], rows[0]["body"]
        self.assertEqual(self.codes(), {"look-with-another-body"})
        self.choices["peoples"][0]["animations"] = []
        self.assertEqual(self.codes(), {"look-with-another-body"})

    def test_there_are_not_more_offers_than_the_server_can_send(self):
        values = self.option(SKIN)["values"]
        values += [{"number": n, "name": f"skin_{n}", "colour": "#000000"} for n in range(11, 1100)]
        self.offer(self.human, SKIN, [*range(1, 1003)])
        self.assertEqual(self.codes(), set())
        self.offer(self.human, SKIN, [*range(1, 1004)])
        self.assertEqual(self.codes(), {"too-many-offers"})

    def test_the_form(self):
        schema = load_json(ROOT / SCHEMA)
        validate_instance(self.choices, schema)
        for wrong in (
            lambda: self.option(SKIN)["values"][0].update(number=0),
            lambda: self.option(SKIN)["values"][0].update(number=1 << 24),
            lambda: self.option(SKIN)["values"][0].update(colour="red"),
            lambda: self.option(SKIN).pop("values"),
            lambda: self.choices["peoples"][0].update(words="Humans"),
        ):
            self.choices = copy.deepcopy(self.real)
            wrong()
            with self.assertRaises(ContractError):
                validate_instance(self.choices, schema)


class KeptNumbersTest(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.root = Path(temporary_directory.name)
        for path in (CHOICES, KEPT, SCHEMA):
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / path, self.root / path)
        self.choices = load_json(ROOT / CHOICES)

    def codes(self) -> list[str]:
        return [found["code"] for found in compare(load_json(self.root / KEPT), lines_now(self.choices))]

    def test_no_number_goes_away_or_means_something_else(self):
        self.choices["options"][1]["values"].pop()
        self.assertEqual(self.codes(), ["number-is-gone"])
        self.choices = load_json(ROOT / CHOICES)
        self.choices["options"][1]["values"][0]["name"] = "chalk"
        self.assertEqual(self.codes(), ["number-means-something-else"])
        self.choices = load_json(ROOT / CHOICES)
        self.choices["options"][3]["kind"] = "areas"
        self.assertEqual(self.codes(), ["number-means-something-else"])
        self.choices = load_json(ROOT / CHOICES)
        dwarf, thelra = self.choices["peoples"][2:]
        dwarf["race"], thelra["race"] = thelra["race"], dwarf["race"]
        self.assertEqual(self.codes(), ["number-means-something-else"] * 2)

    def test_shapes_and_areas_keep_their_meaning(self):
        styles = self.choices["options"][3]
        styles["values"][0]["shape"] = "hair_corn_parted"
        self.assertEqual(self.codes(), ["number-means-something-else"])
        self.choices = load_json(ROOT / CHOICES)
        self.choices["options"][3]["areas"].reverse()
        self.assertEqual(self.codes(), ["number-means-something-else"])
        self.choices = load_json(ROOT / CHOICES)
        way = {"number": 6, "name": "way", "kind": "areas", "on": 4, "coloured_by": 5}
        self.choices["options"].append({**way, "values": [{"number": 1, "name": "tips", "areas": [3, 4]}]})
        (self.root / CHOICES).write_text(json.dumps(self.choices), encoding="utf-8")
        self.assertEqual(add(self.root), 2)
        self.assertEqual(self.codes(), [])
        way = self.choices["options"][5]
        way["values"][0]["areas"] = [2, 4]
        self.assertEqual(self.codes(), ["number-means-something-else"])
        way["values"][0]["areas"] = [3, 4]
        way["on"] = 7
        self.assertEqual(self.codes(), ["number-means-something-else"])
        way["on"] = 4
        body, style = self.choices["options"][0], self.choices["options"][3]
        body["coloured_by"], style["coloured_by"] = style["coloured_by"], body["coloured_by"]
        self.assertEqual(self.codes(), ["number-means-something-else"] * 2)

    def test_a_kept_file_of_another_form_is_a_finding(self):
        for text in ("[]", '{"version": 1, "peoples": {}, "options": {}, "values": null}'):
            (self.root / KEPT).write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unknown form"):
                add(self.root)

    def test_offers_order_and_tones_may_change(self):
        self.choices["peoples"][0]["offers"].pop()
        self.choices["options"][1]["values"].reverse()
        self.choices["options"][1]["values"][0]["colour"] = "#000000"
        self.assertEqual(self.codes(), [])

    def test_the_command_only_adds(self):
        before = (self.root / KEPT).read_bytes()
        self.assertEqual(add(self.root), 0)
        self.assertEqual((self.root / KEPT).read_bytes(), before)
        self.choices["options"][3]["values"].append({"number": 11, "name": "fringe", "shape": "hair_fringe"})
        self.assertEqual(self.codes(), ["not-kept"])
        (self.root / CHOICES).write_text(json.dumps(self.choices), encoding="utf-8")
        self.assertEqual(add(self.root), 1)
        self.assertEqual(self.codes(), [])
        after = (self.root / KEPT).read_text(encoding="utf-8")
        self.assertEqual(after.replace('    "4.11": ["fringe", "hair_fringe"],\n', "").encode(), before)

        self.choices["options"][3]["values"][0].update(name="curls", shape="hair_curls")
        self.choices["options"][3]["values"].append({"number": 12, "name": "knot", "shape": "hair_knot"})
        (self.root / CHOICES).write_text(json.dumps(self.choices), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "nothing was added"):
            add(self.root)
        self.assertEqual((self.root / KEPT).read_text(encoding="utf-8"), after)


if __name__ == "__main__":
    unittest.main()
