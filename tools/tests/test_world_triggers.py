from copy import deepcopy
import json
from pathlib import Path
from unittest import mock

from tools.tests.test_world_conversion import thing
from tools.tests.test_world_dialogue import LOST_STICK, QUEST, SmallWorld, interfaces
from tools.world_conversion import ConversionError, interfaces as interface_files, show, triggers


ARCHETYPES = """Object place
type 118
end
Object on_reach
type 118
sub_type 10
end
Object on_use
type 118
sub_type 1
end
Object on_pick_up
type 118
sub_type 5
end
Object mouth
layer 0
type 98
end
Object tree
name old tree
layer 5
type 77
end
"""
PART = {"quest": "lost_stick", "part": "get_stick"}
BEGUN = {"check": "part_begun", **PART}
NOT_ENDED = {"check": "part_completed", **PART, "not": True}
IMPORTS = """from Atrinik import *
from QuestManager import QuestManager
from InterfaceQuests import lost_stick
qm = QuestManager(activator, lost_stick)
"""
SCRIPTS = {
    "/isle/clearing.py": IMPORTS + """
if activator.direction == 7 and qm.started("get_stick") and not qm.completed("get_stick"):
    pl.DrawInfo("\\nIt must be here.", COLOR_YELLOW)
""",
    "/isle/saw.py": """from Atrinik import *
def main():
    SetReturnValue(1)
    for m, x, y in activator.SquaresAround(1):
        for obj in m.GetLayer(x, y, LAYER_WALL):
            if obj.name == "old tree":
                stick = CreateObject("stick")
                stick.nrof = 2
                stick.InsertInto(activator)
                pl.DrawInfo("Two sticks.", COLOR_YELLOW)
                return
    pl.DrawInfo("No tree.", COLOR_YELLOW)
main()
""",
    "/isle/heap.py": IMPORTS + """
if qm.started("get_stick") and not qm.completed("get_stick"):
    me.f_quest_item = True
else:
    pl.DrawInfo("Leave it.", COLOR_YELLOW)
    SetReturnValue(1)
""",
}  # fmt: skip
TREE = {"check": "used_on", "layer": "wall", "named": "old tree", "tiles": 1}


def tell(text):
    return {"tell": text, "color": "yellow"}


def known_triggers():
    """Return a copy of its own for each test, which can change it."""

    known = {
        "isle.clearing": {
            "script": "/isle/clearing.py",
            "when": "reach",
            "cases": [
                {
                    "if": [{"check": "faces", "direction": "west"}, BEGUN, NOT_ENDED],
                    "steps": [tell("It must be here.")],
                }
            ],
        },
        "isle.saw": {
            "script": "/isle/saw.py",
            "when": "use_item",
            "item": "coin",
            "cases": [
                {
                    "if": [TREE],
                    "prevents": True,
                    "steps": [{"do": "give", "item": "stick", "count": 2}, tell("Two sticks.")],
                },
                {"prevents": True, "steps": [tell("No tree.")]},
            ],
        },
        "isle.heap": {
            "script": "/isle/heap.py",
            "when": "pick_up",
            "stays_for_others": True,
            "cases": [
                {
                    "if": [BEGUN, NOT_ENDED],
                    "steps": [{"do": "change_item", "fields": {"is_quest_item": True}}],
                },
                {"prevents": True, "steps": [tell("Leave it.")]},
            ],
        },
    }
    return deepcopy(known)


