from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import tempfile
from typing import Any, Callable
import unittest
from unittest import mock

from tools.validate_dyes import KEPT, PICTURES, main, validate
from tools.world_conversion import dyes, newcomers


COLOURS = [*dyes.by_hand()["ordinary"], *dyes.by_hand()["special"]]
LOOKS = {
    "colours": {"dyes": dict.fromkeys(COLOURS, "#000000"), "metals": {"steel": "#8996ac"}, "stones": {}},
    "bodies": {},
    "items": {
        "axe": [["axe", "steel", "madder", "steel"]],
        "robe": [["cloak", "bone"]],
        "ring": [],
        "axe_old": [["axe", "steel", "steel", "steel"]],
    },
}
FIGURE = {
    "shapes": {
        "axe": {"place": "weapon", "areas": ["metal", "leather", "metal"]},
        "axe_long": {"place": "weapon", "areas": ["metal", "leather", "metal", "leather"]},
        "cloak": {"place": "back", "areas": ["cloth"]},
    }
}
ARCHETYPES = """Object axe
type 15
face axe.101
end
Object Robe
type 87
face robe.112
end
Object ring
type 70
face ring.101
end
Object statue
type 15
no_pick 1
face axe_old.101
end
"""


class ValidateDyesTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.looks = json.loads(json.dumps(LOOKS))
        nothing = mock.patch.dict(dyes.by_hand(), {"takes": {}})
        nothing.start()
        self.addCleanup(nothing.stop)
        self.add("arch/all.arc", ARCHETYPES)
        self.add("maps/all", "")
        self.add("figures/man/man.figure.json", json.dumps(FIGURE))
        self.pictures = {"pictures": {name: {} for name in (
            *map(dyes.image_of, COLOURS), *(one["image"] for one in dyes.by_hand()["ingredients"].values()),
            newcomers.by_hand()["kettle"]["image"],
        )}}
        self.add(str(PICTURES), json.dumps(self.pictures))
        self.write_looks()
        self.add(str(KEPT), '{"version": 1, "dyes": {}, "pictures": {}, "items": {}}')
        self.assertEqual(self.run_with("--add"), 0)

    def add(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def write_looks(self) -> None:
        self.add("figures/looks.json", json.dumps(self.looks))

    def run_with(self, option: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(["--root", str(self.root), option])

    def kept(self) -> dict[str, Any]:
        return json.loads((self.root / KEPT).read_text(encoding="utf-8"))

    def codes(self) -> list[str]:
        return [found["code"] for found in validate(self.root)["diagnostics"]]

    def test_a_new_file_holds_everything(self) -> None:
        kept = self.kept()
        self.assertEqual(kept["pictures"], {"axe": [1, 2, 1], "axe_old": [1, 1, 1], "robe": [1]})
        self.assertEqual(kept["items"], {"axe": "axe", "robe": "robe"})
        self.assertEqual(kept["dyes"]["raven"], "dyes")
        report = validate(self.root)
        self.assertEqual((report["ok"], report["scan"]["can_be_dyed"]), (True, 2))
        self.assertEqual(self.run_with("--check"), 0)

    def test_what_would_change_an_item_stops_it_and_cannot_be_added(self) -> None:
        def items(**looks: Any) -> Callable[[dict[str, Any]], None]:
            return lambda data: data["items"].update(looks)

        def other_group(data: dict[str, Any]) -> None:
            del data["colours"]["dyes"]["raven"]
            data["colours"]["metals"]["raven"] = "#000000"

        before = (self.root / KEPT).read_bytes()
        for change, code in (
            (items(axe=[["axe", "steel", "madder", "madder"]]), "areas-differ"),
            (items(axe=[["axe", "steel", "steel", "steel"]]), "areas-differ"),
            (items(axe=[["cloak", "bone"]]), "areas-differ"),
            (items(axe=[]), "areas-differ"),
            # A new area comes before old ones.
            (items(robe=[["axe", "madder", "madder", "bone"]], axe=[["cloak", "bone"], ["axe", "bone", "madder", "bone"]]), "areas-differ"),
            (lambda data: data["colours"]["dyes"].pop("raven"), "dye-is-gone"),
            (other_group, "dye-in-another-group"),
        ):
            self.looks = json.loads(json.dumps(LOOKS))
            change(self.looks)
            self.write_looks()
            special = [name for name in dyes.by_hand()["special"] if name in self.looks["colours"]["dyes"]]
            with self.subTest(code), mock.patch.dict(dyes.by_hand(), {"special": special}):
                self.assertIn(code, self.codes())
                self.assertEqual(self.run_with("--check"), 1)
                self.assertEqual(self.run_with("--add"), 1)
                self.assertEqual((self.root / KEPT).read_bytes(), before)

    def test_what_may_change(self) -> None:
        self.looks["colours"]["dyes"]["madder"] = "#ff0000"
        # Other colours, and metal in place of dye, at the same numbers.
        self.looks["items"]["axe"] = [["axe", "woad", "steel", "woad"]]
        self.write_looks()
        self.assertEqual(self.codes(), [])

    def test_a_new_area_at_the_end_has_to_be_added(self) -> None:
        self.looks["items"]["axe"] = [["axe_long", "steel", "madder", "steel", "woad"]]
        self.looks["items"]["whip"] = [["axe", "steel", "steel", "steel"]]
        self.write_looks()
        self.assertEqual(self.codes(), ["not-kept", "not-kept"])
        self.assertEqual(self.run_with("--add"), 0)
        self.assertEqual(self.codes(), [])
        self.assertEqual(self.kept()["pictures"]["axe"], [1, 2, 1, 3])

    def test_an_item_with_another_picture_is_only_listed(self) -> None:
        self.add("arch/all.arc", ARCHETYPES.replace("face axe.101", "face robe.101"))
        del self.looks["items"]["axe"]
        self.write_looks()
        self.run_with("--add")
        report = validate(self.root)
        self.assertTrue(report["ok"], report)
        self.assertEqual(
            report["items_with_another_picture"], [{"item": "axe", "kept": "axe", "now": "robe"}]
        )

    def test_a_missing_or_strange_file_is_refused(self) -> None:
        for text in ("{}", "no", '{"version": 2, "dyes": {}, "pictures": {}, "items": {}}'):
            self.add(str(KEPT), text)
            self.assertEqual(self.codes(), ["bad-file"])
            self.assertEqual(self.run_with("--add"), 1)
        (self.root / KEPT).unlink()
        self.assertEqual(self.codes(), ["bad-file"])
        # Making it anew would forget all that was released.
        self.assertEqual(self.run_with("--add"), 1)
        self.assertFalse((self.root / KEPT).exists())

    def test_every_pot_and_ingredient_has_a_picture(self) -> None:
        for image in ("dye_pot_sky", "husks"):
            del self.pictures["pictures"][image]
        self.add(str(PICTURES), json.dumps(self.pictures))
        self.assertEqual(
            validate(self.root)["diagnostics"],
            [{"code": "item-without-picture", "item": item} for item in ("dye_sky", "walnut_husk")],
        )

    def test_an_exception_for_a_picture_that_is_gone(self) -> None:
        with mock.patch.dict(dyes.by_hand(), {"takes": {"gone": {"1": "metal"}}}):
            self.assertEqual(self.codes(), ["exception-for-no-picture"])


if __name__ == "__main__":
    unittest.main()
