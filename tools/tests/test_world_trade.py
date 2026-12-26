import json
from pathlib import Path
from unittest import mock

from tools.tests.test_world_conversion import header, thing
from tools.tests.test_world_dialogue import (
    SmallWorld,
    dialog,
    interface,
    interfaces,
)
from tools.world_conversion import ConversionError, show, trade
from tools.world_conversion.__main__ import REPORT_FORMATS


ARCHETYPES = """Object shop_floor
layer 1
is_floor 1
type 68
end
Object shop_floor_normal
layer 1
is_floor 1
type 71
end
Object shop_mat
layer 3
type 66
sub_type 255
hp -1
sp -1
end
Object event_obj
type 118
end
Object torch
name torch
layer 3
type 74
value 10
end
Object draught
name draught
layer 3
type 5
value 80
level 1
sp -1
end
Object bread
name bread
layer 3
type 6
value 6
end
Object wand
name wand
layer 3
type 109
value 10
sp -1
end
"""
TREASURE = """treasure random_junk
arch torch
chance 10
end
"""
ROOT = Path(__file__).resolve().parents[2]
EFFECTS = ("blue", "purple")  # Of the spells of a priest.
ROOM = "/shop"
SHOP = {
    "keeper": f"{ROOM} 0,0",
    "rooms": {ROOM: [[2, 0, 3, 1]]},
    "mats": [f"{ROOM} 1,0", f"{ROOM} 2,0"],
}
EVERYTHING = trade.table().shopkeepers_buy


def message(text):
    return f"msg\n{text}\nendmsg\n"


