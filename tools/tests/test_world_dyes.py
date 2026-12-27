from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import unittest
from unittest import mock

from tools.tests.test_world_conversion import thing
from tools.tests.test_world_dialogue import SmallWorld
from tools.world_conversion import ConversionError, dialogue, dye_world, dyes, newcomers, trade
from tools.world_conversion.dyes import DYE, METAL, Dyes, numbers, pot_of


COLOURS = {
    "dyes": dict.fromkeys([*dyes.by_hand()["ordinary"], *dyes.by_hand()["special"]], "#000000"),
    "metals": {"steel": "#8996ac", "gold": "#d19a35"},
    "stones": {"ruby": "#d8283a"},
}
FIGURES = {
    "man": {"axe": ["metal", "metal", "leather"], "vest": ["cloth"], "belt": ["metal"]},
    "woman": {"axe": ["metal", "metal", "leather"], "vest": ["cloth"], "belt": ["leather"]},
}
BODIES = {body: {"dress": [["vest", 0], ["belt", 1]]} for body in FIGURES}
ROOT = Path(__file__).resolve().parents[2]


def read(**items):
    looks = {"colours": COLOURS, "bodies": BODIES, "items": items}
    return Dyes(looks, FIGURES)


def offer(item, price, gives=1, **costs):
    made = {"id": item, "item": item, "price": price}
    if costs:
        made["costs"] = [{"item": name, "count": count} for name, count in costs.items()]
    return {**made, "gives": gives} if gives != 1 else made


class TakesTests(unittest.TestCase):
    def test_equal_colours_share_a_number(self):
        self.assertEqual(numbers([["axe", "steel", "gold", "steel"], ["vest", "gold"]]), [1, 2, 1, 2])
        self.assertEqual(numbers([]), [])

    def test_metal_in_the_colour_of_metal_takes_no_dye(self):
        for look, takes in (
            ([["axe", "steel", "ruby", "walnut"]], [METAL, METAL, DYE]),
            # Painted metal, and leather that looks like metal.
            ([["axe", "madder", "steel", "gold"]], [DYE, METAL, DYE]),
            # One number for metal and leather.
            ([["axe", "madder", "steel", "steel"]], [DYE, METAL]),
            # The belt is metal on one of the bodies only.
            ([["dress", "steel", "gold"]], [DYE, METAL]),
            ([], []),
        ):
            with self.subTest(look):
                self.assertEqual(read(thing=look).takes["thing"], takes)

    def test_the_list_by_hand_has_to_change_something(self):
        look = {"thing": [["axe", "madder", "steel", "gold"]]}
        for number, what, is_good in (
            ("1", METAL, True), ("2", DYE, True), ("1", DYE, False), ("4", DYE, False), ("1", "ink", False)
        ):
            changed = {"takes": {"thing": {number: what}, "gone": {"1": METAL}}}
            with self.subTest([number, what]), mock.patch.dict(dyes.by_hand(), changed):
                if is_good:
                    self.assertEqual(read(**look).takes["thing"][int(number) - 1], what)
                else:
                    with self.assertRaisesRegex(ConversionError, f"number {number} of thing"):
                        read(**look)

    def test_a_piece_that_no_body_has_is_refused(self):
        for look in ([["hat", "madder"]], [["axe", "madder"]]):
            with self.subTest(look), self.assertRaisesRegex(ConversionError, "no such piece"):
                read(thing=look)

    def test_every_dye_is_ordinary_or_special(self):
        with mock.patch.dict(dyes.by_hand(), {"special": ["raven"]}):
            with self.assertRaisesRegex(ConversionError, "either ordinary or special"):
                read()
        with mock.patch.dict(dyes.by_hand()["ordinary"], {"sand": {"price": 0, "costs": {"dye_raven": 1}}}):
            with self.assertRaisesRegex(ConversionError, "sand is made of"):
                read()
        with mock.patch.dict(dyes.by_hand(), {"texts": {"sand": "Light brown dye."}}):
            with self.assertRaisesRegex(ConversionError, "not every dye has a text"):
                read()