class WorldTriggerTests(SmallWorld):
    """Uses the small world of the dialogue tests, with three triggers."""

    def setUp(self):
        super().setUp()
        self.add("arch/triggers.arc", ARCHETYPES)
        self.add("maps" + QUEST, interfaces(LOST_STICK))
        for script, text in SCRIPTS.items():
            self.add("maps" + script, text)
        self.known = known_triggers()
        self.waits = {"step 4: data": ["/isle/", "/isle/deep/one.py"], "nobody": ["/isle/deep/"]}

        def table():
            return triggers.Table({"triggers": self.known, "waits": self.waits})

        for target in (
            "tools.world_conversion.triggers.table",
            "tools.world_conversion.compare.trigger_table",
        ):
            patch = mock.patch(target, table)
            patch.start()
            self.addCleanup(patch.stop)

    def place(self, script="isle/clearing.py", **fields):
        return thing("mouth", 1, 0, thing("on_reach", race=script), **fields)

    def saw(self, *inside):
        return thing("coin", 0, 1, thing("on_use", race="/isle/saw.py"), *inside)

    def heap(self):
        return thing("stick", 1, 1, thing("on_pick_up", race="/isle/heap.py"))

    def everything(self, *more):
        tree = thing("tree", 0, 1)
        return self.convert(self.place(), self.saw(), self.heap(), tree, *more)

    def test_scripts_become_triggers(self):
        documents = self.everything()
        for name, item in self.known.items():
            fields = documents[f"defs/trigger/{name}.jsonc"]["fields"]
            self.assertEqual(fields, {k: v for k, v in item.items() if k != "script"})
        text = json.dumps(documents)
        self.assertIn('"does": "isle.clearing"', text)
        for script in SCRIPTS:
            self.assertNotIn(script, text)
        self.assertEqual(self.world.scripts, ())
        self.assertGreater(self.compared.triggers, 100)

    def test_a_trigger_that_nothing_starts_is_not_in_the_world(self):
        documents = self.convert(self.place())
        self.assertIn("defs/trigger/isle.clearing.jsonc", documents)
        self.assertNotIn("defs/trigger/isle.heap.jsonc", documents)

    def test_what_a_trigger_gives_can_be_needed(self):
        only = "waits for a trigger: only a script can give it"
        mel = self.speaker(QUEST, name="Old Mel")
        self.convert(mel)
        self.assertEqual(len(self.left(only)), 1)
        self.convert(mel, self.saw(), thing("tree", 0, 1))
        self.assertEqual(self.left(only), [])

    def test_other_scripts_are_listed_with_who_gets_them(self):
        self.add("maps/isle/other.py", "")
        others = [
            self.place("/isle/other.py"),
            self.place("isle/deep/one.py"),
            self.place("/isle/deep/two.py"),
            self.place("/elsewhere.py"),
        ]
        self.convert(*others)
        self.assertEqual(
            [tuple(script) for script in self.world.scripts],
            [
                ("/elsewhere.py", triggers.UNDECIDED, ("/a 1,0",)),
                ("/isle/deep/one.py", "step 4: data", ("/a 1,0",)),
                ("/isle/deep/two.py", "nobody", ("/a 1,0",)),
                ("/isle/other.py", "step 4: data", ("/a 1,0",)),
            ],
        )

    def test_the_comparison_notices_a_script_that_is_not_listed(self):
        self.convert(self.place("/isle/other.py"))
        self.world = self.world._replace(scripts=())
        with self.assertRaisesRegex(ConversionError, "the list of scripts"):
            self.compare()

    def test_the_comparison_notices_every_difference(self):
        changes = {
            "a condition": lambda k: k["isle.clearing"]["cases"][0]["if"].pop(0),
            "a direction": lambda k: k["isle.clearing"]["cases"][0]["if"].__setitem__(
                0, {"check": "faces", "direction": "east"}
            ),
            "a text": lambda k: k["isle.saw"]["cases"][1]["steps"].__setitem__(0, tell("No.")),
            "a color": lambda k: k["isle.saw"]["cases"][1]["steps"][0].pop("color"),
            "a number": lambda k: k["isle.saw"]["cases"][0]["steps"][0].update(count=3),
            "a distance": lambda k: k["isle.saw"]["cases"][0]["if"][0].update(tiles=0),
            "a longer distance": lambda k: k["isle.saw"]["cases"][0]["if"][0].update(tiles=2),
            "what it prevents": lambda k: k["isle.heap"]["cases"][1].pop("prevents"),
            "a field": lambda k: k["isle.heap"]["cases"][0]["steps"][0]["fields"].update(
                is_identified=True
            ),
            "a case that never holds": lambda k: k["isle.heap"]["cases"].insert(
                1, k["isle.heap"]["cases"][0]
            ),
        }
        for what, change in changes.items():
            with self.subTest(what):
                self.known = known_triggers()
                change(self.known)
                with self.assertRaisesRegex(ConversionError, r"^isle\."):
                    self.everything()

    def test_what_a_trigger_cannot_do_is_refused(self):
        clearing, saw, heap = known_triggers()
        cases = [
            (clearing, {"prevents": True}, None, "cannot be prevented"),
            (clearing, None, {"do": "close"}, "not a step"),
            (clearing, None, {"do": "change_item", "fields": {}}, "only what is picked up"),
            (saw, None, {"do": "give", "item": "nothing", "count": 1}, "no such item"),
            (saw, None, {"do": "give", "item": "stick"}, "other settings"),
            (heap, None, {"do": "start_part", "quest": "lost_stick", "part": "x"}, "no such quest"),
            (heap, None, {"do": "hint", "text": "", "help": "x", "seconds": 1}, "no such help"),
            (heap, {"if": [{"check": "speaker_fights"}]}, None, "nobody speaks"),
            (heap, {"if": [TREE]}, None, "nothing to use it on"),
            (saw, {"if": [{**TREE, "named": "young tree"}]}, None, "nothing to use it on"),
        ]
        for name, case, step, why in cases:
            with self.subTest(why):
                self.known = known_triggers()
                first = self.known[name]["cases"][0]
                first.update(case or {})
                if step:
                    first["steps"].append(step)
                with self.assertRaisesRegex(ConversionError, why):
                    self.everything()

    def test_a_script_has_to_be_where_its_trigger_fits(self):
        wrong = {
            "does not run on": thing("mouth", 0, 0, thing("on_use", race="/isle/clearing.py")),
            "is in stick": thing("stick", 0, 0, thing("on_use", race="/isle/saw.py")),
            "has settings": thing(
                "mouth", 0, 0, thing("on_reach", race="/isle/clearing.py", slaying="x")
            ),
            "what the place itself does": self.place(connected=3),
            "without its script": thing("coin", 0, 0),
        }
        for why, one in wrong.items():
            with self.subTest(why):
                with self.assertRaisesRegex(ConversionError, why):
                    self.everything(one)

    def test_a_command_prints_a_trigger(self):
        self.everything()
        lines = show.find(self.output, "isle.saw")
        for line in (
            "Trigger isle.saw",
            "  When a player does this: use_item coin",
            "  1. if used_on layer wall named \"old tree\" tiles 1, instead of what usually happens:",
            "      * give stick count 2",
            "  2. in any other case, instead of what usually happens:",
        ):
            self.assertIn(line, lines)
        self.assertIn("Trigger isle.heap", show.find(self.output, "lost_stick"))


