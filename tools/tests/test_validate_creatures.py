from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
import unittest

from tools.content_contracts.contracts import ContractError, load_json, validate_instance
from tools.figure_files import folders_of_people, read_figure
from tools.validate_creatures import (
    FIGURE_SCHEMA, FIGURES, LIST, MODEL_SCHEMA, MODELS, ROOT, SIZES,
    check_creatures, check_figures, check_models, main, validate,
)


class ValidateCreaturesTest(unittest.TestCase):
    def setUp(self):
        self.creatures = {"rat_a": {"figure": "rat", "colours": [[1, 2, 3], [4, 5, 6]]}}
        self.areas = {"rat": 2}

    def codes(self) -> list[str]:
        found = check_creatures(self.creatures, "figure", "colours", self.areas, {"rat_a", "man"}, {"man"})
        return [one["code"] for one in found]

    def test_the_real_lists_fit(self):
        self.assertEqual(validate(ROOT), {"ok": True, "diagnostics": [], "scan": {"figures": 70, "models": 70}})
        self.assertEqual(main(["--check"]), 0)

    def test_finds_what_does_not_fit(self):
        self.assertEqual(self.codes(), [])
        self.creatures["rat_a"]["colours"].pop()
        self.assertEqual(self.codes(), ["number-of-colours"])
        self.creatures["rat_a"]["figure"] = "bat"
        self.assertEqual(self.codes(), ["unknown-figure", "unused"])
        self.creatures = {name: {"figure": "rat", "colours": [[0, 0, 0]] * 2} for name in ("man", "rat_z")}
        self.assertEqual(self.codes(), ["in-the-lists-of-people-as-well", "unknown-animation"])

    def test_a_model_keeps_its_own_colours_without_dyes(self):
        def codes(*dyes: list) -> list[str]:
            creatures = {f"rat_{number}": {"model": "rat", "dyes": own} for number, own in enumerate(dyes)}
            return [one["code"] for one in check_creatures(creatures, "model", "dyes", self.areas, creatures, ())]

        two = [[1, 2, 3], [4, 5, 6]]
        self.assertEqual(codes([], []), [])
        self.assertEqual(codes(two, two), [])
        self.assertEqual(codes(two, []), ["number-of-colours"], "Only its dyes tell a rat from the others.")
        self.assertEqual(codes(two[:1]), ["number-of-colours"])
        self.creatures["rat_a"]["colours"] = []
        self.assertEqual(self.codes(), ["number-of-colours"], "The areas of a figure have no colour of their own.")

    def test_a_creature_can_do_all_that_happens_to_it(self):
        files = {"rat": {end: read_figure(ROOT / FIGURES / "rat" / ("rat" + end))[0] for end in SIZES}}
        self.assertEqual([*check_figures(files)], [])
        half = files["rat"][SIZES[1]]
        del half["actions"]["fall"]
        half["bodies"]["mouse"] = half["bodies"]["rat"]
        half["shapes"]["hat"] = {}
        found = [*check_figures(files)]
        self.assertEqual([one["code"] for one in found], ["other-body", "pieces-of-a-creature", "missing-actions"])
        self.assertEqual({one["file"] for one in found}, {"rat.half.figure.json"})
        moves = dict.fromkeys(("idle", "walk", "strike", "fall"), 1)
        self.assertEqual(
            [*check_models({"rat": {"moves": moves}})],
            [{"code": "missing-actions", "actions": ["hurt"], "model": "rat"}],
        )

    def test_only_the_list_makes_a_folder_one_of_a_creature(self):
        with tempfile.TemporaryDirectory() as folder:
            figures = Path(folder)
            for name in ("man", "rat"):
                (figures / name).mkdir()
            people = lambda: [path.name for path in folders_of_people(figures)]
            self.assertEqual(people(), ["man", "rat"])
            (figures / LIST).write_text(json.dumps({"figures": {"rat": {}}}), encoding="utf-8")
            self.assertEqual(people(), ["man"])
            (figures / LIST).write_text("Ann", encoding="utf-8")
            self.assertEqual(people(), ["man", "rat"])

    def test_the_form(self):
        for folder, schema, colours in ((FIGURES, FIGURE_SCHEMA, "colours"), (MODELS, MODEL_SCHEMA, "dyes")):
            real = load_json(ROOT / folder / LIST)
            for value in ([[1, 2]], [[1, 2, 256]], [["#ffffff"]], None):
                table = copy.deepcopy(real)
                table["creatures"]["rat_a"][colours] = value
                with self.subTest(folder=folder, value=value), self.assertRaises(ContractError):
                    validate_instance(table, load_json(ROOT / schema))

        table = load_json(ROOT / FIGURES / LIST)
        table["figures"]["rat"]["walk"] = 0
        with self.assertRaises(ContractError):
            validate_instance(table, load_json(ROOT / FIGURE_SCHEMA))


if __name__ == "__main__":
    unittest.main()