class ProfitTests(unittest.TestCase):
    def check(self, *rows, found=()):
        trade.refuse_profit([("me", one, Fraction(pays)) for one, pays in rows], found)

    def test_what_an_item_costs_counts_over_several_steps(self):
        steps = (offer("a", 6), 0), (offer("b", 1, a=2), 0), (offer("c", 3, gives=4, b=1), 0)
        # c comes to (3 + 1 + 2 * 6) / 4 = 4.
        self.check(*steps, (offer("c", 9), 4))
        with self.assertRaisesRegex(ConversionError, "c comes to 4 for one piece, but somebody pays 5"):
            self.check(*steps[:2], (steps[2][0], 5))

    def test_the_order_of_the_offers_does_not_matter(self):
        rows = [(offer("c", 0, b=1), 5), (offer("b", 0, a=1), 0), (offer("a", 4), 0)]
        for order in (rows, rows[::-1]):
            with self.assertRaisesRegex(ConversionError, "c comes to 4"):
                self.check(*order)

    def test_what_can_be_found_is_free(self):
        rows = (offer("a", 5), 0), (offer("b", 1, a=1), 2)
        self.check(*rows)
        with self.assertRaisesRegex(ConversionError, "b comes to 1 "):
            self.check(*rows, found={"a"})
        # Nobody offers what creatures leave.
        with self.assertRaisesRegex(ConversionError, "b comes to 1 "):
            self.check(rows[1])
        # Somebody who finds a lamp and sells it is no loop.
        self.check((offer("lamp", 5), 1), found={"lamp"})

    def test_beginners_pay_nothing(self):
        with self.assertRaisesRegex(ConversionError, "a comes to 0"):
            self.check(({**offer("a", 5), "free_up_to_player_level": 5}, 1))

    def test_offers_that_need_each_other(self):
        # Two for one and back, also if nobody buys either.
        with self.assertRaisesRegex(ConversionError, "more and more"):
            self.check((offer("a", 9), 0), (offer("b", 0, gives=2, a=1), 0), (offer("a", 0, b=1), 0))
        self.check((offer("a", 9), 9), (offer("b", 0, a=1), 9), (offer("a", 0, b=1), 9))

    def test_offers_that_only_need_a_first_one(self):
        # It could come from a chest. One for one is fine, and two for one is not.
        self.check((offer("a", 0, b=1), 9), (offer("b", 0, a=1), 9))
        for rows in (
            [(offer("a", 0, gives=2, a=1), 9)],
            [(offer("a", 0, b=1), 9), (offer("b", 0, gives=2, a=1), 9)],
            # Nobody buys the first, but what is made of it.
            [(offer("a", 0, gives=2, a=1), 0), (offer("b", 1, a=1), 9)],
        ):
            with self.subTest(rows), self.assertRaisesRegex(ConversionError, "more and more|b comes to 1 "):
                self.check(*rows)


class SpecialPotTests(unittest.TestCase):
    def documents(self, **more):
        found = {
            "defs/trade/mel.jsonc": {"offers": [{"id": "sack", "item": "sack", "price": 1}],
                                     "random_offers": [{"list": "goods"}]},
            "defs/treasure_list/goods.jsonc": {"entries": [{"list": "inner", "then": [{"item": "gem"}]}]},
            "defs/treasure_list/inner.jsonc": {"entries": [{"item": "gem"}, {"list": "goods"}]},
            "defs/treasure_list/chests.jsonc": {"entries": [{"item": pot_of("raven")}]},
            "defs/proto/sack.jsonc": {},
            "defs/proto/gem.jsonc": {},
            **more,
        }
        return {path: {"id": path[5:-6].partition("/")[2], "fields": fields} for path, fields in found.items()}

    def test_no_trader_has_one(self):
        dyes.refuse_special_pots(self.documents(), ["raven"])

    def test_every_way_to_one_is_found(self):
        raven = {"item": pot_of("raven")}
        for path, fields, way in (
            ("trade/mel", {"offers": [{"id": "x", "price": 1, **raven}]}, "mel, dye_raven"),
            ("treasure_list/goods", {"entries": [raven]}, "mel, goods, dye_raven"),
            ("treasure_list/inner", {"entries": [{"list": "x", "otherwise": [{"list": "chests"}]}]},
             "mel, goods, inner, chests, dye_raven"),
            ("proto/sack", {"carries": [{"proto": pot_of("raven")}]}, "mel, sack, dye_raven"),
            ("proto/gem", {"base": "sack", "loot": "chests"}, "mel, goods, gem, chests, dye_raven"),
        ):
            with self.subTest(way), self.assertRaisesRegex(ConversionError, f"to one: {way}$"):
                dyes.refuse_special_pots(self.documents(**{f"defs/{path}.jsonc": fields}), ["raven"])

    def test_somebody_may_ask_for_one(self):
        raven = pot_of("raven")
        fields = {"offers": [offer("gem", 1, **{raven: 1})], "buys_items": [{"item": raven, "price": 1}]}
        dyes.refuse_special_pots(self.documents(**{"defs/trade/mel.jsonc": fields}), ["raven"])


