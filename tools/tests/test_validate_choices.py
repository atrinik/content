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


def figure_file(*pieces: str) -> str:
    """Return a figure file with these pieces, as far as `read_shapes` reads it."""

    return json.dumps({
        "bodies": {"man": {"build": "person"}},
        "shapes": {piece: {"art": {"person": {}}} for piece in pieces},
    })


class ReadShapesTest(unittest.TestCase):
    def test_smaller_sets_take_no_piece_away(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name) / "figures" / "man"
            folder.mkdir(parents=True)
            for end, pieces in (
                ("", ("hat", "sword", "cap")), (".half", ("hat", "sword", "cap")), (".sit", ("hat", "sword")),
                (".shoot", ("hat",)), (".shoot.half", ("hat",)), (".seat", ()), (".seat.half", ()),
            ):
                (folder / f"man{end}.figure.json").write_text(figure_file(*pieces), encoding="utf-8")
            self.assertEqual(read_shapes(Path(name))["man"].keys(), {"hat", "sword"})


BODY, SKIN, HAIR_COLOUR, HAIR_STYLE, STREAKS, TIPS, SHADOWS, BEARD, BEARD_COLOUR, EARS = range(1, 11)
HORNS, HORN_COLOUR, TAIL, TAIL_COLOUR, TAIL_TIP = range(11, 16)
LAYERS = {STREAKS: "_streaks", TIPS: "_tips", SHADOWS: "_shade"}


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
            low = f"{shape}_low"
            self.figures[body][shape] = {**self.figures[body]["hair"], "instead": low}
            self.figures[body][low] = dict(self.figures[body]["hair_low"])

    def without_layers(self) -> None:
        self.option(HAIR_STYLE).pop("layers")
        self.choices["options"] = [one for one in self.choices["options"] if one["number"] not in LAYERS]
        for people in (self.human, self.half_elf, self.thelra):
            people["offers"] = [row for row in people["offers"] if row["option"] not in LAYERS]

    def codes(self) -> set[str]:
        return {found["code"] for found in check(self.choices, self.figures, self.outfits, self.players)}

    def test_the_real_list_fits(self):
        self.assertEqual(self.codes(), set())
        self.assertEqual(list(compare(load_json(ROOT / KEPT), lines_now(self.choices))), [])

    def test_what_whoever_has_chosen_nothing_looks_like(self):
        bodies = {
            row["animation"]: next(body for body in people["bodies"] if body["body"] == row["body"])
            for people in self.choices["peoples"]
            for row in people["animations"]
        }
        self.assertEqual(
            {animation: body["figure"] for animation, body in bodies.items()},
            {
                "human_male": "man", "half_elf_male": "man", "human_female": "woman", "half_elf_female": "woman",
                "thelra_male": "thelra_man", "thelra_female": "thelra_woman",
            },
        )
        own = {body["figure"]: {row["option"]: row["shape"] for row in body["own"]} for body in bodies.values()}
        self.assertEqual(
            own,
            {
                "man": {HAIR_STYLE: "hair"},
                "woman": {HAIR_STYLE: "hair"},
                "thelra_man": {HAIR_STYLE: "hair_parted", EARS: "ears_upright_l"},
                "thelra_woman": {HAIR_STYLE: "hair_shoulder", EARS: "ears_upright_l"},
            },
        )
        self.assertEqual(
            {row["option"]: row["shape"] for row in self.dwarf["bodies"][0]["own"]},
            {HAIR_STYLE: "hair_parted", BEARD: "beard_long", EARS: "ears_round_l"},
        )

    def test_dwarves_choose_only_once_both_bodies_are_there(self):
        self.assertEqual(self.dwarf["offers"], [])
        self.dwarf["offers"] = copy.deepcopy(self.human["offers"])
        self.assertIn("offers-without-all-bodies", self.codes())
        self.figures["dwarf_woman"] = self.figures["dwarf_man"]
        self.dwarf["bodies"].append({**self.dwarf["bodies"][0], "body": 2, "figure": "dwarf_woman"})
        self.dwarf["animations"] = [{"animation": "dwarf_male", "body": 1}, {"animation": "dwarf_female", "body": 2}]
        self.offer(self.dwarf, EARS, [2, 1, 3, 4])
        self.assertEqual(self.codes(), set())

    def test_the_dwarf_man_waits_for_the_woman(self):
        self.assertEqual([row["figure"] for row in self.dwarf["bodies"]], ["dwarf_man"])
        self.assertEqual(self.dwarf["animations"], [])
        self.dwarf["animations"] = [{"animation": "dwarf_male", "body": 1}]
        self.assertIn("animations-without-all-bodies", self.codes())
        self.figures["dwarf_woman"] = self.figures["dwarf_man"]
        self.dwarf["bodies"].append({**self.dwarf["bodies"][0], "body": 2, "figure": "dwarf_woman"})
        self.assertEqual(self.codes(), {"look-with-another-body"})
        # Once she is there, nobody may forget to show them.
        self.dwarf["animations"] = []
        self.assertEqual(self.codes(), {"animations-without-all-bodies"})

    def test_nobody_is_without_ears(self):
        own = self.dwarf["bodies"][0]["own"]
        self.dwarf["bodies"][0]["own"] = [row for row in own if row["option"] != EARS]
        self.assertEqual(self.codes(), {"nothing-of-its-own"})
        self.dwarf["bodies"][0]["own"] = own
        self.offer(self.dwarf, EARS, [2, 1, 3, 4])
        self.assertNotIn("none-does-not-fit", self.codes())
        self.offer(self.dwarf, EARS, [2, 1, 3, 4, 0])
        self.assertIn("none-does-not-fit", self.codes())

    def test_what_a_body_has_of_its_own_belongs_to_its_option(self):
        own = self.dwarf["bodies"][0]["own"]
        ears = next(row for row in own if row["option"] == EARS)
        beard = next(row for row in own if row["option"] == BEARD)
        beard["shape"] = ears["shape"]
        self.assertEqual(self.codes(), {"own-shape-does-not-fit"})
        own.remove(beard)
        own.append({"option": EARS, "shape": "ears_round_m"})
        self.assertEqual(self.codes(), {"there-twice"})
        own.pop()
        self.assertEqual(self.codes(), set())
        # Ears may have hair on them, but nothing says which colour a third area has.
        self.figures["dwarf_man"][ears["shape"]]["areas"].append({})
        self.assertEqual(self.codes(), {"number-of-areas"})
        self.figures["dwarf_man"][ears["shape"]]["areas"].append({})
        self.assertEqual(self.codes(), {"own-shape-does-not-fit", "number-of-areas"})

    def test_a_shape_says_when_it_has_fewer_areas(self):
        ears = {value["shape"]: value for value in self.option(EARS)["values"]}
        self.assertEqual({name for name in ears if "areas" not in ears[name]}, {"ears_upright_m", "ears_upright_l"})
        for name, areas in (
            ("ears_broad_l", 2), ("ears_broad_l", None), ("ears_round_m", 3), ("ears_upright_l", 1), ("ears_upright_l", 2),
        ):
            self.choices = copy.deepcopy(self.real)
            value = next(value for value in self.option(EARS)["values"] if value["shape"] == name)
            value.pop("areas", None)
            if areas:
                value["areas"] = areas
            self.assertEqual(self.codes(), {"number-of-areas"}, (name, areas))
        # With one colour there is nothing to say, and colours have no areas.
        for number, code in ((HORNS, "number-of-areas"), (SKIN, "value-of-another-kind")):
            self.choices = copy.deepcopy(self.real)
            self.option(number)["values"][0]["areas"] = 1
            self.assertEqual(self.codes(), {code})
        # Nobody is offered a colour for fur without ears that have some.
        self.choices = copy.deepcopy(self.real)
        self.thelra = self.choices["peoples"][3]
        self.thelra["offers"] = [row for row in self.thelra["offers"] if row["option"] == BODY]
        for row in self.thelra["bodies"]:
            row["own"] = [{"option": EARS, "shape": "ears_broad_l"}]
        self.offer(self.thelra, HAIR_COLOUR, [*range(1, 29)])
        self.assertIn("offered-but-nothing-shows-it", self.codes())
        self.offer(self.thelra, EARS, [6, 5])
        self.assertIn("offered-but-nothing-shows-it", self.codes())
        self.offer(self.thelra, EARS, [6, 5, 8])
        self.assertNotIn("offered-but-nothing-shows-it", self.codes())
        # All bodies need the same, since the list has one number for all.
        self.choices = copy.deepcopy(self.real)
        self.figures["dwarf_man"]["ears_round_m"]["areas"].append({})
        self.assertEqual(self.codes(), {"number-of-areas"})

    def test_only_the_thelra_are_offered_what_is_theirs(self):
        offers = {
            people["name"]: {row["option"]: set(row["values"]) for row in people["offers"]}
            for people in self.choices["peoples"]
        }
        self.assertEqual(offers["dwarf"], {})
        # The first is what whoever makes a character sees first: no tail, and the ears of the body.
        first = {row["option"]: row["values"][0] for row in self.thelra["offers"]}
        self.assertEqual([first[number] for number in (EARS, HORNS, TAIL, TAIL_TIP)], [8, 0, 0, 12])
        self.assertEqual(offers["human"], offers["half_elf"])
        more = {number: values - offers["human"].get(number, set()) for number, values in offers["thelra"].items()}
        self.assertEqual(
            {number: values for number, values in more.items() if values},
            {
                SKIN: set(range(11, 19)), HAIR_STYLE: {11}, EARS: {5, 6, 7, 8}, HORNS: set(range(5)),
                HORN_COLOUR: {1, 2, 3, 4}, TAIL: {0, 1}, TAIL_COLOUR: set(range(29)), TAIL_TIP: set(range(1, 29)),
            },
        )

    def test_a_piece_has_a_colour_for_each_area(self):
        self.assertEqual(
            {number: self.option(number)["also_coloured_by"] for number in (EARS, TAIL)},
            {EARS: [HAIR_COLOUR], TAIL: [TAIL_TIP]},
        )
        self.assertEqual({len(self.figures["thelra_man"][name]["areas"]) for name in ("ears_upright_l", "tail")}, {2})
        self.option(TAIL).pop("also_coloured_by")
        self.assertEqual(self.codes(), {"offered-without-picture", "offered-but-nothing-shows-it"})
        for wrong, code in (([TAIL], "coloured-by-no-colour"), ([99], "coloured-by-no-colour"),
                            ([TAIL_COLOUR], "there-twice"), ([TAIL_TIP, TAIL_TIP], "there-twice")):
            self.option(TAIL)["also_coloured_by"] = wrong
            self.assertEqual(self.codes(), {code}, wrong)
        self.option(TAIL)["also_coloured_by"] = [TAIL_TIP]
        self.option(BODY)["also_coloured_by"] = [HAIR_COLOUR]
        self.assertEqual(self.codes(), {"option-of-another-kind"})
        self.option(BODY).pop("also_coloured_by")
        # Under a hat it has the same areas.
        self.figures["thelra_man"]["ears_upright_m_low"]["areas"].pop()
        self.assertEqual(self.codes(), {"offered-without-picture"})

    def test_the_usual_colour_is_there_without_a_choice(self):
        usual = {number: self.option(number).get("usual") for number in (HORN_COLOUR, TAIL_COLOUR, TAIL_TIP)}
        self.assertEqual(usual, {HORN_COLOUR: 1, TAIL_COLOUR: None, TAIL_TIP: 12})
        self.assertEqual(self.option(TAIL_COLOUR)["follows"], HAIR_COLOUR)
        # It is the way back, so it is offered, and none would say nothing.
        self.offer(self.thelra, HORN_COLOUR, [2, 3, 4])
        self.assertEqual(self.codes(), {"usual-is-not-offered"})
        self.offer(self.thelra, HORN_COLOUR, [0, 1, 2, 3, 4])
        self.assertEqual(self.codes(), {"none-does-not-fit"})
        for number, value, code in (
            (HORN_COLOUR, 5, "unknown-value"), (TAIL_COLOUR, 1, "usual-does-not-fit"),
            (STREAKS, 1, "usual-does-not-fit"), (HORNS, 1, "option-of-another-kind"),
        ):
            self.choices = copy.deepcopy(self.real)
            self.option(number)["usual"] = value
            self.assertEqual(self.codes(), {code}, number)
        # A tone of the hair that changes has to change at the tip, too.
        self.assertEqual(self.option(TAIL_TIP)["values"], self.option(HAIR_COLOUR)["values"])
        for number in (HORN_COLOUR, TAIL_TIP):
            self.choices = copy.deepcopy(self.real)
            self.option(number).pop("usual")
            self.assertEqual(self.codes(), {"no-usual-colour"})

    def test_all_styles_and_a_bald_head_are_offered(self):
        # Only thelra have a mane.
        styles = [value["number"] for value in self.option(HAIR_STYLE)["values"] if value["name"] != "mane"]
        for people in (self.human, self.half_elf):
            offered = next(row["values"] for row in people["offers"] if row["option"] == HAIR_STYLE)
            self.assertEqual(offered, [*styles, 0])
        self.assertEqual(not_offered(self.choices, self.figures), [])

    def test_a_style_is_offered_only_if_every_body_has_it(self):
        self.without_layers()
        self.half_elf["offers"] = [row for row in self.half_elf["offers"] if row["option"] != HAIR_STYLE]
        for body in ("man", "woman"):
            self.figures[body] = {
                name: piece
                for name, piece in self.figures[body].items()
                if not name.startswith("hair_") or name == "hair_low"
            }
        self.offer(self.human, HAIR_STYLE, [0, 1])
        self.assertEqual(self.codes(), {"offered-without-picture"})
        self.draw("hair_parted", "man")
        self.assertEqual(self.codes(), {"offered-without-picture"})
        self.assertEqual(not_offered(self.choices, self.figures), [])
        self.draw("hair_parted", "woman")
        self.assertEqual(self.codes(), set())
        # The half-elves have the same bodies, but nobody has said that they can choose it.
        self.assertEqual(not_offered(self.choices, self.figures), [{"people": "half_elf", "shape": "hair_parted"}])

    def test_a_style_has_a_version_for_under_a_hat(self):
        self.without_layers()
        self.offer(self.human, HAIR_STYLE, [1])
        for wrong in (
            lambda pieces: pieces.pop("hair_parted_low"),
            lambda pieces: pieces["hair_parted"].pop("instead"),
            lambda pieces: pieces["hair_parted"].update(instead="hair_low"),
            lambda pieces: pieces["hair_parted"].update(place="head"),
            lambda pieces: pieces["hair_parted"].update(areas=["cloth", "cloth"]),
            lambda pieces: pieces["hair_parted_low"].update(areas=[]),
        ):
            self.draw("hair_parted", "man", "woman")
            self.assertEqual(self.codes(), set())
            wrong(self.figures["woman"])
            self.assertEqual(self.codes(), {"offered-without-picture"})
        # Other than a beard, hair may not vanish, not even on all bodies.
        self.draw("hair_parted", "man", "woman")
        for pieces in self.figures.values():
            pieces["hair_parted"].pop("instead")
            pieces.pop("hair_parted_low")
        self.assertEqual(self.codes(), {"offered-without-picture"})

    def test_a_body_without_own_hair_needs_the_same_pictures(self):
        for body in self.human["bodies"]:
            body["own"] = []
        self.without_layers()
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
        self.offer(self.human, HAIR_STYLE, [*range(1, 11), 0])
        self.offer(self.human, HAIR_COLOUR, [0, *range(1, 29)])
        self.assertEqual(self.codes(), {"none-does-not-fit"})

    def test_a_people_without_bodies_is_offered_nothing(self):
        self.offer(self.dwarf, SKIN, [value["number"] for value in self.option(SKIN)["values"]])
        self.assertIn("offers-without-all-bodies", self.codes())
        self.dwarf["offers"] = []
        self.human["bodies"].pop()
        self.assertIn("offers-without-all-bodies", self.codes())

    def test_finds_what_is_not_there(self):
        self.offer(self.human, SKIN, [*range(1, 23)])
        self.assertEqual(self.codes(), {"unknown-value"})
        self.offer(self.human, SKIN, [*range(1, 11)])
        self.offer(self.human, 99, [1])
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
        self.assertEqual(shared, {"brown", "honey", "violet"})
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
        colour = {"number": 99, "name": "another_colour", "kind": "colour", "free_colours": False, "values": []}
        self.choices["options"].append(colour)
        self.assertEqual(self.codes(), {"option-without-values"})
        colour["free_colours"] = True
        self.assertEqual(self.codes(), set())
        self.offer(self.human, SKIN, [])
        self.assertIn("nothing-offered", self.codes())

    def test_a_colour_is_offered_only_where_it_shows(self):
        for body in self.human["bodies"]:
            body["own"] = []
        self.human["offers"] = [row for row in self.human["offers"] if row["option"] != HAIR_STYLE]
        self.assertEqual(self.codes(), {"offered-but-nothing-shows-it"})

    def test_colours_over_the_hair_need_a_style(self):
        # A body's own hair has a colour, but nothing lies over it.
        self.human["offers"] = [row for row in self.human["offers"] if row["option"] != HAIR_STYLE]
        found = check(self.choices, self.figures, self.outfits, self.players)
        self.assertEqual({one["code"] for one in found}, {"offered-but-nothing-shows-it"})
        self.assertEqual({one["option"] for one in found}, {"streaks", "tips", "shadows"})

    def test_streaks_tips_and_shadows_are_offered_and_so_is_none(self):
        self.assertEqual(
            self.option(HAIR_STYLE)["layers"],
            [
                {"ending": "_shade", "coloured_by": SHADOWS},
                {"ending": "_streaks", "coloured_by": STREAKS},
                {"ending": "_tips", "coloured_by": TIPS},
            ],
        )
        for number in LAYERS:
            for people in (self.human, self.half_elf):
                offered = next(row["values"] for row in people["offers"] if row["option"] == number)
                self.assertEqual(offered, [*range(1, 29), 0])
            self.offer(self.human, number, [*range(1, 29)])
            self.assertEqual(self.codes(), {"none-is-missing"})
            self.offer(self.human, number, [0])
            self.assertEqual(self.codes(), {"none-does-not-fit"})
            self.offer(self.human, number, [*range(1, 29), 0])

    def test_all_colours_of_the_hair_are_the_same(self):
        for change in (
            lambda values: values.pop(),
            lambda values: values[0].update(colour="#000000"),
            lambda values: values[0].update(name="coal"),
        ):
            for number in (HAIR_COLOUR, *LAYERS):
                self.choices = copy.deepcopy(self.real)
                change(self.option(number)["values"])
                self.assertIn("layer-with-other-colours", self.codes())

    def test_a_beard_has_the_colour_of_the_hair_until_one_is_chosen(self):
        self.assertEqual(self.option(BEARD)["coloured_by"], BEARD_COLOUR)
        self.assertEqual(self.option(BEARD_COLOUR)["follows"], HAIR_COLOUR)
        for people in (self.human, self.half_elf):
            offers = {row["option"]: row["values"] for row in people["offers"]}
            self.assertEqual([offers[BEARD], offers[BEARD_COLOUR]], [[*range(1, 8), 0], [*range(29)]])
        # None is the way back to the colour of the hair.
        self.offer(self.human, BEARD_COLOUR, [*range(1, 29)])
        self.assertEqual(self.codes(), {"none-is-missing"})
        self.offer(self.human, BEARD_COLOUR, [0])
        self.assertEqual(self.codes(), {"none-does-not-fit"})
        self.choices = copy.deepcopy(self.real)
        self.option(BEARD_COLOUR)["values"][0]["name"] = "coal"
        self.assertEqual(self.codes(), {"other-colours-than-it-follows"})
        for number in (BEARD, BEARD_COLOUR, 99):
            self.choices = copy.deepcopy(self.real)
            self.option(BEARD_COLOUR)["follows"] = number
            self.assertEqual(self.codes(), {"follows-no-colour"})
        for number, followed in ((BEARD_COLOUR, STREAKS), (STREAKS, HAIR_COLOUR)):
            self.choices = copy.deepcopy(self.real)
            self.option(number)["follows"] = followed
            self.assertEqual(self.codes(), {"layer-follows"})
        self.choices = copy.deepcopy(self.real)
        self.option(HAIR_COLOUR)["follows"] = SKIN
        self.assertIn("follows-no-colour", self.codes())
        self.choices = copy.deepcopy(self.real)
        self.option(BEARD)["follows"] = HAIR_COLOUR
        self.assertEqual(self.codes(), {"option-of-another-kind"})

    def test_a_beard_may_vanish_under_a_helmet(self):
        self.assertNotIn("instead", self.figures["man"]["beard_short"])
        self.assertEqual(self.figures["man"]["beard_long"]["instead"], "beard_long_low")
        for wrong in (
            lambda pieces: pieces.pop("beard_short"),
            lambda pieces: pieces["beard_short"].update(instead="beard_long_low"),
            lambda pieces: pieces["beard_short"].update(areas=[]),
            lambda pieces: pieces["beard_long"].pop("instead"),
            lambda pieces: pieces.pop("beard_long_low"),
            # It would show under a helmet on one body only.
            lambda pieces: (pieces["beard_long"].pop("instead"), pieces.pop("beard_long_low")),
        ):
            self.figures = copy.deepcopy(self.shapes)
            wrong(self.figures["woman"])
            self.assertEqual(self.codes(), {"offered-without-picture"})
        self.figures = copy.deepcopy(self.shapes)
        self.figures["woman"]["beard_short"]["place"] = "neck"
        self.assertEqual(self.codes(), {"shapes-at-other-places"})

    def test_a_layer_fits_its_style(self):
        for wrong in (
            lambda pieces: pieces["hair_braid_tips"].pop("instead"),
            lambda pieces: pieces.pop("hair_braid_tips_low"),
            lambda pieces: pieces["hair_braid_tips"].update(instead="hair_braid_low"),
            lambda pieces: pieces["hair_braid_tips"].update(place="head"),
            lambda pieces: pieces["hair_braid_tips"].update(areas=[]),
            lambda pieces: pieces["hair_braid_tips_low"].update(areas=[]),
            lambda pieces: pieces["hair_braid_tips_low"].update(place="hair"),
            lambda pieces: (pieces["hair_braid_tips"].pop("instead"), pieces.pop("hair_braid_tips_low")),
        ):
            self.figures = copy.deepcopy(self.shapes)
            wrong(self.figures["woman"])
            self.assertEqual(self.codes(), {"layer-does-not-fit"})
        self.figures = copy.deepcopy(self.shapes)
        self.option(BEARD)["layers"] = [{"ending": "_tips", "coloured_by": TIPS}]
        for pieces in self.figures.values():
            pieces["beard_short_tips"] = {**pieces["beard_short"], "instead": "beard_short_tips_low"}
            pieces["beard_short_tips_low"] = dict(pieces["beard_long_low"])
        self.assertEqual(self.codes(), {"layer-does-not-fit"})

    def test_a_style_may_lack_a_layer_but_on_all_bodies(self):
        self.assertNotIn("hair_shaved_tips", self.figures["man"])
        self.assertNotIn("hair_mohawk_streaks_low", self.figures["man"])
        for name in ("hair_braid_tips", "hair_braid_tips_low"):
            self.figures["woman"].pop(name)
        self.assertEqual(self.codes(), {"layer-is-not-drawn"})
        for name in ("hair_braid_tips", "hair_braid_tips_low"):
            self.figures["man"].pop(name)
        self.assertEqual(self.codes(), set())
        for pieces in self.figures.values():
            pieces["hair_shaved_tips_low"] = dict(pieces["hair_braid_streaks_low"])
        self.assertEqual(self.codes(), {"layer-is-not-drawn"})
        self.option(HAIR_STYLE)["layers"][0]["ending"] = "_glow"
        self.assertEqual(self.codes(), {"layer-is-not-drawn"})

    def test_a_layer_has_a_colour_and_a_name_of_its_own(self):
        layers = self.option(HAIR_STYLE)["layers"]
        layers[0]["coloured_by"] = BODY
        self.assertEqual(self.codes(), {"coloured-by-no-colour"})
        layers[0]["coloured_by"] = STREAKS
        self.assertEqual(self.codes(), {"there-twice"})
        layers[0].update(coloured_by=SHADOWS, ending="_tips")
        self.assertEqual(self.codes(), {"there-twice"})
        self.choices = copy.deepcopy(self.real)
        self.option(SKIN)["layers"] = layers
        self.assertEqual(self.codes(), {"option-of-another-kind"})
        self.choices = copy.deepcopy(self.real)
        self.option(HAIR_STYLE).pop("coloured_by")
        self.assertEqual(self.codes(), {"option-of-another-kind"})

    def test_only_what_colours_nothing_else_can_be_none(self):
        self.option(HAIR_STYLE)["layers"][0]["coloured_by"] = HAIR_COLOUR
        for people in (self.human, self.half_elf, self.thelra):
            people["offers"] = [row for row in people["offers"] if row["option"] != SHADOWS]
        self.assertEqual(self.codes(), set())
        self.offer(self.human, HAIR_COLOUR, [*range(1, 29), 0])
        self.assertEqual(self.codes(), {"none-does-not-fit"})

    def test_a_people_may_have_only_styles_without_a_layer(self):
        self.offer(self.half_elf, HAIR_STYLE, [3, 0])
        self.assertEqual(self.codes(), {"layer-is-not-drawn"})
        self.half_elf["offers"] = [row for row in self.half_elf["offers"] if row["option"] != TIPS]
        self.assertEqual(self.codes(), set())

    def test_everybody_can_go_back_to_the_colours_of_the_name(self):
        for number in (HAIR_COLOUR, *LAYERS, BEARD_COLOUR, TAIL_COLOUR):
            self.option(number)["values"][1]["colour"] = "#000000"
        self.assertEqual(self.codes(), {"colour-of-outfits-differs"})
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
        self.assertEqual(self.codes(), {"animations-without-all-bodies"})

    def test_there_are_not_more_offers_than_the_server_can_send(self):
        values = self.option(SKIN)["values"]
        values += [{"number": n, "name": f"skin_{n}", "colour": "#000000"} for n in range(22, 1100)]
        others = sum(len(row["values"]) for row in self.human["offers"] if row["option"] != SKIN)
        self.offer(self.human, SKIN, [*range(1, 1025 - others)])
        self.assertEqual(self.codes(), set())
        self.offer(self.human, SKIN, [*range(1, 1026 - others)])
        self.assertEqual(self.codes(), {"too-many-offers"})

    def test_the_form(self):
        schema = load_json(ROOT / SCHEMA)
        validate_instance(self.choices, schema)
        for wrong in (
            lambda: self.option(SKIN)["values"][0].update(number=0),
            lambda: self.option(SKIN)["values"][0].update(number=1 << 24),
            lambda: self.option(SKIN)["values"][0].update(colour="red"),
            lambda: self.option(SKIN).pop("values"),
            lambda: self.option(HAIR_STYLE)["layers"][0].update(ending="tips"),
            lambda: self.option(HAIR_STYLE)["layers"][0].pop("coloured_by"),
            lambda: self.option(BEARD_COLOUR).update(follows="hair_colour"),
            lambda: self.option(TAIL).update(also_coloured_by=TAIL_TIP),
            lambda: self.option(TAIL).update(also_coloured_by=[]),
            lambda: self.option(EARS)["values"][0].update(areas=0),
            lambda: self.option(TAIL_TIP).update(usual="white"),
            lambda: self.choices["peoples"][0].update(words="Humans"),
            lambda: self.choices["peoples"][0].update(description=""),
            lambda: self.choices["peoples"][0].update(description="Two\nlines"),
            lambda: self.choices["peoples"][0].update(description="Two\u2028lines"),
            lambda: self.choices["peoples"][0].update(description="A line and its end\n"),
            lambda: self.choices["peoples"][0].update(description="Some <b>bold</b> words"),
            lambda: self.choices["peoples"][0].update(description="w" * 601),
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
        self.choices["options"][3]["kind"] = "body"
        self.assertEqual(self.codes(), ["number-means-something-else"])
        self.choices = load_json(ROOT / CHOICES)
        dwarf, thelra = self.choices["peoples"][2:]
        dwarf["race"], thelra["race"] = thelra["race"], dwarf["race"]
        self.assertEqual(self.codes(), ["number-means-something-else"] * 2)

    def test_shapes_and_what_is_coloured_keep_their_meaning(self):
        styles = self.choices["options"][3]
        styles["values"][0]["shape"] = "hair_corn_parted"
        self.assertEqual(self.codes(), ["number-means-something-else"])
        self.choices = load_json(ROOT / CHOICES)
        body, style = self.choices["options"][0], self.choices["options"][3]
        body["coloured_by"], style["coloured_by"] = style["coloured_by"], body["coloured_by"]
        self.assertEqual(self.codes(), ["number-means-something-else"] * 2)

    def test_streaks_never_become_tips(self):
        layers = self.choices["options"][3]["layers"]
        layers.reverse()
        self.assertEqual(self.codes(), [])
        layers[0]["coloured_by"], layers[1]["coloured_by"] = layers[1]["coloured_by"], layers[0]["coloured_by"]
        self.assertEqual(self.codes(), ["number-means-something-else"] * 2)
        layers.pop()
        self.assertIn("number-is-gone", self.codes())
        self.choices = load_json(ROOT / CHOICES)
        self.choices["options"][8].pop("follows")
        self.assertEqual(self.codes(), ["number-means-something-else"])

    def test_the_second_colour_and_the_usual_one_stay(self):
        tail = self.choices["options"][12]
        tail["also_coloured_by"].append(HAIR_COLOUR)
        self.assertEqual(self.codes(), ["not-kept"])
        tail["also_coloured_by"] = [HAIR_COLOUR]
        self.assertEqual(self.codes(), ["number-means-something-else"])
        tail.pop("also_coloured_by")
        self.assertEqual(self.codes(), ["number-is-gone"])
        self.choices = load_json(ROOT / CHOICES)
        self.choices["options"][14]["usual"] = 1
        self.assertEqual(self.codes(), ["number-means-something-else"])

    def test_a_kept_file_of_another_form_is_a_finding(self):
        for text in ("[]", '{"version": 1, "peoples": {}, "options": {}, "more_colours": {}, "layers": {}, "values": null}'):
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
        self.choices["options"][3]["values"].append({"number": 12, "name": "fringe", "shape": "hair_fringe"})
        self.assertEqual(self.codes(), ["not-kept"])
        (self.root / CHOICES).write_text(json.dumps(self.choices), encoding="utf-8")
        self.assertEqual(add(self.root), 1)
        self.assertEqual(self.codes(), [])
        after = (self.root / KEPT).read_text(encoding="utf-8")
        self.assertEqual(after.replace(',\n    "4.12": ["fringe", "hair_fringe"]', "").encode(), before)

        self.choices["options"][3]["values"][0].update(name="curls", shape="hair_curls")
        self.choices["options"][3]["values"].append({"number": 13, "name": "knot", "shape": "hair_knot"})
        (self.root / CHOICES).write_text(json.dumps(self.choices), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "nothing was added"):
            add(self.root)
        self.assertEqual((self.root / KEPT).read_text(encoding="utf-8"), after)


if __name__ == "__main__":
    unittest.main()
