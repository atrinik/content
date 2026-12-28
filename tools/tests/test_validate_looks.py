from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
from typing import Any, Mapping
import unittest

from tools.validate_looks import main, validate


FIGURES = Path(__file__).resolve().parents[2] / "figures"

ARCHETYPES = """Object sword
type 15
face sword.101
end
Object ring
type 70
face ring.101
inv_face ring_known.101
animation shining
inv_animation turning
end
Object lamp
type 74
no_pick 1
face lamp.101
end
Object stones
type 14
face force.101
end
Object arrow
type 13
face arrow.101
end
Object chest
type 122
face chest.101
end
"""
ANIMATION = "anim shining\nring_shine.101\nring_shine.102\nmina\nanim turning\nring_turn.101\nmina\n"
ARTIFACT = "artifact sword_red\ndef_arch sword\nObject\nface sword_red.101\nend\n"
ITEMS = ["ring", "ring_blue", "ring_known", "ring_shine", "ring_turn", "sword", "sword_red"]


def shape(place: str, *areas: Any, **rest: Any) -> dict[str, Any]:
    return {"place": place, "areas": list(areas), **rest}


MAN = {
    "shapes": {
        "shirt": shape("shirt", "cloth", "leather"),
        "hands": shape("hands", "leather"),
        "sword": shape("weapon", {"material": "metal", "level": 90}, "leather"),
        "cloak": shape("back", "cloth", instead="cloak_over"),
        "cloak_over": shape("back_over", "cloth"),
        "hood": shape("head", "cloth"),
        "axe": shape("weapon", "metal"),
    }
}
WOMAN = copy.deepcopy(MAN)
WOMAN["shapes"]["shirt"]["areas"].insert(1, "cloth")
# How bright a piece is may differ between the bodies.
WOMAN["shapes"]["sword"]["areas"][0]["level"] = 95
WOMAN["shapes"]["gloves"] = WOMAN["shapes"].pop("hands")
LOOKS = {
    "version": 1,
    "colours": {"dyes": {"red": "#aa0000", "blue": "#0000aa"}, "metals": {"steel": "#8996ac"}, "stones": {}},
    "bodies": {
        "man": {"shirt": [["shirt", 0, 1]], "gloves": [["hands", 0]]},
        "woman": {"shirt": [["shirt", 0, 0, 1]], "gloves": [["gloves", 0]]},
    },
    "items": {
        "ring": [], "ring_blue": [], "ring_known": [], "ring_shine": [["cloak", "blue"], ["shirt", "red", "blue"]], "ring_turn": [],
        "sword": [["sword", "steel", "red"]], "sword_red": [["sword", "red", "red"]],
    },
}
OUTFITS = {
    "version": 1,
    "dyes": {"red": "#aa0000", "blue": "#0000aa"},
    "hair": {"black": "#33302f", "white": "#e4e1da"},
    "skins": [{"name": "fair", "colour": "#e2af8c", "hair": ["black", "black", "white"]}],
    "areas": {"man": {"shirt": ["cloth", "belt"]}, "woman": {"shirt": ["vest", "blouse", "belt"]}},
    "outfits": {"man": [{"shirt": ["red", "blue"]}], "woman": [{"shirt": ["red", "red", "blue"]}]},
}


def pick(outfits: Mapping[str, Any], name: str, body: str) -> tuple[str, str, int]:
    """Return the skin, hair and outfit of a name, by the rule in docs/FIGURES.md."""

    number = 0x811C9DC5
    for byte in name.lower().encode("utf-8"):
        number = (number ^ byte) * 0x01000193 & 0xFFFFFFFF
    number, skin = divmod(number, len(outfits["skins"]))
    hair = outfits["skins"][skin]["hair"]
    number, colour = divmod(number, len(hair))
    return outfits["skins"][skin]["name"], hair[colour], number % len(outfits["outfits"][body])