class WorldTradeTests(SmallWorld):
    """Uses the small world of the dialogue tests, with a shop of its own."""

    def setUp(self):
        super().setUp()
        self.table = json.loads(trade.TABLE.read_text(encoding="utf-8"))
        spells = "".join(
            f"Object {one['spell']}\nname {one['id'].replace('_', ' ')}\ntype 29\nvalue 4000\nend\n"
            for one in self.table["services"]["temple"]
            if "spell" in one
        )
        effects = "".join(
            f"Object meffect_{color}\nlayer 7\ntype 78\nend\n" for color in EFFECTS
        )
        self.add("arch/trade.arc", ARCHETYPES + spells + effects)
        self.add("arch/random.trs", TREASURE)
        generic = "maps/python/generic/merchant.py"
        self.add(generic, (ROOT / generic).read_text(encoding="utf-8"))
        self.table.update(shops={}, names={}, changed_on_purpose={})
        path = Path(self.root).parent / "trade.json"

        def known():
            path.write_text(json.dumps(self.table), encoding="utf-8")
            return trade.Table(self.table)

        for name, value in (("TABLE", path), ("table", known)):
            patch = mock.patch.object(trade, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch("tools.world_conversion.world.table", known)
        patch.start()
        self.addCleanup(patch.stop)

    def trade(self, name="old_mel"):
        return self.world.documents[f"defs/trade/{name}.jsonc"]["fields"]

    def merchant(self, *goods, attributes='inherit="Merchant.Seller"', body=(), **event):
        script = "/interfaces/isle/mel.xml"
        talk = interface(*body, attributes=attributes)
        self.add("maps/interfaces/isle/mel.xml", interfaces(talk))
        run = thing("say_event", 0, 0, *goods, race=script, **event)
        return self.convert(thing("old_woman", 0, 0, run, name="Old Mel", level=20))

    def shop(self, *more, floor=None, **shop):
        self.table["shops"] = {"isle": {**SHOP, **shop}}
        keeper = thing(
            "old_woman", 0, 0, message("@match ^hello$\nMy shop!"), name="Old Mel", type=83
        )
        lots = {"auto_apply": 1, "randomitems": "random_junk", "cursed": 1, "damned": 1, "exp": 7}
        tiles = [
            thing("grass", 0, 0),
            thing("grass", 1, 0),
            thing("grass", 0, 1),
            thing("grass", 1, 1),
            thing("shop_floor", 2, 0, **(floor or lots)),
            thing("shop_floor", 3, 0, **(floor or lots)),
            thing("grass", 2, 1, type=68, no_magic=1),
            thing("shop_floor", 3, 1, auto_apply=1, randomitems="empty"),
            thing("shop_mat", 1, 0),
            thing("shop_mat", 2, 0),
            thing("quest_box", 0, 0, keeper),
            thing("torch", 3, 0, unpaid=1, no_pick=1, nrof=5),
            thing("draught", 2, 1, unpaid=1, no_pick=1, identified=1, level=4),
            *more,
        ]
        self.add("maps/shop", header(4, 2) + "".join(tiles))
        return self.convert()

    def broken(self, path, change, message):
        path = self.output / "world" / path
        good = path.read_text(encoding="utf-8")
        item = json.loads(good)
        change(item["fields"])
        path.write_text(json.dumps(item), encoding="utf-8")
        with self.assertRaisesRegex(ConversionError, message):
            self.compare()
        path.write_text(good, encoding="utf-8")

    def test_a_shop_becomes_the_trade_of_its_keeper(self):
        documents = self.shop()
        self.assertEqual(
            self.trade(),
            {
                "offers": [
                    {"id": "torch", "item": "torch", "price": 10},
                    {"id": "draught", "item": "draught", "fields": {"level": 4}, "price": 400},
                ],
                "random_offers": [
                    {
                        "id": "random_junk.7.plain",
                        "list": "random_junk",
                        "level": 7,
                        "times": 2,
                        "has_no_artifacts": True,
                        "is_what_was_made": True,
                    }
                ],
                "refills_every_seconds": 7200,
                "buys": EVERYTHING,
            },
        )
        talk = documents["defs/dialogue/shops.isle.jsonc"]["fields"]
        self.assertEqual(
            talk["topics"][0]["steps"], [{"say": "My shop!"}, {"do": "open_trade"}]
        )
        (chunk,) = (
            item
            for path, item in documents.items()
            if "/layers/" in path and '"trade"' in json.dumps(item)
        )
        text = json.dumps(chunk["objects"])
        for gone in ("shop_mat", "torch", "draught", "random_junk", "portal", "@match"):
            self.assertNotIn(gone, text)
        self.assertIn('"dialogue": "shops.isle", "trade": "old_mel"', text)
        self.assertIn('{"at": [2, 1], "proto": "grass", "fields": {"forbids_magic": true}}', text)
        everything = json.dumps(chunk)
        self.assertIn('"shop_floor_normal"', everything)
        self.assertNotIn('"shop_floor"', everything)
        self.assertNotIn('"shop"', text)
        kinds = [(finding.kind, finding.who) for finding in self.world.trade_findings]
        self.assertEqual(kinds, [(trade.NO_WAY_IN, "isle")])

    def test_random_goods_without_a_mark_never_run_out(self):
        self.shop(floor={"auto_apply": 1, "randomitems": "random_junk"})
        self.assertNotIn("refills_every_seconds", self.trade())
        (one,) = self.trade()["random_offers"]
        self.assertEqual(
            one,
            {"id": "random_junk.1", "list": "random_junk", "level": 1, "times": 2},
        )

    def test_a_shop_has_to_fit_the_map(self):
        for change, message in (
            ({"keeper": "/shop 1,1"}, "nothing fits on /shop 1,1"),
            ({"keeper": None}, "nobody has the goods of isle"),
            ({"mats": ["/shop 1,0", "/shop 3,0"]}, "nothing fits on /shop 3,0"),
        ):
            with self.subTest(message), self.assertRaisesRegex(ConversionError, message):
                self.shop(**change)
        with self.assertRaisesRegex(ConversionError, "only one torch"):
            self.shop(thing("torch", 3, 1, unpaid=1))
        with self.assertRaisesRegex(ConversionError, "two different offers torch"):
            self.shop(thing("torch", 3, 1, unpaid=1, no_pick=1, value=11))

    def test_a_shop_outside_the_list_is_reported(self):
        self.add("maps/b", header() + thing("shop_floor") + thing("torch", unpaid=1, no_pick=1))
        self.convert()
        found = [(finding.kind, finding.reason) for finding in self.world.trade_findings]
        self.assertEqual(
            found, [(trade.NOT_LISTED, "a shop floor"), (trade.NOT_LISTED, "torch is for sale")]
        )

    def test_a_service_that_waits_is_listed(self):
        self.convert(self.speaker("/python/generic/bank.py", name="Ann"))
        self.assertEqual(
            [(finding.kind, finding.who, finding.reason) for finding in self.world.trade_findings],
            [(trade.WAITS, "Ann", "a bank")],
        )

    def test_a_merchant_sells_what_is_in_the_event(self):
        limited = dialog("::can_buy_torch", "<and><check gender=\"female\"/></and>")
        thanks = dialog("::bought_torch", "<message>Mind the {self.buy_item.name}!</message>")
        goods = thing("torch", nrof=3, value=25), thing("bread", nrof=9)
        self.merchant(*goods, body=(limited, thanks), stock=1)
        torch, bread = self.trade()["offers"]
        only = [{"check": "gender", "gender": "female"}]
        self.assertEqual(
            torch, {"id": "torch", "item": "torch", "price": 25, "stock": 3, "if": only}
        )
        self.assertEqual(bread, {"id": "bread", "item": "bread", "price": 6, "stock": 9})
        self.assertNotIn("buys", self.trade())
        topics = {
            topic["id"]: topic
            for topic in self.world.documents["defs/dialogue/isle.mel.jsonc"]["fields"]["topics"]
        }
        self.assertEqual(topics["bought torch"]["said_when"], "bought")
        self.assertEqual(topics["bought torch"]["offer"], "torch")
        self.assertEqual(topics["bought torch"]["steps"], [{"say": "Mind the {item}!"}])
        self.assertEqual(topics["fail money"]["said_when"], "too_little_money")
        self.assertEqual(topics["hello"]["steps"][-1], {"do": "open_trade"})
        shown = "\n".join(show.find(self.output, "old mel"))
        self.assertIn("[torch] torch: 25 copper, 3 in stock, if gender female", shown)
        self.assertIn("said when: bought, only for torch", shown)
        self.assertIn("Talk isle.mel", shown)

    def test_random_goods_of_a_merchant_have_a_stock(self):
        self.merchant(message('[["random_junk", 8, -1], [null, 5, 5]]'), stock=1)
        self.assertEqual(
            self.trade()["random_offers"],
            [
                {
                    "id": "random_junk.20",
                    "list": "random_junk",
                    "level": 20,
                    "times": 8,
                    "stock_least": 6,
                    "stock_most": 10,
                }
            ],
        )

    def test_services_cost_what_classic_asks(self):
        self.merchant(attributes='inherit="Smith.Smith"')
        prices = {offer["id"]: offer["price"] for offer in self.trade()["offers"]}
        self.assertEqual(prices, {"identify_all": 1200, "identify": 250})
        self.merchant(attributes='inherit="Temple.TempleElathiel"')
        first = self.trade()["offers"][0]
        self.assertEqual((first["price"], first["price_per_player_level"]), (525, 65))
        service = first["service"]
        self.assertEqual((service["kind"], service["level"]), ("end_weakness", 20))

    def test_taverns_buy_food_and_buyers_pay_in_full(self):
        self.merchant(thing("bread", identified=1), attributes='inherit="Tavern.Bartender"')
        self.assertEqual(self.trade()["buys"], {"groups": ["food"], "percent": 20})
        self.merchant(thing("bread"), attributes='inherit="Merchant.Buyer"')
        self.assertEqual(self.trade(), {"buys_items": [{"item": "bread", "price": 6}]})

    def test_goods_of_a_shop_are_worth_their_own_value(self):
        # Others pay a fifth of 1 for it, not of the 6 that bread is usually worth.
        self.shop(thing("bread", 3, 0, unpaid=1, no_pick=1, identified=1, value=1))
        self.assertIn(("bread", 1), [(o["id"], o["price"]) for o in self.trade()["offers"]])

    def test_what_a_script_does_not_look_at_is_refused(self):
        torch, smith = thing("torch", nrof=2), 'inherit="Smith.Smith"'
        for goods, fields, reason in (
            ((torch,), {"attributes": smith}, "no use for goods"),
            ((), {"attributes": smith, "stock": 1}, "no use for a stock"),
            ((), {"slaying": "light"}, "no use for an option"),
            ((torch, torch), {"stock": 1}, "torch is there twice"),
            ((message("[[null, 5, 0]]"), torch), {"stock": 1}, "unclear stock"),
            ((thing("draught"),), {}, "ignores the price of draught"),
        ):
            with self.subTest(reason), self.assertRaisesRegex(ConversionError, reason):
                self.merchant(*goods, **fields)

    def test_words_for_goods_that_are_not_there(self):
        self.merchant(thing("torch"), body=(dialog("::bought_troch", "<message>A!</message>"),))
        found = [f.reason for f in self.world.trade_findings if f.kind == trade.NO_SUCH_OFFER]
        self.assertEqual(found, ["bought troch in isle.mel"])

    def test_the_comparison_notices_another_service(self):
        def change(name, key, value):
            def changed(fields):
                (offer,) = (one for one in fields["offers"] if one["id"] == name)
                offer["service"][key] = value

            return changed

        self.merchant(attributes='inherit="Temple.TempleElathiel"')
        for name, key, value in (
            ("remove_curse", "spell", "spell_cure_poison"),
            ("remove_curse", "kind", "cure_poison"),
            ("food", "feeds_up_to", 5),
        ):
            with self.subTest(key):
                self.broken("defs/trade/old_mel.jsonc", change(name, key, value), "Classic does")
        self.merchant(attributes='inherit="Smith.Smith"')
        self.broken("defs/trade/old_mel.jsonc", change("identify_all", "items", "one"), "Classic")

    def test_a_keeper_loses_nothing(self):
        self.shop()
        keep = trade.Shops._keeper

        def careless(shops, place, thing):
            kept = keep(shops, place, thing)
            return kept and kept._replace(children=())

        with mock.patch.object(trade.Shops, "_keeper", careless):
            with self.assertRaises(ConversionError):
                self.compare()

    def test_a_profit_is_refused(self):
        cheap = thing("bread", value=1, identified=1)
        with self.assertRaisesRegex(ConversionError, "bread comes to 1 .* somebody pays 1.2"):
            self.merchant(cheap, attributes='inherit="Tavern.Bartender"')

    def test_two_traders_need_two_names(self):
        self.merchant(thing("bread"))
        run = thing("say_event", 0, 0, thing("bread"), race="/interfaces/isle/mel.xml")
        both = [thing("old_woman", x, 0, run, name="Old Mel") for x in (0, 1)]
        with self.assertRaisesRegex(ConversionError, "would both be the trade old_mel"):
            self.convert(*both)
        self.table["names"] = {"/a 1,0": "mels_sister"}
        self.convert(*both)
        self.assertEqual(self.trade("mels_sister"), self.trade())

    def test_the_comparison_notices_another_trade(self):
        self.shop()

        def price(fields):
            fields["offers"][0]["price"] = 11

        def less(fields):
            fields["offers"].pop()

        def level(fields):
            fields["offers"][1]["fields"]["level"] = 5

        def once(fields):
            fields["random_offers"][0]["times"] = 1

        def buys(fields):
            fields["buys"]["percent"] = 30

        def stock(fields):
            fields["offers"][0]["stock"] = 5

        def words(fields):
            fields["topics"][0]["steps"][0]["say"] = "Our shop!"

        path = "defs/trade/old_mel.jsonc"
        self.broken(path, price, "torch differs")
        self.broken(path, less, "other goods")
        self.broken(path, level, "level")
        self.broken(path, once, "other random goods")
        self.broken(path, buys, "buys something else")
        self.broken(path, stock, "torch differs")
        self.broken("defs/dialogue/shops.isle.jsonc", words, "lost|other words")

    def test_the_comparison_notices_other_prices_and_thanks(self):
        def text(fields):
            topic = next(t for t in fields["topics"] if t["id"] == "purchased service")
            topic["steps"][0]["say"] = "Bye."

        def price(fields):
            fields["offers"][1]["price"] = 1

        self.merchant(attributes='inherit="Smith.Smith"')
        self.broken("defs/dialogue/isle.mel.jsonc", text, "bought identify")
        self.broken("defs/trade/old_mel.jsonc", price, "bought identify")

    def change(self, place="/a", **offers):
        self.table["changed_on_purpose"] = {"old_mel": {"why": "", "map": place, "offers": offers}}

    def test_prices_that_differ_on_purpose(self):
        spell = {"attributes": 'inherit="Merchant.SpellSeller"', "slaying": "cure poison"}
        self.change(spell_cure_poison={"price": {"classic": 4000, "here": 400}})
        self.merchant(**spell)
        name = "spell_cure_poison"
        self.assertEqual(self.trade()["offers"], [{"id": name, "spell": name, "price": 400}])
        self.compare()

        def classic(fields):
            fields["offers"][0]["price"] = 4000

        def free(fields):
            fields["offers"][0]["free_up_to_player_level"] = 5

        path = "defs/trade/old_mel.jsonc"
        self.broken(path, classic, "not changed as")
        self.broken(path, free, "nothing is free")

    def test_a_service_can_be_free_for_low_levels(self):
        free = {"free_up_to_player_level": {"classic": None, "here": 5}}
        self.change(remove_depletion=free)
        self.merchant(attributes='inherit="Temple.TempleElathiel"')
        first, *others = self.trade()["offers"]
        prices = {key: value for key, value in first.items() if key not in ("id", "service")}
        self.assertEqual(
            prices, {"price": 525, "price_per_player_level": 65, "free_up_to_player_level": 5}
        )
        self.assertNotIn("free_up_to_player_level", repr(others))
        self.assertIn("free up to level 5", "\n".join(show.find(self.output, "old mel")))
        self.compare()

        def lost(fields):
            del fields["offers"][0]["free_up_to_player_level"]

        def dearer(fields):
            fields["offers"][0]["price"] = 526

        self.broken("defs/trade/old_mel.jsonc", lost, "not changed as")
        self.broken("defs/trade/old_mel.jsonc", dearer, "bought remove_depletion")

    def test_a_change_on_purpose_has_to_fit(self):
        price = {"classic": 200 + 50 * 20, "here": 1}
        for place, name, fields, reason in (
            ("/a", "identify_none", {"price": price}, "not there to change"),
            ("/a", "identify_all", {"stock": price}, "stock cannot change"),
            ("/a", "identify_all", {"price": {**price, "classic": 5}}, "price is 1200 in Classic"),
            ("/a", "identify_all", {"price": {**price, "here": -1}}, "price cannot be -1"),
            (
                "/a",
                "identify_all",
                {"free_up_to_player_level": {"classic": None, "here": 0}},
                "cannot be 0",
            ),
        ):
            with self.subTest(reason), self.assertRaisesRegex(ConversionError, reason):
                self.change(place, **{name: fields})
                self.merchant(attributes='inherit="Smith.Smith"')
        with self.assertRaisesRegex(ConversionError, "old_mel is on /a 0,0, not /b"):
            self.change("/b")
            self.merchant(attributes='inherit="Smith.Smith"')
        self.table["changed_on_purpose"] = {"nobody": {"why": "", "map": "/a", "offers": {}}}
        with self.assertRaisesRegex(ConversionError, "no trade nobody"):
            self.merchant(attributes='inherit="Smith.Smith"')

    def test_the_maps_of_all_changes_are_there(self):
        real = json.loads((ROOT / "tools/world_conversion/trade.json").read_text(encoding="utf-8"))
        for name, change in real["changed_on_purpose"].items():
            with self.subTest(name):
                self.assertTrue((ROOT / "maps" / change["map"][1:]).is_file())
                self.assertTrue(change["why"])

    def test_an_earlier_conversion_can_be_replaced(self):
        numbers = [int(name.rpartition("/")[2]) for name in REPORT_FORMATS]
        self.assertEqual(numbers, list(range(len(numbers), 0, -1)))

    def test_a_cheaper_item_that_gives_a_profit_is_refused(self):
        self.change(bread={"price": {"classic": 6, "here": 1}})
        with self.assertRaisesRegex(ConversionError, "bread comes to 1 .* somebody pays 1.2"):
            self.merchant(thing("bread", identified=1), attributes='inherit="Tavern.Bartender"')

    def test_worth(self):
        self.convert()
        values = trade.Values(self.source.prototypes)

        def worth(name, **fields):
            own = tuple((key, str(value)) for key, value in fields.items())
            return trade.worth(values, trade.Thing(name, own, None, ()))

        self.assertEqual(worth("torch"), 10)
        self.assertEqual(worth("torch", cursed=1), 0)
        self.assertEqual(worth("draught", level=15), 80 * 16)
        self.assertEqual(worth("wand", level=3, food=5), 10 + 10 * 3 * 5)