class ChangeTests(SmallWorld):
    def test_a_change_must_fit_and_keep_the_lines(self):
        for old, new, fits in (
            (b"one", b"two", True),
            (b"missing", b"two", False),
            (b"o", b"0", False),  # Twice.
            (b"one", b"two\n", False),
        ):
            change = {"file": "a", "old": old.decode(), "new": new.decode()}
            with mock.patch.object(interface_files, "changes", lambda c=change: [c]):
                if fits:
                    self.assertEqual(interface_files.changed(b"one or", "a"), b"two or")
                    self.assertEqual(interface_files.changed(b"one or", "b"), b"one or")
                else:
                    with self.assertRaises(ConversionError):
                        interface_files.changed(b"one or", "a")

    def test_the_changes_fit_the_real_files(self):
        root = Path(__file__).resolve().parents[2]
        for file in {change["file"] for change in interface_files.changes()}:
            text = (root / file).read_bytes()
            changed = interface_files.changed(text, file)
            self.assertNotEqual(changed, text)
            self.assertEqual(changed.count(b"\n"), text.count(b"\n"))


class GuardTests(SmallWorld):
    def test_an_ordinary_guard_shouts_in_a_fight(self):
        generic = "maps/python/generic/guard.py"
        text = (Path(__file__).resolve().parents[2] / generic).read_text(encoding="utf-8")
        self.add(generic, text)
        documents = self.convert(self.speaker("/python/generic/guard.py"))
        talk = documents["defs/dialogue/services.guard.jsonc"]["fields"]
        demon = {"check": "speaker_fights_a", "race": "demon"}
        self.assertIn(demon, talk["openings"][0]["if"])
        first = talk["topics"][0]["steps"][0]
        self.assertEqual((first["do"], len(first["texts"])), ("say_aloud_one_of", 3))