class ValidateLooksTest(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.root = Path(temporary_directory.name)
        for folder in ("arch", "maps", "figures/man", "figures/woman"):
            (self.root / folder).mkdir(parents=True)
        (self.root / "arch" / "test.arc").write_text(ARCHETYPES, encoding="utf-8")
        (self.root / "arch" / "test.anim").write_text(ANIMATION, encoding="utf-8")
        (self.root / "arch" / "test.art").write_text(ARTIFACT, encoding="utf-8")
        # The changed ring lies in a chest.
        self.place("arch chest\narch ring\nface ring_blue.101\nend\nend\narch sword\nend\n")
        self.man, self.woman = copy.deepcopy(MAN), copy.deepcopy(WOMAN)
        self.looks, self.outfits = copy.deepcopy(LOOKS), copy.deepcopy(OUTFITS)

    def place(self, things: str) -> None:
        (self.root / "maps" / "town").write_text(
            "arch map\nwidth 1\nheight 1\nend\n" + things, encoding="utf-8"
        )

    def report(self) -> dict:
        for name, data in (
            ("man/man.figure.json", self.man), ("woman/woman.figure.json", self.woman),
            ("looks.json", self.looks), ("outfits.json", self.outfits),
        ):
            (self.root / "figures" / name).write_text(json.dumps(data), encoding="utf-8")
        return validate(self.root)

    def codes(self) -> list[str]:
        return sorted({item["code"] for item in self.report()["diagnostics"]})

    def test_accepts_whole_lists(self):
        report = self.report()
        self.assertEqual(report["diagnostics"], [])
        self.assertEqual(report["scan"], {"items": len(ITEMS), "outfits": 2})

    def test_every_item_that_can_be_worn_needs_a_look(self):
        self.looks["items"] = {}
        found = self.report()["diagnostics"]
        self.assertEqual({item["code"] for item in found}, {"item-without-look"})
        self.assertEqual([item["item"] for item in found], ITEMS)
        self.assertEqual({item["of"] for item in found}, {"ring", "sword", "sword_red", "town"})

    def test_finds_what_a_map_changes(self):
        for change in ("face new.101", "inv_face new.101", "animation new", "inv_animation new"):
            (self.root / "arch" / "test.anim").write_text(ANIMATION + "anim new\nnew.101\nmina\n", encoding="utf-8")
            self.place(f"arch ring\n{change}\nend\narch ring\nface ring_blue.101\nend\n")
            found = [(item["code"], item["item"], item["of"]) for item in self.report()["diagnostics"]]
            self.assertEqual(found, [("item-without-look", "new", "town")], change)
        self.place("arch arrow\ntype 15\nend\narch ring\nface ring_blue.101\nend\n")
        found = [(item["code"], item["item"], item["of"]) for item in self.report()["diagnostics"]]
        self.assertEqual(found, [("item-without-look", "arrow", "town")])

    def test_a_look_belongs_to_an_item(self):
        for name in ("arrow", "lamp", "force", "chest", "nothing"):
            self.looks["items"] = {**LOOKS["items"], name: []}
            self.assertEqual(self.codes(), ["look-of-no-item"], name)

    def test_finds_items_with_wrong_pieces_or_colours(self):
        for parts, code in (
            ([["whip", "red"]], "unknown-piece"),
            ([["hands", "red"]], "unknown-piece"),
            ([["cloak_over", "red"]], "stand-in"),
            ([["sword", "red"]], "number-of-colours"),
            ([["shirt", "red", "red", "red"]], "number-of-colours"),
            ([["hood", "green"]], "unknown-colour"),
            ([["hood", "red"], ["hood", "blue"]], "place-twice"),
            ([["shirt", "red", "red"], ["shirt", "red", "blue"]], "place-twice"),
            ([[]], "bad-file"),
        ):
            self.looks["items"]["ring"] = parts
            self.assertEqual(self.codes(), [code], parts)

    def test_a_piece_is_the_same_on_both_bodies(self):
        for change in ({"place": "neck"}, {"areas": ["leather"]}):
            self.woman = copy.deepcopy(WOMAN)
            self.woman["shapes"]["cloak"].update(change)
            self.assertEqual(self.codes(), ["pieces-differ"])

    def test_both_bodies_have_the_same_roles(self):
        for role, code in (
            ([], "roles-differ"),
            ([["gloves", 1]], "roles-differ"),
            ([["shirt", 0, 1, 1]], "roles-differ"),
            ([["gloves", 0, 0]], "number-of-colours"),
            ([["hands", 0]], "unknown-piece"),
        ):
            self.looks["bodies"]["woman"]["gloves"] = role
            self.assertEqual(self.codes(), [code], role)
        self.looks["bodies"]["woman"]["gloves"] = [["gloves", 0], ["gloves", 0]]
        self.looks["items"]["ring"] = [["gloves", "red"]]
        self.assertEqual(self.codes(), ["place-twice"])
        del self.looks["bodies"]["woman"]["gloves"]
        self.looks["items"]["ring"] = []
        self.assertEqual(self.codes(), ["roles-differ"])
        del self.looks["bodies"]["woman"]
        self.assertEqual(self.codes(), ["other-bodies"])

    def test_finds_wrong_colours(self):
        self.looks["colours"]["stones"]["red"] = "#ff0000"
        self.assertEqual(self.codes(), ["colour-twice"])
        for value in ("red", "#aa0000ff"):
            self.looks["colours"]["stones"] = {"ruby": value}
            self.assertEqual(self.codes(), ["bad-colour"])
        self.looks["colours"]["stones"] = {}
        self.outfits["hair"]["black"] = "#000"
        self.assertEqual(self.codes(), ["bad-colour"])
        self.outfits["hair"]["black"] = "#000000"
        self.outfits["skins"][0]["colour"] = "#000"
        self.assertEqual(self.codes(), ["bad-colour"])

    def test_finds_wrong_outfits(self):
        for change, code in (
            (lambda data: data["outfits"]["man"][0].pop("shirt"), "bad-outfit"),
            (lambda data: data["outfits"]["man"][0].update(shirt=["red"]), "bad-outfit"),
            (lambda data: data["outfits"]["man"][0].update(shirt=["red", "green"]), "unknown-colour"),
            (lambda data: data["outfits"]["man"].clear(), "no-outfits"),
            (lambda data: data["outfits"].pop("man"), "other-bodies"),
            (lambda data: data["skins"].clear(), "other-bodies"),
            (lambda data: data["skins"][0]["hair"].append("green"), "unknown-hair"),
            (lambda data: data["skins"][0]["hair"].clear(), "unknown-hair"),
            (lambda data: data["dyes"].update(green="#00aa00"), "dyes-differ"),
            (lambda data: data["dyes"].update(red="#ab0000"), "dyes-differ"),
            (lambda data: data["areas"]["man"].update(cloak_over=["cloth"]), "stand-in"),
            (lambda data: data["areas"]["man"].update(axe=["metal"], sword=["metal", "grip"]), "place-twice"),
        ):
            self.outfits = copy.deepcopy(OUTFITS)
            change(self.outfits)
            self.assertIn(code, self.codes())

    def test_other_bodies_share_a_list_or_have_their_own(self):
        (self.root / "figures" / "dwarf").mkdir()
        (self.root / "figures" / "dwarf" / "dwarf.figure.json").write_text(json.dumps(MAN), encoding="utf-8")
        self.looks["bodies"]["dwarf"] = LOOKS["bodies"]["man"]
        self.assertEqual(self.codes(), ["other-bodies"])
        own = {"areas": {"shirt": ["cloth", "belt"]}, "outfits": [{"shirt": ["red", "blue"]}]}
        for row, codes in (
            ({"outfits": "man"}, []),
            (own, []),
            ({"outfits": "woman"}, ["number-of-colours"]),
            ({"outfits": "dwarf"}, ["no-list-to-share"]),
            ({"outfits": "elf"}, ["no-list-to-share"]),
            ({"outfits": own["outfits"]}, ["no-list-to-share"]),
            ({**own, "outfits": "man"}, ["bad-file"]),
            ({**own, "outfits": []}, ["no-outfits"]),
            ({**own, "outfits": [{"shirt": ["red"]}]}, ["bad-outfit"]),
            ({"outfits": "man", "own": {}}, ["unknown-form"]),
        ):
            self.outfits["bodies"] = {"dwarf": row}
            self.assertEqual(self.codes(), codes, row)
        # Whoever is under `outfits` stays only there, because older clients read nothing else.
        self.outfits["bodies"] = {"dwarf": {"outfits": "man"}, "man": own}
        self.assertEqual(self.codes(), ["other-bodies"])
        self.outfits["bodies"] = {"dwarf": {"outfits": "man"}, "elf": own}
        self.assertEqual(self.codes(), ["other-bodies"])

    def test_outfits_do_not_need_every_dye(self) -> None:
        self.looks["colours"]["dyes"]["raven"] = "#17171c"
        self.assertEqual(self.codes(), [])

    def test_an_unknown_form_or_bad_file_is_a_finding_and_no_crash(self):
        for name in ("looks", "outfits"):
            data = getattr(self, name)
            for change in ({"version": 2}, {"more": {}}):
                setattr(self, name, {**data, **change})
                self.assertEqual(self.codes(), ["unknown-form"])
            for bad in ([], {}, 1):
                setattr(self, name, bad)
                self.assertFalse(self.report()["ok"])
            setattr(self, name, data)
        self.report()
        for name in ("looks.json", "outfits.json", "man/man.figure.json"):
            path = self.root / "figures" / name
            text = path.read_text(encoding="utf-8")
            path.write_text("{", encoding="utf-8")
            self.assertEqual({item["code"] for item in validate(self.root)["diagnostics"]}, {"bad-file"})
            path.write_text(text, encoding="utf-8")

    def test_the_command_fails_only_when_asked_to(self):
        self.looks["items"].pop("ring")
        self.report()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--root", str(self.root)]), 0)
            self.assertEqual(main(["--root", str(self.root), "--check"]), 1)


class PlayersKeepTheirLookTest(unittest.TestCase):
    """The order and length of these lists decide what every player looks like."""

    def setUp(self):
        self.outfits = json.loads((FIGURES / "outfits.json").read_text(encoding="utf-8"))

    def test_the_lists_that_a_name_picks_from_stay_as_they_are(self):
        self.assertEqual(
            [(skin["name"], skin["hair"]) for skin in self.outfits["skins"]],
            [
                ("porcelain", ["black", "brown", "chestnut", "red", "blond"]),
                ("fair", ["black", "brown", "chestnut", "red", "white"]),
                ("tan", ["black", "black", "brown", "brown", "white"]),
                ("olive", ["black", "black", "brown", "chestnut", "white"]),
                ("brown", ["black", "black", "black", "black", "grey"]),
                ("dark", ["black", "black", "black", "black", "white"]),
            ],
        )
        # The colours of shirt and trousers tell all outfits of a body apart.
        clothes = {
            body: [f"{outfit['shirt'][0]} {outfit['trousers'][0]}" for outfit in outfits]
            for body, outfits in self.outfits["outfits"].items()
        }
        self.assertEqual(clothes, {"man": MAN_CLOTHES, "woman": WOMAN_CLOTHES})
        for names in clothes.values():
            self.assertEqual(len(set(names)), len(names))

    def test_names_pick_what_the_document_says(self):
        for name, body, expected in (
            ("Ingrid", "woman", ("porcelain", "blond", 9)),
            ("Borin", "man", ("dark", "black", 14)),
            ("Ásta", "woman", ("dark", "black", 4)),
        ):
            self.assertEqual(pick(self.outfits, name, body), expected)
            self.assertEqual(pick(self.outfits, name.upper(), body), expected)


MAN_CLOTHES = [
    "bone slate", "sand charcoal", "slate sand", "moss charcoal",
    "walnut sand", "charcoal slate", "bone moss", "madder charcoal",
    "woad sand", "forest walnut", "teal sand", "plum slate",
    "rust charcoal", "weld walnut", "bone forest", "sand teal",
]
WOMAN_CLOTHES = [
    "bone slate", "sand moss", "slate charcoal", "moss walnut",
    "walnut sand", "charcoal slate", "bone plum", "madder charcoal",
    "woad slate", "forest sand", "teal charcoal", "plum charcoal",
    "rose walnut", "weld walnut", "rust slate", "sand teal",
]


if __name__ == "__main__":
    unittest.main()
