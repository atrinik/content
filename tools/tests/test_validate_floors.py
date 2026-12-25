from __future__ import annotations

import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from tools.validate_floors import main, validate


ARCHETYPES = """Object floor
type 71
layer 1
end
Object spawn_point
type 81
end
Object guard
type 80
layer 6
end
Object chair
type 79
layer 4
end
Object cannon
type 79
layer 5
end
Object beacon
type 126
end
Object wall
type 77
layer 5
end
"""


class ValidateFloorsTest(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.root = Path(temporary_directory.name)
        for folder in ("arch", "maps"):
            (self.root / folder).mkdir()
        (self.root / "arch" / "test.arc").write_text(ARCHETYPES, encoding="utf-8")

    def findings(self, *things: str) -> list[tuple[str, str]]:
        (self.root / "maps" / "deck").write_text(
            "arch map\nwidth 2\nheight 2\nend\n" + "".join(things), encoding="utf-8"
        )
        return [
            (item["code"], item["archetype"])
            for item in validate(self.root)["diagnostics"]
        ]

    @staticmethod
    def thing(name: str, fields: str = "", inside: str = "") -> str:
        return "arch {}\nx 1\ny 1\n{}{}end\n".format(name, fields, inside)

    def test_spawn_point_and_its_creature_are_checked_separately(self):
        deck = self.thing("floor", "sub_layer 1\nz 50\n")
        low = "arch guard\ntype 83\nend\n"
        high = "arch guard\ntype 83\nsub_layer 1\nend\n"
        beacon = "arch beacon\nend\n"
        point = ("spawn-point-below-raised-floor", "spawn_point")
        creature = ("spawned-creature-below-raised-floor", "guard")

        self.assertEqual(
            [point, creature], self.findings(deck, self.thing("spawn_point", "", low))
        )
        self.assertEqual(
            [point], self.findings(deck, self.thing("spawn_point", "", high))
        )
        self.assertEqual(
            [creature],
            self.findings(deck, self.thing("spawn_point", "sub_layer 1\n", low)),
        )
        self.assertEqual(
            [],
            self.findings(
                deck, self.thing("spawn_point", "sub_layer 1\n", high + beacon)
            ),
        )

    def test_ground_below_the_deck_is_a_floor_too(self):
        self.assertEqual(
            [],
            self.findings(
                self.thing("floor"),
                self.thing("floor", "sub_layer 1\nz 50\n"),
                self.thing("spawn_point", "", "arch guard\ntype 83\nend\n"),
                self.thing("chair", "sub_layer 2\n"),
            ),
        )

    def test_furniture_may_carry_its_own_height(self):
        deck = self.thing("floor", "z 50\n")
        chair = ("thing-below-raised-floor", "chair")

        self.assertEqual(
            [chair], self.findings(deck, self.thing("chair", "sub_layer 1\n"))
        )
        self.assertEqual(
            [chair], self.findings(deck, self.thing("chair", "sub_layer 1\nz 41\n"))
        )
        self.assertEqual(
            [], self.findings(deck, self.thing("chair", "sub_layer 1\nz 42\n"))
        )

    def test_scenery_on_the_wall_layer_is_checked(self):
        deck = self.thing("floor", "sub_layer 1\nz 50\n")

        self.assertEqual(
            [("thing-below-raised-floor", "cannon")],
            self.findings(deck, self.thing("cannon")),
        )

    def test_walls_may_reach_below_a_deck(self):
        deck = self.thing("floor", "sub_layer 1\nz 50\n")

        self.assertEqual(
            [],
            self.findings(deck, self.thing("wall"), self.thing("wall", "layer 3\n")),
        )

    def test_check_fails_on_findings(self):
        self.findings(self.thing("floor", "z 50\n"), self.thing("chair", "sub_layer 1\n"))
        arguments = ["--root", str(self.root)]

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, main(arguments))
            self.assertEqual(1, main(arguments + ["--check"]))


if __name__ == "__main__":
    unittest.main()
