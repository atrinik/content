from __future__ import annotations

from pathlib import Path
import shutil
import tempfile
import unittest

from tools.check_models import SOURCE, credit_row
from tools.validate_models import FOLDER, check_files, check_names, check_values, read_table, validate
from tools.world_conversion.source import Prototype


REAL = Path(__file__).resolve().parents[2] / FOLDER


def archetype(name: str, **fields: str) -> Prototype:
    return Prototype(name, fields, None, (), None, None)


class ValidateModelsTest(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.folder = Path(temporary_directory.name) / FOLDER
        shutil.copytree(REAL, self.folder)

    def messages(self) -> list[str]:
        return [found.get("message") or f"{found['code']} {found['file']}" for found in check_files(self.folder)]

    def test_the_real_models_are_whole(self):
        self.assertEqual(self.messages(), [])

    def test_finds_changed_missing_and_unknown_files(self):
        model = self.folder / "models" / "bed.twmodel"
        data = model.read_bytes()
        model.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        self.assertIn("models/bed.twmodel: changed", self.messages())
        # What a checkout without Git LFS has.
        model.write_text("version https://git-lfs.github.com/spec/v1\n", encoding="utf-8")
        self.assertIn("models/bed.twmodel: not a model", self.messages())
        model.unlink()
        self.assertIn("models/bed.twmodel: missing", self.messages())
        model.write_bytes(data)
        (self.folder / "models" / "note.txt").write_text("Ann", encoding="utf-8")
        self.assertIn("models/note.txt: not in SHA256SUMS", self.messages())
        (self.folder / "models" / "note.txt").unlink()
        (self.folder / "note.txt").write_text("Ann", encoding="utf-8")
        self.assertEqual(self.messages(), ["unknown-file note.txt"])
        (self.folder / "note.txt").unlink()
        (self.folder / "COPYING").unlink()
        self.assertEqual(self.messages(), ["missing-file COPYING"])

    def test_a_source_that_asks_for_a_credit_is_named_with_its_address(self):
        credits = self.folder / "CREDITS.md"
        text = credits.read_text(encoding="utf-8")
        self.assertIn("fab.com/listings/", text)
        credits.write_text(text.replace("fab.com/listings/", "fab.com/"), encoding="utf-8")
        wrong = "CREDITS.md does not say the same"
        self.assertEqual(
            [message for message in self.messages() if wrong in message],
            [f"models/{name}.twmodel: {wrong}" for name in ("snowman", "snowman_giant")],
        )

    def test_a_creature_made_from_a_person_names_what_is_ours(self):
        end = "Universal Animation Library by Quaternius (CC0)"
        people = f"Universal Base Characters and {end}, reshaped; "
        for source, row in (
            (people + "clothes own work", "The man, reshaped; clothes are ours"),
            (people + "clothes and weapon own work", "The man, reshaped; clothes and weapon are ours"),
            (people + "clothes and wings own work", "The woman, reshaped; clothes and wings are ours"),
            (f"own work; the bones and the movements idle, walk and fall after the {end}",
             "Bones, idle, walk and fall; the rest is ours"),
            ("own work", "-"),
        ):
            with self.subTest(source=source):
                self.assertIn(f" | {row} | - |", credit_row("orc", SOURCE.fullmatch(source)))
        for source in (people + "all own work", f"own work; after the {end}", f"own work; {end}", people[:-2]):
            self.assertIsNone(SOURCE.fullmatch(source), source)

    def test_a_tool_that_stops_is_a_finding(self):
        (self.folder / "SHA256SUMS").write_text("Ann\n", encoding="utf-8")
        (message,) = self.messages()
        self.assertIn("ValueError", message)

    def test_finds_a_line_without_its_model(self):
        table = self.folder / "models.tsv"
        text = table.read_text(encoding="utf-8")
        table.write_text(text.replace("\tbed\t", "\tcradle\t", 1), encoding="utf-8")
        self.assertEqual(self.messages(), ["models.tsv, line 2 (bed_1a.111): no such model"])

    def test_finds_lines_that_cannot_be_read(self):
        table = self.folder / "models.tsv"
        first, line, *others = table.read_text(encoding="utf-8").split("\n")
        fields = line.split("\t")
        for changed, message in (
            (fields[:-1], "too many or too few columns"),
            ([*fields, "more"], "too many or too few columns"),
            ([*fields[:8], "-1", *fields[9:]], "no such pose"),
            ([*fields[:8], "x", *fields[9:]], "no such pose"),
        ):
            table.write_text("\n".join([first, "\t".join(changed), *others]), encoding="utf-8")
            self.assertEqual(self.messages(), [f"models.tsv, line 2 ({fields[0]}): {message}"])

    def test_the_names_are_those_of_the_repository(self):
        lines = [
            {"picture": "chair.111", "archetypes": "chair"},
            {"picture": "torch.112", "archetypes": "torch torch_old"},
        ]
        prototypes = {
            "chair": archetype("chair", face="chair.111"),
            "torch": archetype("torch", face="torch.111", animation="torch"),
            "torch_old": archetype("torch_old", face="torch.112"),
        }
        animations = {"torch": (1, ["torch.111", "torch.112"])}

        def codes(pictures=("chair.111", "torch.112")) -> list[tuple[str, int]]:
            return [(found["code"], found["line"]) for found in check_names(lines, pictures, prototypes, animations)]

        self.assertEqual(codes(), [])
        self.assertEqual(codes(["chair.111"]), [("unknown-picture", 3)])
        animations["torch"] = (1, ["torch.111"])
        self.assertEqual(codes(), [("archetype-without-the-picture", 3)])
        del prototypes["chair"], prototypes["torch"]
        self.assertEqual(codes(), [("unknown-archetype", 2), ("unknown-archetype", 3)])

    def test_finds_values_that_no_client_can_read(self):
        lines = read_table(REAL)
        bed, half = lines[0], next(line for line in lines if line["model"] == "-")
        self.assertEqual(list(check_values([bed, half])), [])

        def codes(line: dict) -> list[tuple]:
            return [(found["code"], found.get("column")) for found in check_values([line])]

        self.assertEqual(codes({**bed, "east": "abc"}), [("bad-value", "east")])
        self.assertEqual(codes({**bed, "up": "-"}), [("bad-value", "up")])
        self.assertEqual(codes({**bed, "line": "maybe", "use": "all"}), [("bad-value", "line"), ("bad-value", "use")])
        self.assertEqual(codes({**bed, "line": "-"}), [("bad-value", "line")])
        self.assertEqual(codes({**bed, "archetypes": ""}), [("bad-value", "archetypes")])
        self.assertEqual(codes({**bed, "note": None}), [("other-columns", None)])

    def test_a_renamed_column_is_a_finding(self):
        table = self.folder / "models.tsv"
        text = table.read_text(encoding="utf-8")
        for column in ("picture", "archetypes", "use"):
            table.write_text(text.replace(column, "name", 1), encoding="utf-8")
            report = validate(self.folder.parent)
            self.assertFalse(report["ok"])
            self.assertEqual({found["code"] for found in report["diagnostics"]}, {"other-columns"})

    def test_reads_the_real_table(self):
        lines = read_table(REAL)
        self.assertEqual(lines[0]["picture"], "bed_1a.111")
        self.assertEqual(list(check_values(lines)), [])


if __name__ == "__main__":
    unittest.main()