class WorldDyesTests(SmallWorld):
    def test_pots_and_what_they_are_made_from_are_new_items(self):
        documents = self.convert()
        pot = documents["defs/proto/dye_madder.jsonc"]["fields"]
        self.assertEqual(
            {name: pot[name] for name in ("name", "image", "dyes_with", "price", "group", "is_identified")},
            {"name": "pot of madder dye", "image": "dye_pot_madder", "dyes_with": "madder",
             "price": 20, "group": "materials", "is_identified": True},
        )
        self.assertEqual(
            pot["text"], "Red dye. It colours one part of something made of cloth, leather or wood."
        )
        self.assertEqual(documents["defs/proto/dye_raven.jsonc"]["fields"]["price"], 200)
        self.assertEqual(documents["defs/proto/chalk_piece.jsonc"]["fields"]["price"], 0)
        self.assertIn("dye_raven", self.world.items.groups["materials"])

        path = self.output / "world/defs/proto/dye_madder.jsonc"
        good = path.read_text(encoding="utf-8")
        for old, new in (('"dyes_with": "madder"', '"dyes_with": "raven"'), ('"price": 20', '"price": 2')):
            path.write_text(good.replace(old, new), encoding="utf-8")
            with self.assertRaisesRegex(ConversionError, "new item dye_madder differs"):
                self.compare()

    def test_classic_may_not_have_the_same_item(self):
        self.add("arch/new.arc", "Object dye_madder\nend\n")
        with self.assertRaisesRegex(ConversionError, "Classic has one as well"):
            self.convert()

    def test_what_a_dyer_makes_may_not_give_a_profit(self):
        madder = {**dyes.by_hand()["ordinary"]["madder"], "price": 3}
        wants_all = {"groups": ["materials"], "percent": 20}
        with mock.patch.dict(dyes.by_hand()["ordinary"], {"madder": madder}):
            self.convert()  # Nobody buys here.
            with mock.patch.object(trade.table(), "bartenders_buy", wants_all):
                event = thing("event_obj", sub_type=6, race="/python/generic/bartender.py")
                self.add("arch/event.arc", "Object event_obj\ntype 118\nend\n")
                self.add("maps/python/generic/bartender.py", "")
                with self.assertRaisesRegex(ConversionError, "make.dye_madder comes to 3 .* pays 4"):
                    self.convert(thing("old_woman", 0, 0, event))


class RealTableTests(unittest.TestCase):
    def test_what_the_design_says(self):
        looks = json.loads((ROOT / "figures/looks.json").read_text(encoding="utf-8"))
        found = Dyes(looks, dyes.read_figures(ROOT))
        self.assertEqual((len(found.ordinary), len(found.special)), (14, 8))
        offers = {one["id"]: one for one in found.offers()}
        self.assertEqual(
            offers["make.dye_teal"],
            {"id": "make.dye_teal", "item": "dye_teal", "price": 0, "gives": 2,
             "costs": [{"item": "dye_woad", "count": 1}, {"item": "dye_forest", "count": 1}]},
        )
        self.assertNotIn("gives", offers["make.dye_madder"])
        self.assertEqual(offers["dye_teal"]["price"], 20)
        self.assertEqual(found.takes["cloak_leather"], [DYE, DYE, METAL])
        self.assertEqual(found.takes["amulet_mithril"], [METAL])

    def test_the_small_world_has_all_that_dyeing_needs(self):
        documents = dye_world.build(ROOT).documents
        offers = documents["defs/trade/dyer.jsonc"]["fields"]["offers"]
        self.assertEqual(offers[-1]["service"]["kind"], "wash")
        (talk,) = (item for path, item in documents.items() if "/dialogue/" in path)
        self.assertIn({"do": "open_trade"}, talk["fields"]["topics"][0]["steps"])
        lies = Counter(
            item["proto"]
            for path, document in documents.items()
            if "/layers/" in path
            for item in document["objects"]
        )
        for offer in offers:
            for cost in offer.get("costs", ()):
                # Two pots are mixed, and pots are made.
                self.assertTrue(cost["item"].startswith("dye_") or lies[cost["item"]] >= 2 * cost["count"])
        for dye in dyes.by_hand()["special"]:
            self.assertEqual(lies[pot_of(dye)], 1)
        self.assertEqual(lies["cloak"], 3)


