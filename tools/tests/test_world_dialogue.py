import json
from pathlib import Path
import tempfile
import unittest

from tools.tests.test_world_conversion import MATERIALS, add_looks, header, thing
from tools.world_conversion import ConversionError, show
from tools.world_conversion.compare import compare
from tools.world_conversion.names import names
from tools.world_conversion.source import load
from tools.world_conversion.world import Builder, write


ARCHETYPES = """Object grass
layer 1
type 71
end
Object old_woman
name old woman
layer 6
type 80
end
Object say_event
type 118
sub_type 6
end
Object quest_box
type 120
end
Object coin
name silver coin
layer 3
type 36
end
Object stick
name walking stick
layer 3
type 36
quest_item 1
end
Object spell_create_food
name light
type 29
end
"""
QUEST = "/interfaces/quests/lost_stick/quest.xml"
LOST_STICK = """
<quest name="The Lost Stick">
  <interface npc="Old Mel" state="completed">
    <dialog name="hello"><message>Thank you again, {activator.name}!</message></dialog>
  </interface>
  <part uid="get_stick" name="The Stick">
    <info>Find it.</info>
    <item arch="stick" name="Mel's stick"/>
    <interface npc="Old Mel" state="need_start">
      <dialog name="hello">
        <message color="yellow">{npc.name} sighs.</message>
        <response destination="sure" message="I'll look for it."/>
        <response action="close" message="Goodbye."/>
      </dialog>
      <dialog name="sure"><message>Good.</message><action start="get_stick"/></dialog>
    </interface>
    <interface npc="Old Mel" state="need_finish">
      <dialog name="hello"><message>Still {self.numtofinish} to go?</message></dialog>
    </interface>
    <interface inherit="need_finish_get_stick" npc="Old Mel" state="need_complete">
      <dialog name="hello">
        <message>Have you found it?</message>
        <response destination="here" message="Here it is."/>
      </dialog>
      <dialog name="here">
        <message>Oh, thank you!</message>
        <object arch="coin"/>
        <action complete="get_stick"/>
      </dialog>
    </interface>
  </part>
</quest>
"""


NEWLINE = "\n"  # The report and the comparison go by line.


def interfaces(body):
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<interfaces>{body}</interfaces>\n'


def interface(*dialogs, attributes=""):
    return f"<interface {attributes}>{NEWLINE.join(dialogs)}</interface>"


def dialog(name, *content):
    return f'<dialog name="{name}">{"".join(content)}</dialog>'