class NewcomersTests(unittest.TestCase):
    """The dyer of Brynknot and the plants, on an empty meadow."""

    def setUp(self):
        looks = json.loads((ROOT / "figures/looks.json").read_text(encoding="utf-8"))
        self.dyes = Dyes(looks, dyes.read_figures(ROOT))
        self.known = newcomers.by_hand()
        self.maps = ["shattered_islands/world_0_0"]
        ground = {"palette": {"!": "grass"}, "rows": ["!" * 32] * 32}
        places = [thing["at"] for thing in self.known["things"]]
        places += [at for found in self.known["plants"].values() for at in found]
        self.documents = {
            "defs/proto/grass.jsonc": {"fields": {"terrain": ["ground"]}},
            "defs/proto/sea.jsonc": {"fields": {"terrain": ["water"]}},
            "defs/proto/tree.jsonc": {"fields": {"blocks_movement": True}},
            "defs/proto/oak.jsonc": {"fields": {"base": "tree"}},
            "defs/proto/door.jsonc": {"fields": {"kind": "door"}},
            "defs/proto/spawn_point.jsonc": {"fields": {"kind": "spawn_point"}},
        }
        for x, y in places:
            path = f"planes/overworld/layers/0/{x // 32}_{y // 32}.jsonc"
            self.documents[path] = {"terrain": {"floor": ground}, "objects": []}
        inside = [thing["at"] for thing in self.known["things"] if thing.get("is_inside")]
        # All of it is in one house.
        ((x, y),) = {(x // 32, y // 32) for x, y in inside}
        self.house = f"planes/overworld/layers/1/{x}_{y}.jsonc"
        self.documents[self.house] = {
            "terrain": {}, "objects": [{"at": [x % 32, y % 32], "proto": "tree"} for x, y in inside]
        }
        self.hide_pots()

    def hide_pots(self):
        """Add what gets a special pot: a creature, the chests and the quest."""

        hidden = self.known["special_dyes"]
        self.quest = hidden["quest"]
        self.talk = f"defs/dialogue/{self.quest['dialogue']}.jsonc"
        part = {name: self.quest[name] for name in ("quest", "part")}
        self.documents |= {
            f"defs/proto/{name}.jsonc": {"fields": fields}
            for name, fields in self.dyes.definitions().items()
        }
        self.documents |= {
            "defs/proto/chest.jsonc": {"fields": {"kind": "container"}},
            "defs/treasure_list/mob_rat.jsonc": {"fields": {"entries": [{"item": "tail"}]}},
            "defs/treasure_list/chest_items.jsonc": {"fields": {"entries": [{"item": "sword"}]}},
            "defs/treasure_list/random_food.jsonc": {"fields": {"entries": [{"item": "bread"}]}},
            self.talk: {"fields": {"topics": [
                {"id": "hello", "steps": [{"say": "Find it."}, {"do": "start_part", **part}]},
                {"id": "hereis", "steps": [
                    {"say": "Thank you."},
                    {"do": "give", "item": "silvercoin", "count": 10},
                    {"do": "complete_part", **part},
                ]},
            ]}},
        }
        albar = self.known["weather_scrolls"]["quest"]
        self.documents[f"defs/dialogue/{albar['dialogue']}.jsonc"] = {"fields": {"topics": [
            {"id": "herego", "steps": [
                {"do": "give", "item": "silvercoin", "count": 70},
                {"do": "complete_part", "quest": albar["quest"], "part": albar["part"]},
            ]},
        ]}}
        self.chests = {}
        for plane, layer, x, y, _ in hidden["chests"]["at"]:
            path = f"planes/{plane}/layers/{layer}/{x // 32}_{y // 32}.jsonc"
            self.chests[path] = {"at": [x % 32, y % 32], "proto": "chest"}
            self.documents[path] = {"terrain": {}, "objects": [self.chests[path]]}

    def event_of(self, name):
        """Return what starts the talk of somebody new."""

        (person,) = (
            thing["inventory"][0]
            for thing in self.known["things"]
            if thing["proto"] == "spawn_point" and thing["inventory"][0]["fields"]["name"] == name
        )
        return person["inventory"][0]["fields"]["event"]

    def add(self):
        return newcomers.add(self.documents, self.dyes, self.maps)

    def test_everything_lies_where_the_table_says(self):
        before = json.dumps(self.documents)
        added = self.add()
        self.assertEqual(json.dumps(self.documents), before)
        lies = [
            (*(32 * chunk + tile for chunk, tile in zip(map(int, path[:-6].rpartition("/")[2].split("_")), item["at"])), item["proto"])
            for path, document in added.documents.items()
            if "/layers/" in path and path not in self.chests
            for item in document["objects"]
        ]
        wanted = [(*thing["at"], thing["proto"]) for thing in self.known["things"]]
        wanted += [(*at, name) for name, found in self.known["plants"].items() for at in found]
        self.assertEqual(sorted(lies), sorted(wanted))
        self.assertEqual(added.report["plants"], dict.fromkeys(self.dyes.table["ingredients"], 40))

    def test_the_dyer_offers_everything_and_answers_lead_somewhere(self):
        documents = self.add().documents
        offers = documents["defs/trade/tamsin_reed.jsonc"]["fields"]["offers"]
        self.assertEqual(len(offers), 2 * len(self.dyes.ordinary) + 1)
        event = self.event_of("Tamsin Reed")
        self.assertIn(f"defs/trade/{event['trade']}.jsonc", documents)
        topics = documents[f"defs/dialogue/{event['dialogue']}.jsonc"]["fields"]["topics"]
        steps = {topic["id"]: topic["steps"] for topic in topics}
        led_to = {step["leads_to"] for found in steps.values() for step in found if "answer" in step}
        self.assertEqual({"hello", *led_to}, steps.keys())
        self.assertEqual([name for name, found in steps.items() if {"do": "open_trade"} in found], ["dyes"])

    def test_the_tailor_sells_warm_clothes_in_a_house(self):
        documents = self.add().documents
        clothes = self.known["tailor"]["clothes"]
        offers = documents["defs/trade/hilda_woolcott.jsonc"]["fields"]["offers"]
        self.assertEqual({offer["item"]: offer["price"] for offer in offers}, {name: item["price"] for name, item in clothes.items()})
        self.assertEqual(sum(offer["price"] for offer in offers), 150)  # As the owner chose.
        for name, item in clothes.items():
            self.assertEqual(documents[f"defs/proto/{name}.jsonc"]["fields"], item)
        event = self.event_of("Hilda Woolcott")
        self.assertIn(f"defs/trade/{event['trade']}.jsonc", documents)
        self.assertIn(f"defs/dialogue/{event['dialogue']}.jsonc", documents)
        self.assertNotIn("is_inside", json.dumps(documents))
        self.documents[self.house]["objects"] = []
        with self.assertRaisesRegex(ConversionError, "it has no roof"):
            self.add()

    def test_nobody_pays_more_for_warm_clothes_than_they_cost(self):
        for fields in ({"buys": {"groups": ["clothing"], "percent": 101}}, {"buys_items": [{"item": "hat_wool", "price": 21}]}):
            self.documents["defs/trade/somebody.jsonc"] = {"type": "trade", "id": "somebody", "fields": fields}
            with self.subTest(fields), self.assertRaisesRegex(ConversionError, "a tailor: .* but somebody pays"):
                self.add()
        self.documents["defs/trade/somebody.jsonc"] = {"type": "trade", "id": "somebody", "fields": {"buys": {"groups": ["clothing"], "percent": 100}}}
        self.add()

    def test_nothing_lies_where_nobody_gets_to_it(self):
        x, y = self.known["plants"]["madder_flower"][0]
        chunk = self.documents[f"planes/overworld/layers/0/{x // 32}_{y // 32}.jsonc"]
        at = [x % 32, y % 32]
        for name, thing in (
            ("oak is in the way", {"proto": "oak"}),
            ("door is in the way", {"proto": "door"}),
            ("spawn_point is in the way", {"proto": "spawn_point"}),
            ("grass leads away", {"proto": "grass", "portal": {}}),
        ):
            chunk["objects"] = [{"at": at, **thing}]
            with self.subTest(name), self.assertRaisesRegex(ConversionError, f"{x},{y}: {name}"):
                self.add()
        chunk["objects"] = []
        chunk["terrain"] = {"floor": {"palette": {"!": "sea"}, "rows": ["!" * 32] * 32}}
        with self.assertRaisesRegex(ConversionError, "nobody can walk on sea"):
            self.add()
        chunk["terrain"] = {}
        with self.assertRaisesRegex(ConversionError, "there is no ground"):
            self.add()

    def test_the_ground_is_looked_up_at_the_right_tile(self):
        x, y = next(at for at in self.known["plants"]["madder_flower"] if at[0] % 32 != at[1] % 32)
        chunk = self.documents[f"planes/overworld/layers/0/{x // 32}_{y // 32}.jsonc"]
        rows = [["!"] * 32 for _ in range(32)]
        rows[y % 32][x % 32] = "#"
        chunk["terrain"] = {"floor": {"palette": {"!": "grass", "#": "sea"}, "rows": ["".join(row) for row in rows]}}
        with self.assertRaisesRegex(ConversionError, f"{x},{y}: nobody can walk on sea"):
            self.add()

    def test_nothing_lies_under_a_roof(self):
        x, y = self.known["plants"]["madder_flower"][0]
        above = f"planes/overworld/layers/1/{x // 32}_{y // 32}.jsonc"
        roof = {"at": [x % 32, y % 32], "proto": "tree"}
        self.documents[above] = {"terrain": {}, "objects": [{**roof, "at": [x % 32, (y + 1) % 32]}]}
        self.add()  # One beside it does no harm.
        for upper in (
            {"terrain": {}, "objects": [roof]},
            {"terrain": {"floor": {"palette": {"!": "grass"}, "rows": ["!" * 32] * 32}}, "objects": []},
        ):
            self.documents[above] = upper
            with self.assertRaisesRegex(ConversionError, "is under a roof or a floor"):
                self.add()

    def test_the_dyer_has_no_special_pot(self):
        offers = [{"id": "x", "item": dyes.pot_of(self.dyes.special[0]), "price": 1}]
        with mock.patch.object(newcomers, "dyer_offers", return_value=offers), self.assertRaisesRegex(ConversionError, "nobody may sell"):
            self.add()

    def test_mistakes_in_the_table_are_refused(self):
        plants = self.known["plants"]
        first = plants["madder_flower"][0]
        for changed, problem in (
            ({**plants, "weld_flower": [first]}, "taken twice"),
            ({**plants, "weld_flower": [[9999, 9999]]}, "nothing is at 9999,9999"),
            ({"madder_flower": [first]}, "other plants than in dyes.json"),
        ):
            with self.subTest(problem), mock.patch.dict(self.known, plants=changed):
                with self.assertRaisesRegex(ConversionError, problem):
                    self.add()
        self.documents["defs/trade/tamsin_reed.jsonc"] = {}
        with self.assertRaisesRegex(ConversionError, "Classic has defs/trade/tamsin_reed.jsonc as well"):
            self.add()

    def test_only_a_small_world_gets_nothing(self):
        self.assertEqual(newcomers.add(self.documents, self.dyes, ["a"]), ({}, {}))
        with self.assertRaisesRegex(ConversionError, "nothing is at"):
            newcomers.add({}, self.dyes, self.maps)

    def test_creatures_from_a_level_on_have_special_pots(self):
        documents = self.add().documents
        self.assertEqual(
            documents["defs/treasure_list/mob_rat.jsonc"]["fields"]["entries"],
            [
                {"item": "tail"},
                {"list": "special_dyes", "chance_one_in": 500},
                {"list": "weather_scrolls", "chance_one_in": 1000},
            ],
        )
        self.assertNotIn("defs/treasure_list/random_food.jsonc", documents)
        fields = documents["defs/treasure_list/special_dyes.jsonc"]["fields"]
        self.assertTrue(fields["picks_one"])
        self.assertEqual([entry["item"] for entry in fields["entries"]], list(map(pot_of, self.dyes.special)))
        for entry in fields["entries"]:
            self.assertEqual((entry["minimum_level"], entry["artifact_chance_percent"], entry["weight"]), (12, 0, 1))

    def test_a_list_inside_another_gives_no_second_chance(self):
        self.documents |= {
            "defs/treasure_list/mob_guard.jsonc": {"fields": {"entries": [
                {"item": "sword", "chance_percent": 5, "otherwise": [{"list": "mob_guard_common"}]},
            ]}},
            "defs/treasure_list/mob_guard_common.jsonc": {"fields": {"entries": [{"item": "coin"}]}},
        }
        documents = self.add().documents
        self.assertEqual(len(documents["defs/treasure_list/mob_guard.jsonc"]["fields"]["entries"]), 3)
        self.assertNotIn("defs/treasure_list/mob_guard_common.jsonc", documents)

    def test_a_few_chests_have_special_pots(self):
        documents = self.add().documents
        self.assertEqual(len(self.chests), 5)
        levels = []
        for path in self.chests:
            (chest,) = documents[path]["objects"]
            (treasure,) = chest["inventory"]
            levels.append(treasure["fields"]["treasure"]["chest_level"])
            self.assertEqual(treasure["fields"]["treasure"]["list"], "special_dyes_in_chests")
        self.assertEqual(levels, [21, 31, 45, 75, 90])
        # There are always coins to take. An empty chest would never be filled again.
        self.assertEqual(
            documents["defs/treasure_list/special_dyes_in_chests.jsonc"]["fields"]["entries"],
            [
                {"item": "coppercoin", "count_up_to": 10, "chance_percent": 100},
                {"list": "chest_items", "chance_percent": 100},
                {"list": "special_dyes", "chance_one_in": 20},
                {"list": "weather_scrolls", "chance_one_in": 40},
            ],
        )

    def test_the_quest_gives_a_pot_that_nobody_can_hand_on(self):
        steps = self.add().documents[self.talk]["fields"]["topics"][1]["steps"]
        self.assertEqual([step.get("do", "say") for step in steps], ["say", "give", "say", "give", "complete_part"])
        pot = steps[3]
        self.assertEqual((pot["item"], pot["count"]), ("dye_saffron", 1))
        self.assertEqual(
            pot["fields"],
            {
                "vanishes_when_dropped": True,
                "text": "Orange dye. It colours one part of something made of cloth, leather or wood."
                " This pot is gone if you drop it.",
            },
        )

    def test_mistakes_about_special_pots_are_refused(self):
        path, chest = next(iter(self.chests.items()))
        rat = "defs/treasure_list/mob_rat.jsonc"
        for name, document, problem in (
            (path, {"objects": []}, "0 chests are at"),
            (path, {"objects": [chest, chest]}, "2 chests are at"),
            (path, {"objects": [{**chest, "proto": "oak"}]}, "0 chests are at"),
            (path, None, "is not there, or there twice"),
            (rat, None, "no treasure list starts with mob_"),
            (rat, {"fields": {"picks_one": True, "entries": []}}, "picks one thing"),
            ("defs/treasure_list/chest_items.jsonc", None, "there is no treasure list chest_items"),
            (self.talk, None, "nobody has the talk"),
            (self.talk, {"fields": {"topics": []}}, "does not end in one place"),
            ("defs/treasure_list/special_dyes.jsonc", {}, "Classic has defs/treasure_list/special_dyes.jsonc as well"),
        ):
            changed = {**self.documents, name: document}
            if document is None:
                del changed[name]
            with self.subTest(problem), self.assertRaisesRegex(ConversionError, problem):
                newcomers.add(changed, self.dyes, self.maps)
        hidden = self.known["special_dyes"]
        chests = {**hidden["chests"], "at": hidden["chests"]["at"][:1] * 2}
        weak = {**hidden["chests"], "at": [[*hidden["chests"]["at"][0][:4], 11]]}
        for changed, problem in (
            ({**hidden, "chests": chests}, "there twice"),
            ({**hidden, "chests": weak}, "would never have a pot"),
            ({**hidden, "quest": {**self.quest, "dye": "madder"}}, "madder is not a special dye"),
        ):
            with self.subTest(problem), mock.patch.dict(self.known, special_dyes=changed):
                with self.assertRaisesRegex(ConversionError, problem):
                    self.add()

    def test_there_is_no_other_way_to_a_special_pot(self):
        for name, fields in (
            ("dialogue/tom", {"topics": [{"steps": [{"do": "give", "item": "dye_raven"}]}]}),
            ("trigger/lake", {"steps": [{"do": "give", "item": "dye_raven"}]}),
            ("proto/seed", {"turns_into": "dye_raven"}),
            ("proto/seed", {"turns_into": {"dye_raven": 1}}),
            ("proto/fine_pot", {"base": "dye_raven", "artifact": {"weight": 1}}),
            ("treasure_list/random_food", {"entries": [{"list": "special_dyes"}]}),
            ("treasure_list/random_food", {"entries": [{"list": "special_dyes_in_chests"}]}),
            ("treasure_list/mob_rat", {"entries": [{"item": "dye_raven"}]}),
        ):
            changed = {**self.documents, f"defs/{name}.jsonc": {"fields": fields}}
            with self.subTest(name), self.assertRaisesRegex(ConversionError, f"{name}.jsonc leads to a special dye"):
                newcomers.add(changed, self.dyes, self.maps)

    def test_no_special_pot_lies_in_the_world(self):
        things = self.known["things"]
        table = things[-1]
        for name, thing, problem in (
            ("loose", {**table, "proto": "dye_raven"}, "leads to a special dye: dye_raven"),
            ("in something", {**table, "inventory": [{"proto": "dye_raven"}]}, "leads to a special dye: dye_raven"),
            ("a list", {**table, "fields": {"loot": "special_dyes"}}, "leads to a special dye: special_dyes"),
            ("a sixth chest", {**table, "fields": {"loot": "special_dyes_in_chests"}}, "6 places have the list"),
        ):
            with self.subTest(name), mock.patch.dict(self.known, things=[*things[:-1], thing]):
                with self.assertRaisesRegex(ConversionError, problem):
                    self.add()

    def test_a_trader_who_uses_a_list_of_creatures_is_refused(self):
        self.documents["defs/trade/tom.jsonc"] = {"id": "tom", "fields": {"random_offers": [{"list": "mob_rat"}]}}
        with self.assertRaisesRegex(ConversionError, "tom, mob_rat, special_dyes, dye_crimson"):
            self.add()

    def test_scrolls_that_call_the_weather(self):
        known = self.known["weather_scrolls"]
        documents = self.add().documents
        calls = {name: documents[f"defs/proto/{name}.jsonc"]["fields"]["calls_weather"] for name in known["scrolls"]}
        self.assertEqual(calls, {"scroll_rain": "rain", "scroll_snow": "snow", "scroll_clear_sky": "clear"})
        fields = documents["defs/treasure_list/weather_scrolls.jsonc"]["fields"]
        self.assertTrue(fields["picks_one"])
        self.assertEqual([entry["item"] for entry in fields["entries"]], list(known["scrolls"]))
        self.assertEqual({(entry["minimum_level"], entry["artifact_chance_percent"], entry["weight"]) for entry in fields["entries"]}, {(12, 0, 1)})
        steps = documents[f"defs/dialogue/{known['quest']['dialogue']}.jsonc"]["fields"]["topics"][0]["steps"]
        self.assertEqual([step.get("do", "say") for step in steps], ["give", "say", "give", "complete_part"])
        self.assertEqual((steps[2]["item"], steps[2]["count"], steps[2]["fields"]["vanishes_when_dropped"]), ("scroll_clear_sky", 1, True))
        self.assertTrue(steps[2]["fields"]["text"].endswith("about ten. This scroll is gone if you drop it."))

    def test_there_is_no_other_way_to_a_scroll_that_calls_the_weather(self):
        what = "leads to a scroll that calls the weather"
        for name, fields, problem in (
            ("dialogue/tom", {"topics": [{"steps": [{"do": "give", "item": "scroll_rain"}]}]}, what),
            ("proto/egg", {"becomes": "scroll_snow"}, what),
            ("treasure_list/random_food", {"entries": [{"list": "weather_scrolls"}]}, what),
            ("treasure_list/mob_rat", {"entries": [{"item": "scroll_clear_sky"}]}, what),
            ("trade/tom", {"random_offers": [{"list": "weather_scrolls"}]}, "nobody may sell a scroll that calls the weather"),
        ):
            changed = {**self.documents, f"defs/{name}.jsonc": {"id": "tom", "fields": fields}}
            with self.subTest(name), self.assertRaisesRegex(ConversionError, problem):
                newcomers.add(changed, self.dyes, self.maps)
        *_, thing = self.known["things"]
        table = {**thing, "fields": {"loot": "weather_scrolls"}}
        with mock.patch.dict(self.known, things=[*self.known["things"][:-1], table]), self.assertRaisesRegex(ConversionError, what):
            self.add()

    def test_mistakes_in_the_table_of_scrolls(self):
        known = self.known["weather_scrolls"]
        for quest, problem in (
            ({"scroll": "scroll_fog"}, "scroll_fog does not call the weather"),
            ({"part": "get_shard"}, "does not end in one place"),
            ({"dialogue": "nobody"}, "nobody has the talk nobody"),
        ):
            changed = {**known, "quest": {**known["quest"], **quest}}
            with self.subTest(problem), mock.patch.dict(self.known, weather_scrolls=changed):
                with self.assertRaisesRegex(ConversionError, problem):
                    self.add()
        with mock.patch.dict(self.known, weather_scrolls={**known, "least_level": 22}):
            with self.assertRaisesRegex(ConversionError, "a chest would never have a scroll"):
                self.add()
        self.documents["defs/proto/scroll_rain.jsonc"] = {"fields": {}}
        with self.assertRaisesRegex(ConversionError, "Classic has defs/proto/scroll_rain.jsonc as well"):
            self.add()

    def test_the_fisherman_has_a_text_for_all_weather(self):
        event = self.event_of("Wendell Pike")
        talk = self.add().documents[f"defs/dialogue/{event['dialogue']}.jsonc"]["fields"]
        self.assertEqual(talk, self.known["fisherman"]["talk"])
        topics = {topic["id"] for topic in talk["topics"]}
        steps = [step for topic in talk["topics"] for step in topic["steps"]]
        self.assertEqual({step["leads_to"] for step in steps if "answer" in step} | {"hello"}, topics)
        (step,) = (step for step in steps if step.get("do") == "tell_weather")
        self.assertEqual(list(step["forecast"]), dialogue.FORECAST)
        self.assertTrue(all(step["forecast"].values()))

    def test_the_barber_changes_looks_and_the_first_is_free(self):
        documents = self.add().documents
        event = self.event_of("Rosalind Combe")
        offers = documents[f"defs/trade/{event['trade']}.jsonc"]["fields"]["offers"]
        self.assertEqual({offer["service"]["kind"] for offer in offers}, {"change_look"})
        chosen = {"check": "has_chosen_look"}
        # Everybody has one of the two, and nobody both.
        self.assertEqual([(offer["price"], offer["if"]) for offer in offers], [(0, [{**chosen, "not": True}]), (50, [chosen])])
        talk = documents[f"defs/dialogue/{event['dialogue']}.jsonc"]["fields"]
        self.assertEqual(talk["openings"], [{"if": [{"check": "can_choose_look"}], "talk": "usual"}, {"talk": "others"}])
        steps = {(topic["talk"], topic["id"]): topic["steps"] for topic in talk["topics"]}
        led_to = {(who, step["leads_to"]) for (who, _), found in steps.items() for step in found if "answer" in step}
        self.assertEqual({("usual", "hello"), ("others", "hello"), ("usual", "same"), *led_to}, steps.keys())
        self.assertEqual([topic["id"] for topic in talk["topics"] if topic.get("said_when") == "not_needed"], ["same"])
        # Who cannot choose never gets to her window, and nobody is told the wrong price.
        self.assertEqual([key for key, found in steps.items() if {"do": "open_trade"} in found], [("usual", "look")])
        (again, first) = steps["usual", "hello"][0]["choose"]
        self.assertEqual(again["if"], [chosen])
        self.assertIn("is free", first["steps"][0]["say"])
        self.assertIn(f"{offers[1]['price']} copper", steps["usual", "what"][0]["say"])

    def test_the_mirror_speaks_to_whoever_steps_up_to_it(self):
        things = {thing["proto"]: thing for thing in self.known["things"]}
        mirror, before = things["mirror_big.111"], things["magic_mouth"]
        self.assertTrue(mirror["fields"]["blocks_movement"])
        x, y = mirror["at"]
        self.assertEqual(before["at"], [x + 1, y])  # West is towards a lower x.
        name = before["inventory"][0]["fields"]["event"]["does"]
        does = self.add().documents[f"defs/trigger/{name}.jsonc"]["fields"]
        self.assertEqual(does["when"], "reach")
        (case,) = does["cases"]
        self.assertEqual(case["if"], [{"check": "faces", "direction": "west"}])


if __name__ == "__main__":
    unittest.main()