class SmallWorld(unittest.TestCase):
    """A map with room for a few characters, and what their talks need."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "content"
        self.output = self.root.parent / "conversion"
        self.add("arch/all.arc", ARCHETYPES)
        self.add("arch/materials", MATERIALS)
        add_looks(self)
        self.add("arch/hfiles", "help basics\nend\n")
        self.add("maps/regions.reg", "region isle\nend\n")
        self.add("maps/all.factions", "faction guards\nend\n")
        (self.root / "maps/interfaces").mkdir()

    def add(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    def speaker(self, script, *inside, **fields):
        event = thing("say_event", race=script)
        return thing("old_woman", 0, 0, event, *inside, **fields)

    def convert(self, *things):
        ground = "".join(thing("grass", x, y) for y in range(2) for x in range(2))
        self.add("maps/a", header() + ground + "".join(things))
        self.source = load(self.root, names().material_words())
        self.world = Builder(self.source).build()
        write(self.world, self.output / "world")
        self.compare()
        return self.world.documents

    def compare(self):
        world = self.world
        self.compared = compare(
            self.output / "world",
            self.source,
            world.findings,
            world.left_out,
            world.talk_findings,
            world.scripts,
        ).talks

    def left(self, *kinds):
        return [
            (item.kind, item.place, item.reason)
            for item in self.world.talk_findings
            if not kinds or item.kind in kinds
        ]


class WorldDialogueTests(SmallWorld):
    def talk(self, *body, inside=(), **fields):
        """Convert one talk outside of any quest, and return its fields."""

        self.add("maps/interfaces/isle/mel.xml", interfaces("".join(body)))
        script = "/interfaces/isle/mel.xml"
        documents = self.convert(self.speaker(script, *inside, **fields))
        return documents["defs/dialogue/isle.mel.jsonc"]["fields"]

    def steps(self, *content, inside=()):
        found = self.talk(interface(dialog("hello", *content)), inside=inside)
        return found["topics"][0]["steps"]

    def lost_stick(self):
        self.add("maps" + QUEST, interfaces(LOST_STICK))
        stick = thing("stick", name="Mel's stick")
        part = thing("quest_box", 0, 0, stick, name="get_stick", sub_type=2)
        box = thing("quest_box", 0, 0, part, name="lost_stick")
        coin = thing("coin", nrof=10)
        mel = self.speaker(QUEST, coin, name="Old Mel")
        return self.convert(mel, thing("old_woman", 1, 0, box))

    def test_a_quest_and_its_talk_become_definitions(self):
        documents = self.lost_stick()
        quest = documents["defs/quest/lost_stick.jsonc"]["fields"]
        needs = {"item": "stick", "named": "Mel's stick", "count": 1}
        part = {"id": "get_stick", "name": "The Stick", "text": "Find it.", "needs_item": needs}
        self.assertEqual(quest, {"name": "The Lost Stick", "parts": [part]})

        talk = documents["defs/dialogue/quests.lost_stick.old_mel.jsonc"]["fields"]
        self.assertEqual(talk["quest"], "lost_stick")
        about = {"quest": "lost_stick", "part": "get_stick"}
        self.assertEqual(
            talk["openings"][:2],
            [
                {"if": [{"check": "quest_completed", "quest": "lost_stick"}], "talk": "completed"},
                {
                    "if": [{"check": "part_begun", **about, "not": True}],
                    "talk": "need_start_get_stick",
                },
            ],
        )
        topics = {(topic["talk"], topic["id"]): topic["steps"] for topic in talk["topics"]}
        self.assertEqual(
            topics["completed", "hello"], [{"say": "Thank you again, {player}!"}]
        )
        self.assertEqual(
            topics["need_start_get_stick", "hello"],
            [
                {"say": "{speaker} sighs.", "color": "yellow"},
                {"answer": "I'll look for it.", "leads_to": "sure"},
                {"answer": "Goodbye."},
            ],
        )
        self.assertEqual(
            topics["need_start_get_stick", "sure"],
            [{"say": "Good."}, {"do": "start_part", **about}],
        )
        self.assertEqual(
            topics["need_finish_get_stick", "hello"],
            [{"say": "Still {missing} to go?", **about}],
        )
        self.assertEqual(
            topics["need_complete_get_stick", "here"],
            [
                {"say": "Oh, thank you!"},
                {"do": "give", "item": "coin", "count": 10},
                {"do": "complete_part", **about},
            ],
        )
        self.assertEqual(self.left(), [])
        self.assertEqual((self.compared.unused, self.compared.broken), ((), ()))

    def test_the_character_names_its_dialogue(self):
        documents = self.lost_stick()
        objects = next(
            item["objects"] for path, item in documents.items() if "/layers/" in path
        )
        event = next(item for item in objects if "inventory" in item)["inventory"][0]
        self.assertEqual(
            event["fields"], {"event": {"dialogue": "quests.lost_stick.old_mel"}}
        )

    def test_a_command_prints_a_talk_and_its_quest(self):
        self.lost_stick()
        lines = show.find(self.output, "Old Mel")
        for line in (
            "Quest lost_stick: The Lost Stick",
            "      needs 1 stick named “Mel's stick”",
            "  2. need_start_get_stick: not part_begun get_stick",
            "      > I'll look for it.  -> sure",
            "      > Goodbye.  -> the talk ends",
            "      * give coin count 10",
        ):
            self.assertIn(line, lines)
        self.assertEqual(show.find(self.output, "nobody"), [])

    def test_blocks_become_cases(self):
        steps = self.steps(
            '<and><check faction_friend="guards"/><ncheck><object arch="stick"/></ncheck>'
            "<message>One</message></and>",
            '<and><or><check gender="male"/><check region_map="isle"/></or>'
            "<message>Two</message></and>",
            "<and><message>Three</message></and>",
            "<message>Four</message>",
        )
        self.assertEqual(
            steps,
            [
                {
                    "choose": [
                        {
                            "if": [
                                {"check": "friend_of", "faction": "guards"},
                                {"check": "carries", "item": "stick", "not": True},
                            ],
                            "steps": [{"say": "One"}],
                        },
                        {
                            "if": [{"check": "gender", "gender": "male"}],
                            "steps": [{"say": "Two"}],
                        },
                        {
                            "if": [{"check": "has_region_map", "region": "isle"}],
                            "steps": [{"say": "Two"}],
                        },
                        {"steps": [{"say": "Three"}]},
                    ]
                },
                {"say": "Four"},
            ],
        )

    def test_every_effect_has_a_name(self):
        steps = self.steps(
            '<object arch="coin" nrof="3"/>',
            '<object arch="spell_create_food" message="Shines."/>',
            '<object arch="stick" name="Mel\'s stick"/>',
            '<action region_map="isle"/><action enemy="player"/>',
            '<action cast="create food"/><action teleport="/a 1 0 savebed"/>',
            '<notification action="/help basics" delay="90000" message="Look!" shortcut="X"/>',
            "<say>Hey!</say><close/><message>Gone.</message>",
            inside=[
                thing("spell_create_food"),
                thing("stick", name="Mel's stick", no_drop=1, value=5),
            ],
        )
        without = {item["kind"]: item["places"] for item in self.world.items.without_group}
        self.assertIn("in a talk: stick", without["money"])
        plane = steps[6].pop("plane")
        self.assertIn(f"planes/{plane}/plane.jsonc", self.world.documents)
        self.assertEqual(
            steps,
            [
                {"do": "give", "item": "coin", "count": 3},
                {"do": "teach", "spell": "spell_create_food", "text": "Shines."},
                {
                    "do": "give",
                    "item": "stick",
                    "count": 1,
                    "fields": {"name": "Mel's stick", "price": 5},
                },
                {"do": "give_region_map", "region": "isle"},
                {"do": "attack_player"},
                {"do": "cast", "spell": "spell_create_food"},
                {"do": "send_to", "layer": 0, "x": 1, "y": 0, "sets_safe_place": True},
                {"do": "hint", "text": "Look!", "help": "basics", "seconds": 90},
                {"do": "say_aloud", "text": "Hey!"},
                {"do": "close"},
                {"tell": "Gone."},
            ],
        )

    def test_states_inherit_and_the_first_that_holds_counts(self):
        talk = self.talk(
            interface(
                dialog("hello", "<message>Hi.</message>", '<inherit name="::menu"/>'),
                dialog("::menu", '<response destination="hello" message="Again"/>'),
            ),
            interface(
                '<and><check options="house"/></and>',
                dialog("::menu", '<response action="close" message="Bye"/>'),
                attributes='state="house" inherit="interface"',
            ),
        )
        self.assertEqual(
            talk["openings"],
            [
                {"if": [{"check": "event_option", "option": "house"}], "talk": "house"},
                {"talk": "usual"},
            ],
        )
        steps = {topic["talk"]: topic["steps"] for topic in talk["topics"]}
        self.assertEqual(steps["usual"][1], {"answer": "Again", "leads_to": "hello"})
        self.assertEqual(steps["house"], [{"say": "Hi."}, {"answer": "Bye"}])

    def test_what_does_not_fit_yet_is_listed(self):
        talk = self.talk(
            interface(
                dialog("hello", '<message>Hi.</message><inherit name="::goods"/>'),
                dialog("::buyitem", "<message>Good choice.</message>"),
                dialog("secret", "<message>Psst.</message>"),
                '<dialog name="fairy" regex="(fairy|\\(9\\))"><message>Me!</message></dialog>',
                dialog("odd", '<action>x = 1</action><message>Odd.</message>'),
                attributes='inherit="Merchant.Seller"',
            )
        )
        self.assertEqual(talk["openings"], [{"talk": "usual"}])
        topics = {topic["id"]: topic for topic in talk["topics"]}
        self.assertEqual(topics["hello"]["steps"][0], {"say": "Hi."})
        self.assertEqual(topics["hello"]["steps"][-1], {"do": "open_trade"})
        self.assertEqual(topics["fairy"]["typed"], ["fairy", "(9)"])
        self.assertTrue(topics["odd"]["is_incomplete"])
        kinds = [(kind, place.split(" / ")[-1]) for kind, place, _ in self.left()]
        self.assertEqual(
            sorted(kinds),
            [
                ("left out: the trade window asks it", "::buyitem"),
                ("waits for step 4: Python code", "odd"),
                ("waits for step 4: a typed word", "fairy"),
                ("waits for step 4: a typed word", "odd"),
                ("waits for step 4: a typed word", "secret"),
            ],
        )

    def test_broken_references_are_listed(self):
        self.talk(
            interface(
                dialog(
                    "hello",
                    "<message>Hi.</message>",
                    '<object arch="gone" nrof="1"/><object arch="stick"/>',
                    '<action region_map="gone"/><action trigger="gone"/>',
                    '<action cast="gone"/><action teleport="/gone 1 1"/>',
                    '<notification action="/help gone" delay="1000" message="Look!"'
                    ' shortcut="X"/>',
                    '<and><check faction_friend="gone"/><message>Friend.</message></and>',
                    '<response destination="gone" message="Where?"/>',
                )
            )
        )
        self.assertEqual(
            sorted(kind for kind, _, _ in self.left()),
            [
                "broken: an answer leads nowhere",
                "broken: no such faction",
                "broken: no such help",
                "broken: no such item",
                "broken: no such place",
                "broken: no such region",
                "broken: no such spell",
                "broken: not one beacon",
                "broken: the speaker does not carry it",
                "left out: nothing uses it",
            ],
        )

    def test_quests_and_the_world_have_to_fit(self):
        self.add("maps" + QUEST, interfaces(LOST_STICK))
        box = thing(
            "quest_box", 0, 0, thing("quest_box", name="other", sub_type=1), name="lost_stick"
        )
        self.convert(
            self.speaker("/interfaces/gone.xml"),
            self.speaker(QUEST, thing("coin"), name="Old Mel"),
            thing("old_woman", 1, 0, box),
        )
        self.assertEqual(
            [kind for kind, _, _ in self.left()],
            [
                "broken: no such quest or part",
                "broken: no such talk",
                "waits for a trigger: only a script can give it",
            ],
        )

    def test_items_that_can_be_lost_are_listed(self):
        lost = "a quest item from a talk can be lost"
        self.steps('<object arch="stick"/>', inside=[thing("stick")])
        self.assertEqual(self.left(lost), [])  # It can be had again.

        body = interface(
            dialog("hello", '<object arch="stick"/><action start="p"/>'), attributes='npc="Mel"'
        )
        quest = f'<quest name="Q"><part uid="p"><info>I</info>{body}</part></quest>'
        self.add("maps/interfaces/quests/q/quest.xml", interfaces(quest))
        script = "/interfaces/quests/q/quest.xml"
        self.convert(self.speaker(script, thing("stick"), name="Mel"))
        self.assertEqual(
            [reason for _, _, reason in self.left(lost)],
            ["walking stick: it is marked as a quest item, and it is left behind if dropped"],
        )

        spare = body.replace("</interface>", dialog("lost", '<object arch="stick"/>') + "</interface>")
        self.add("maps/interfaces/quests/q/quest.xml", interfaces(quest.replace(body, spare)))
        self.convert(self.speaker(script, thing("stick"), name="Mel"))
        self.assertEqual(self.left(lost), [])  # Mel has another one.

        shop = '<interface inherit="Merchant.Seller"/>'
        self.add("maps/interfaces/quests/q/quest.xml", interfaces(quest))
        self.add("maps/interfaces/shop.xml", interfaces(shop))
        event = thing("say_event", 0, 0, thing("stick"), race="/interfaces/shop.xml")
        mel = self.speaker(script, thing("stick"), name="Mel")
        self.convert(mel, thing("old_woman", 1, 1, event, name="Ann"))
        self.assertEqual(self.left(lost), [])  # Ann sells them.

    def test_the_comparison_notices_a_change(self):
        documents = self.lost_stick()
        path = self.output / "world/defs/dialogue/quests.lost_stick.old_mel.jsonc"
        good = path.read_text(encoding="utf-8")
        self.assertIn("defs/dialogue/quests.lost_stick.old_mel.jsonc", documents)
        for old, new in (
            ('"Good."', '"Bad."'),
            ('"leads_to": "sure"', '"leads_to": "hello"'),
            ('"count": 10', '"count": 11'),
            ('"do": "start_part"', '"do": "fail_part"'),
            ('"color": "yellow"', '"color": "red"'),
            (', "not": true', ""),
            ('"quest": "lost_stick", "part"', '"quest": "other", "part"'),
            ('"steps": [', '"is_incomplete": true, "steps": ['),
            ('"talk": "completed"\n', '"talk": "need_start_get_stick"\n'),
        ):
            with self.subTest(old):
                self.assertIn(old, good)
                path.write_text(good.replace(old, new, 1), encoding="utf-8")
                with self.assertRaises(ConversionError):
                    self.compare()
        path.write_text(good, encoding="utf-8")
        quest = self.output / "world/defs/quest/lost_stick.jsonc"
        text = quest.read_text(encoding="utf-8")
        quest.write_text(text.replace("Find it.", "Lose it."), encoding="utf-8")
        with self.assertRaisesRegex(ConversionError, "quest lost_stick differs"):
            self.compare()

    def test_the_comparison_notices_another_dialogue(self):
        self.lost_stick()
        for path in (self.output / "world").glob("planes/*/layers/*/*.jsonc"):
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace("lost_stick.old_mel", "lost_stick.other"))
        with self.assertRaisesRegex(ConversionError, "became another dialogue"):
            self.compare()

    def test_a_text_cannot_get_lost(self):
        self.talk(
            interface(
                dialog("hello", "<message>Hi.</message>"),
                dialog("b", "<message>B.</message>"),
            )
        )
        path = self.output / "world/defs/dialogue/isle.mel.jsonc"
        item = json.loads(path.read_text(encoding="utf-8"))
        item["fields"]["topics"].pop()
        path.write_text(json.dumps(item), encoding="utf-8")
        with self.assertRaisesRegex(ConversionError, "a text is lost: B."):
            self.compare()

    def test_the_comparison_notices_services_words_and_other_speakers(self):
        sam = interface(dialog("who", "<say>I</say>"))
        self.add("maps/interfaces/isle/sam.xml", interfaces(sam))
        self.talk(
            interface(
                dialog("hello", '<response npc="Sam" destination="who" message="Who?"/>'),
                '<dialog name="fairy" regex="fairy|elf"><message>Me!</message></dialog>',
                attributes='inherit="Guard.GuardStop"',
            )
        )
        path = self.output / "world/defs/dialogue/isle.mel.jsonc"
        good = path.read_text(encoding="utf-8")
        for old, new in (
            ('"service": "guard_who_stops"', '"service": "bounty_eraser"'),
            (',\n        "service": "guard_who_stops"', ""),
            ('"with": "isle.sam"', '"with": "isle.mel"'),
            ('"leads_to": "who"', '"leads_to": "hello"'),
            ('"elf"', '"dwarf"'),
        ):
            with self.subTest(old):
                self.assertIn(old, good)
                path.write_text(good.replace(old, new, 1), encoding="utf-8")
                with self.assertRaises(ConversionError):
                    self.compare()

    def test_a_quest_that_begins_again(self):
        text = LOST_STICK.replace("Lost Stick\">", 'Lost Stick" repeat="1" repeat_delay="60">')
        text = text.replace('name="Mel\'s stick"/>', 'name="Mel\'s stick" keep="1"/>')
        self.add("maps" + QUEST, interfaces(text))
        documents = self.convert(self.speaker(QUEST, thing("coin", nrof=10), name="Old Mel"))
        quest = documents["defs/quest/lost_stick.jsonc"]["fields"]
        self.assertEqual((quest["can_be_repeated"], quest["repeat_after_seconds"]), (True, 60))
        self.assertTrue(quest["parts"][0]["needs_item"]["is_kept"])

    def test_unclear_talks_are_refused(self):
        hello = dialog("hello", "<message>Hi.</message>")
        for body, message in (
            (interface(hello, hello), "a second topic hello"),
            (interface(hello, attributes='inherit="gone"'), "no state gone"),
            (interface(hello, attributes='inherit="Gone.Gone"'), "unknown service"),
            (interface(hello, attributes='speed="1"'), "unknown in <interface>: speed"),
            (interface(dialog("hello", "<shout/>")), "unknown: <shout>"),
            (interface(dialog("Hello", "")), "capitals"),
            (interface(dialog("hello", "<message>{self.x}</message>")), "a name in it"),
            (interface(dialog("hello", "<message> </message>")), "an empty text"),
            (interface(dialog("hello", '<action dance="1"/>')), "an unknown action"),
            (interface(dialog("hello", '<action start="p"/>')), "no part p"),
            (interface(dialog("hello", '<response message="A"/>')), "an unclear answer"),
            (
                interface(dialog("hello", '<and><check level="3"/><message>A</message></and>')),
                "an unknown condition: level 3",
            ),
            (interface(dialog("hello", '<inherit name="::gone"/>')), "no topic ::gone"),
            (interface(dialog("hello", "<inherit/>")), "contains itself"),
            (
                interface(
                    dialog(
                        "hello",
                        '<and><check gender="male"/>'
                        "<choice><message>A</message><message>B</message></choice></and>",
                    )
                ),
                "a random text in a case",
            ),
            (interface('<dialog name="a" regex="a.*"/>'), "unclear words"),
            (
                interface(
                    dialog(
                        "hello",
                        '<object arch="coin" nrof="1"/>',
                        '<and><check><object arch="coin"/></check><message>A</message></and>',
                    )
                ),
                "depends on what the topic did before",
            ),
            (
                interface(
                    dialog(
                        "hello",
                        '<and><check><object arch="gone"/></check><message>A</message></and>',
                    )
                ),
                "no such item: gone",
            ),
            (interface(dialog("hello", '<object arch="coin" nrof="many"/>')), "not a number"),
            (interface(dialog("hello", '<response action="close"/>')), "has no message"),
            (interface(dialog("hello", f"<message>{'long ' * 900}</message>")), "too much"),
            ("<p/>", "unknown in <interfaces>: p"),
        ):
            with self.subTest(message), self.assertRaisesRegex(ConversionError, message):
                self.talk(body)


if __name__ == "__main__":
    unittest.main()
