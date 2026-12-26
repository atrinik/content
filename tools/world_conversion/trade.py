"""Turn merchants, services and walk-in shops into offers.

In Classic goods lie on the floor of a shop, or inside the event of a merchant, and
Python knows the services. Here every character who trades has one definition with all
of it. `trade.json` is kept by hand: which character gets which shop, what is bought,
and what services cost. `docs/WORLD_TRADE.md` describes the result.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import (
    Any,
    Callable,
    Collection,
    Iterable,
    Iterator,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
)

from . import ConversionError
from .dyes import Dyes
from .dialogue import Dialogues, all_steps, schemas
from .interfaces import Speaker, simple_speaker, slug, speaker_id
from .names import names
from .rules import rules
from .source import ClassicMap, Source, Thing, Values


TABLE = Path(__file__).with_name("trade.json")
EVENT, SHOP_FLOOR, SAY = 118, 68, 6
PLAIN_FLOOR = "shop_floor_normal"  # The definition of a shop floor without the shop.
CHARACTERS = (80, 83)
SHOP_MAT = "shop_mat"
# What makes a floor a shop. `no_magic` stays: as before, nobody casts spells there.
FLOOR_FIELDS = ("type", "auto_apply", "randomitems", "cursed", "damned", "exp")
# How goods lie there, which says nothing about what somebody gets.
GOODS_FIELDS = ("x", "y", "z", "layer", "sub_layer", "unpaid", "no_pick", "identified", "nrof")
NO_LIST = (None, "none", "empty")
MERCHANT = "/python/generic/merchant.py"
OWN_WORDS = re.compile(r"@match \^hello\$\n(.+)", re.S)
WAND, SPELL_BOOK = 109, 85
UNKNOWN_IS_CHEAPER = (5, 59, 60, 116, 117)  # Potions, pearls, gems, jewels and nuggets.
SPELL_TOOLS = (WAND, 3, 5, 111, SPELL_BOOK)  # Also rods, potions and scrolls.
SHOPS = "/interfaces/shops/"
# What `changed_on_purpose` may change in an offer.
CHANGEABLE = ("price", "price_per_player_level", "free_up_to_player_level")

NO_KEEPER = "a shop that nobody has"
NO_WAY_IN = "an empty room without a way in"
NOT_LISTED = "a shop that is not in the list"
NO_MAP = "broken: a shop without its map"
INSIDE_GOODS = "broken: goods inside other goods, which nobody can buy"
NOTHING = "broken: a merchant without goods"
NEVER = "broken: a trade that no talk opens"
WAITS = "waits for step 4: a service with a program of its own"
NO_SUCH_OFFER = "broken: words for an offer that is not there"


class TradeFinding(NamedTuple):
    """Something about shops that a person should look at."""

    kind: str
    place: str
    who: str  # The trade, shop or character.
    reason: str


class Table:
    def __init__(self, table: Mapping[str, Any]):
        self.shops: Mapping[str, Mapping[str, Any]] = table["shops"]
        self.names: Mapping[str, str] = table["names"]
        self.refills_every_seconds: int = table["refills_every_seconds"]
        self.shopkeepers_buy: Mapping[str, Any] = table["shopkeepers_buy"]
        self.bartenders_buy: Mapping[str, Any] = table["bartenders_buy"]
        self.services: Mapping[str, list[Mapping[str, Any]]] = table["services"]
        self.changed: Mapping[str, Mapping[str, Any]] = table["changed_on_purpose"]
        self.waits: Mapping[str, str] = table["waits"]
        self.left_out: Mapping[str, str] = table["left_out"]


@lru_cache(maxsize=1)
def table() -> Table:
    return Table(json.loads(TABLE.read_text(encoding="utf-8")))


class Roll(NamedTuple):
    """One item that a treasure list makes."""

    list: str
    level: int
    is_plain: bool  # Never an artifact.
    is_limited: bool


class Stock(NamedTuple):
    """What lay in one walk-in shop."""

    goods: list[tuple[str, Thing]]  # With their places.
    rolls: Counter[Roll]


def place_of(path: str, thing: Thing) -> str:
    return f"/{path} {thing.get('x', '0')},{thing.get('y', '0')}"


def without(thing: Thing, fields: Iterable[str]) -> Thing:
    return thing._replace(fields=tuple(item for item in thing.fields if item[0] not in fields))


def worth(values: Values, thing: Thing) -> int:
    """Return what one of an identified item is worth, as Classic reckons it."""

    kind = values.integer(thing, "type")
    value = values.integer(thing, "value")
    if values.integer(thing, "cursed") or values.integer(thing, "damned"):
        return 0
    if kind not in SPELL_TOOLS:
        return value
    level, extra = values.integer(thing, "level"), 0
    if kind == SPELL_BOOK:
        spell = Thing(names().spells[values.integer(thing, "sp")], (), None, ())
        level, extra = values.integer(spell, "level"), values.integer(spell, "value")
    each = value * level * (values.integer(thing, "food") if kind == WAND else 1)
    return value + each + extra


class Shops:
    """The source without its walk-in shops, and what was in them."""

    def __init__(self, source: Source, known: Table):
        self.known, self.values = known, Values(source.prototypes)
        self.findings: list[TradeFinding] = []
        self.stock: dict[str, Stock] = {}
        self.keepers: dict[str, list[str]] = defaultdict(list)  # Shops by place.
        self.opens: dict[str, list[str]] = {}  # Topics that show the goods, by speaker.
        self._speakers: dict[str, Speaker] = dict(source.speakers)
        self._rooms: dict[str, list[tuple[list[int], str]]] = defaultdict(list)
        for shop, item in known.shops.items():
            missing = [path for path in item["rooms"] if path[1:] not in source.maps]
            if missing:
                self._find(NO_MAP, missing[0], shop, "nothing is taken apart here")
                continue
            self.stock[shop] = Stock([], Counter())
            for path, boxes in item["rooms"].items():
                self._rooms[path[1:]] += [(box, shop) for box in boxes]
            if item["keeper"]:
                self.keepers[item["keeper"]].append(shop)
            else:
                self._find(NO_KEEPER, item["mats"][0], shop, "it has no goods either")
        self._mats = {
            mat: shop for shop in self.stock for mat in known.shops[shop]["mats"]
        }
        self._tiles: Counter[str] = Counter()
        self._found: set[str] = set()
        maps = {path: self._map(path, item) for path, item in source.maps.items()}
        for path, item in source.maps.items():
            for thing in item.things:
                self._list_waiting(place_of(path, thing), thing)
        for name, prototype in source.prototypes.items():
            # Some events are definitions of their own, which treasure lists give.
            thing = Thing(name, (), None, ())
            holder = Thing(name, (), None, (thing, *prototype.children))
            self._list_waiting(f"in {name}", holder)
        for place in (self._mats.keys() | self.keepers.keys()) - self._found:
            raise ConversionError(f"{TABLE.name}: nothing fits on {place}")
        for shop, stock in self.stock.items():
            if not known.shops[shop]["keeper"] and (stock.goods or stock.rolls):
                raise ConversionError(f"{TABLE.name}: nobody has the goods of {shop}")
            self._find(
                NO_WAY_IN,
                known.shops[shop]["mats"][0],
                shop,
                f"{self._tiles[shop]} tiles behind the mats, which are gone",
            )
        self.source = source._replace(maps=maps, speakers=self._speakers)

    def _list_waiting(self, place: str, thing: Thing) -> None:
        for child in thing.children:
            if self.values.integer(child, "type") == EVENT:
                found = self.known.waits.get(self.values.get(child, "race") or "")
                if found:
                    self._find(WAITS, place, self.values.get(thing, "name") or "", found)
            self._list_waiting(place, child)

    def _find(self, kind: str, place: str, who: str, reason: str) -> None:
        self.findings.append(TradeFinding(kind, place, who, reason))

    def _map(self, path: str, item: ClassicMap) -> ClassicMap:
        if not self._rooms.get(path) and not any(
            place_of(path, thing) in self.keepers
            or thing.name == SHOP_MAT
            or self.values.integer(thing, "type") == SHOP_FLOOR
            or self.values.integer(thing, "unpaid")
            for thing in item.things
        ):
            return item
        level = int(item.header.get("difficulty", "0")) or 1
        found = (self._thing(path, thing, level) for thing in item.things)
        return item._replace(things=tuple(thing for thing in found if thing))

    def _thing(self, path: str, thing: Thing, level: int) -> Optional[Thing]:
        """Return what stays of something on a map."""

        place, number = place_of(path, thing), self.values.integer
        x, y = int(thing.get("x", "0")), int(thing.get("y", "0"))
        shop = next(
            (shop for (x1, y1, x2, y2), shop in self._rooms.get(path, ())
             if x1 <= x <= x2 and y1 <= y <= y2),
            None,
        )  # fmt: skip
        if thing.name == SHOP_MAT:
            if place in self._mats:
                self._found.add(place)
                return None
            self._find(NOT_LISTED, place, "", "a mat that leads into no shop, kept as an exit")
        elif number(thing, "unpaid"):
            if shop:
                if not number(thing, "no_pick"):
                    raise ConversionError(f"{place}: only one {thing.name} is for sale")
                self.stock[shop].goods.append((place, thing))
                return None
            self._find(NOT_LISTED, place, "", f"{thing.name} is for sale")
        elif number(thing, "type") == SHOP_FLOOR:
            if not shop:
                self._find(NOT_LISTED, place, "", "a shop floor")
                return thing
            self._tiles[shop] += 1
            made = self.values.get(thing, "randomitems")
            if number(thing, "auto_apply") and made not in NO_LIST:
                assert made
                roll = Roll(
                    made,
                    number(thing, "exp") or level,
                    bool(number(thing, "damned")),
                    bool(number(thing, "cursed")),
                )
                self.stock[shop].rolls[roll] += 1
            return self._plain_floor(place, without(thing, FLOOR_FIELDS))
        elif place in self.keepers:
            return self._keeper(place, thing) or thing
        return thing

    def _plain_floor(self, place: str, thing: Thing) -> Thing:
        """Use another definition if that of a floor makes it a shop."""

        if self.values.integer(thing, "type") != SHOP_FLOOR:
            return thing
        plain = thing._replace(name=PLAIN_FLOOR)
        if self.values.integer(thing, "no_magic") and not thing.get("no_magic"):
            plain = plain._replace(fields=(*thing.fields, ("no_magic", "1")))
        before, after = (self.values.fields(floor) for floor in (thing, plain))
        for name in (before.keys() | after.keys()) - set(FLOOR_FIELDS):
            if before.get(name) != after.get(name):
                raise ConversionError(f"{place}: {PLAIN_FLOOR} has another {name}")
        return plain

    def _keeper(self, place: str, thing: Thing) -> Optional[Thing]:
        """Give a shop to a character, who may have to learn to speak for it."""

        if self.values.integer(thing, "type") not in CHARACTERS:
            for index, child in enumerate(thing.children):
                changed = self._keeper(place, child)
                if changed:
                    children = list(thing.children)
                    children[index] = changed
                    return thing._replace(children=tuple(children))
            return None
        self._found.add(place)
        name = self.values.get(thing, "name")
        speaker = next(
            (
                speaker_id(self.values.get(child, "race") or "", name)
                for child in thing.children
                if self.values.integer(child, "type") == EVENT
            ),
            None,
        )
        if not speaker:
            words = self.values.message(thing)
            script = MERCHANT
            if words:
                match = OWN_WORDS.fullmatch(words)
                if not match:
                    raise ConversionError(f"{place}: unclear words of {name}")
                shop = self.keepers[place][0]
                script = f"{SHOPS}{shop}.xml"
                speaker = speaker_id(script, name)
                assert speaker
                file = "maps" + place.split(" ")[0]
                self._speakers[speaker] = simple_speaker(speaker, file, words=match[1])
                thing = thing._replace(message=None)
            event = Thing("event_obj", (("sub_type", str(SAY)), ("race", script)), None, ())
            thing = thing._replace(children=(*thing.children, event))
            speaker = speaker_id(script, name)
        if speaker not in self._speakers:
            raise ConversionError(f"{place}: {name} keeps a shop, but {speaker} is no talk")
        if speaker_is_own(speaker):
            self.opens[speaker] = [
                topic
                for shop in self.keepers[place]
                for topic in self.known.shops[shop].get("also_opens", ())
            ]
        return thing


def speaker_is_own(speaker: str) -> bool:
    """Whether one character has this talk alone, unlike that of all smiths."""

    return not speaker.startswith("services.")


class Trader(NamedTuple):
    id: str
    place: str
    speaker: str
    character: Thing
    event: Thing
    shops: tuple[str, ...]


def without_goods(event: Thing) -> Thing:
    """Return the event of a trader without what its trade now has."""

    return without(event, ("stock", "slaying"))._replace(message=None, children=())


def traders(
    source: Source, shops: Shops, trades: Callable[[str], Iterable[str]]
) -> Iterator[Trader]:
    """Find everybody who sells, buys or does something for money."""

    values = shops.values
    known: dict[str, str] = {}

    def walk(place: str, thing: Thing) -> Iterator[Trader]:
        for child in thing.children:
            name = values.get(thing, "name") or ""
            speaker = None
            if values.integer(child, "type") == EVENT:
                speaker = speaker_id(values.get(child, "race") or "", name)
            if speaker and speaker in source.speakers:
                own = tuple(shops.keepers.get(place, ()))
                if own or trades(speaker):
                    trade = shops.known.names.get(place) or slug(name)
                    if trade in known:
                        raise ConversionError(
                            f"{place} and {known[trade]} would both be the trade {trade}:"
                            f" {TABLE.name} has to name one"
                        )
                    known[trade] = place
                    yield Trader(trade, place, speaker, thing, child, own)
            yield from walk(place, child)

    for path, item in sorted(source.maps.items()):
        for thing in item.things:
            if thing.children:
                yield from walk(place_of(path, thing), thing)
    for name, prototype in source.prototypes.items():
        thing = Thing(name, (), None, prototype.children)
        for found in walk(f"in {name}", thing):
            raise ConversionError(f"a definition trades: {found.place}")


class Trades:
    """The trades as definitions."""

    def __init__(
        self,
        shops: Shops,
        found: Iterable[Trader],
        talks: Dialogues,
        fields: Callable[[Thing], dict[str, Any]],
    ):
        self.shops, self.known, self.values = shops, shops.known, shops.values
        self.talks, self.fields = talks, fields
        self.findings = shops.findings
        self.traders = {trader.id: trader for trader in found}
        for name, change in self.known.changed.items():
            trader, path = self.traders.get(name), change["map"]
            if trader and trader.place.rpartition(" ")[0] != path:
                raise ConversionError(f"{TABLE.name}: {name} is on {trader.place}, not {path}")
            # The small worlds of the tests do not have every map.
            if not trader and path[1:] in shops.source.maps:
                raise ConversionError(f"{TABLE.name}: no trade {name} to change")
        self.definitions = {name: self._trade(item) for name, item in self.traders.items()}

    def _find(self, kind: str, trader: Trader, reason: str) -> None:
        self.findings.append(TradeFinding(kind, trader.place, trader.id, reason))

    def _trade(self, trader: Trader) -> dict[str, Any]:
        kinds = self.talks.bases_of(trader.speaker)
        if "event_option" in repr(self.talks.definitions[trader.speaker]):
            raise ConversionError(f"{trader.id}: a talk needs the list of spells")
        self._all_is_used(trader, kinds)
        offers: dict[str, dict[str, Any]] = {}
        rolls: dict[str, dict[str, Any]] = {}

        def offer(name: str, content: Mapping[str, Any]) -> None:
            made = {"id": name, **content}
            if offers.setdefault(name, made) != made:
                raise ConversionError(f"{trader.id}: two different offers {name}")

        def roll(what: Roll, times: int, stock: Mapping[str, Any]) -> None:
            made = {"id": f"{what.list.lower()}.{what.level}" + (".plain" if what.is_plain else "")}
            made.update(list=what.list.lower(), level=what.level, times=times)
            if what.is_plain:
                made["has_no_artifacts"] = True
            made.update(stock)
            if rolls.setdefault(made["id"], made) != made:
                raise ConversionError(f"{trader.id}: two different lists {made['id']}")

        for shop in trader.shops:
            for place, thing in self.shops.stock[shop].goods:
                thing = without(thing, GOODS_FIELDS)
                content = self._goods(trader, thing, worth(self.values, thing))
                offer(thing.name.lower(), content)
            for what, times in self.shops.stock[shop].rolls.items():
                roll(what, times, {"is_what_was_made": True} if what.is_limited else {})
        if "Merchant.Seller" in kinds:
            self._merchant(trader, offer, roll)
        if "Merchant.SpellSeller" in kinds:
            for word in (self.values.get(trader.event, "slaying") or "").split(","):
                spell = Thing("spell_" + word.strip().replace(" ", "_"), (), None, ())
                price = self.values.integer(spell, "value")
                offer(spell.name, {"spell": spell.name.lower(), "price": price})
        for kind, services_of in (("Smith.Smith", "smith"), ("Temple.Temple", "temple")):
            if kind in kinds:
                for item in self.known.services[services_of]:
                    offer(item["id"], self._service(trader, item))
        self._change(trader, offers)
        result: dict[str, Any] = {}
        if offers:
            result["offers"] = list(offers.values())
        if rolls:
            result["random_offers"] = sorted(rolls.values(), key=lambda one: one["id"])
        limited = ("stock", "stock_least", "is_what_was_made")
        if any(name in one for one in (*offers.values(), *rolls.values()) for name in limited):
            result["refills_every_seconds"] = self.known.refills_every_seconds
        if trader.shops:
            result["buys"] = dict(self.known.shopkeepers_buy)
        elif "Tavern.Bartender" in kinds:
            result["buys"] = dict(self.known.bartenders_buy)
        if "Merchant.Buyer" in kinds:
            result["buys_items"] = [
                {"item": thing.name.lower(), "price": self._price(trader, thing)}
                for thing in trader.event.children
            ]
        for topic in self.talks.definitions[trader.speaker]["topics"]:
            if "offer" in topic and topic["offer"] not in offers:
                self._find(NO_SUCH_OFFER, trader, f"{topic['id']} in {trader.speaker}")
        if not result:
            self._find(NOTHING, trader, "the talk says that everything is sold out")
        topics = self.talks.definitions[trader.speaker]["topics"]
        if not any("is_incomplete" in topic for topic in topics) and not any(
            step.get("do") == "open_trade" for topic in topics for step in all_steps(topic)
        ):
            self._find(NEVER, trader, f"no topic of {trader.speaker} opens it")
        return result

    def _change(self, trader: Trader, offers: Mapping[str, dict[str, Any]]) -> None:
        """Make the offers differ from Classic where `changed_on_purpose` says so."""

        for name, fields in self.known.changed.get(trader.id, {}).get("offers", {}).items():
            where = f"{TABLE.name}: {name} of {trader.id}"
            if name not in offers:
                raise ConversionError(f"{where} is not there to change")
            for field, value in fields.items():
                if field not in CHANGEABLE:
                    raise ConversionError(f"{where}: {field} cannot change")
                least = 1 if field == "free_up_to_player_level" else 0
                if type(value["here"]) is not int or value["here"] < least:
                    raise ConversionError(f"{where}: {field} cannot be {value['here']}")
                old = offers[name].get(field)
                if old != value["classic"]:
                    raise ConversionError(f"{where}: {field} is {old} in Classic")
                offers[name][field] = value["here"]

    def _all_is_used(self, trader: Trader, kinds: Iterable[str]) -> None:
        """Refuse what an event has for a trade, if its script does not look at that."""

        event, trades_goods = trader.event, {"Merchant.Seller", "Merchant.Buyer"} & set(kinds)
        for what, is_there, is_used in (
            ("goods", event.children, trades_goods),
            ("a stock", event.get("stock"), "Merchant.Seller" in kinds),
            ("a message", self.values.message(event), "Merchant.Seller" in kinds),
            ("an option", event.get("slaying"), "Merchant.SpellSeller" in kinds),
        ):
            if is_there and not is_used:
                raise ConversionError(f"{trader.place}: {trader.speaker} has no use for {what}")
        for name, count in Counter(child.name.lower() for child in event.children).items():
            if count > 1:
                raise ConversionError(f"{trader.place}: {name} is there twice")

    def _price(self, trader: Trader, thing: Thing) -> int:
        is_known = self.values.integer(thing, "identified") or self.values.integer(
            trader.event, "stock"
        )
        is_cheaper = self.values.integer(thing, "type") in UNKNOWN_IS_CHEAPER
        if not is_known and (thing.get("value") or is_cheaper):
            raise ConversionError(f"{trader.place}: Classic ignores the price of {thing.name}")
        return worth(self.values, thing)

    def _goods(self, trader: Trader, thing: Thing, price: int) -> dict[str, Any]:
        made: dict[str, Any] = {"item": thing.name.lower()}
        if thing.children:
            inside = ", ".join(child.name for child in thing.children)
            self._find(INSIDE_GOODS, trader, f"{inside} in {thing.name}")
        fields = self.fields(thing)
        if fields:
            made["fields"] = fields
        return {**made, "price": price}

    def _merchant(self, trader: Trader, offer: Callable, roll: Callable) -> None:
        """Read the goods inside an event, as Merchant.py does."""

        message = self.values.message(trader.event)
        is_limited = bool(self.values.integer(trader.event, "stock"))
        made: list[tuple[str, int, int]] = []
        number: dict[str, int] = {}
        for one, count, more in json.loads(message) if message else ():
            if one:
                if number or more != -1:
                    raise ConversionError(f"{trader.place}: unclear stock {message}")
                made.append((one, count, more))
            elif more < 1:
                raise ConversionError(f"{trader.place}: unclear stock {message}")
            else:
                number = {"stock_least": count + 1, "stock_most": count + more}
        if message and not is_limited:
            raise ConversionError(f"{trader.place}: random goods without a number")
        level = self.values.integer(trader.character, "level")
        for one, count, _ in made:
            roll(Roll(one, level, False, True), count, number or {"is_what_was_made": True})
        for thing in trader.event.children:
            # Whoever buys it gets an ordinary one, only the price is special.
            plain = without(thing, (*GOODS_FIELDS, "value"))
            content = self._goods(trader, plain, self._price(trader, thing))
            if is_limited:
                stock = {"stock": max(1, self.values.integer(thing, "nrof", 1))}
                content.update(number or stock)
            conditions = self.talks.talks[trader.speaker].may_buy(thing.name)
            offer(
                thing.name.lower(),
                {**content, **({"if": conditions} if conditions else {})},
            )

    def _service(self, trader: Trader, item: Mapping[str, Any]) -> dict[str, Any]:
        level = self.values.integer(trader.character, "level")
        price = item["price"] + level * item.get("price_per_speaker_level", 0)
        service = {
            key: value
            for key, value in item.items()
            if key not in ("id", "price", "price_per_speaker_level", "price_per_player_level")
        }
        if "spell" in item:
            self.values.prototype(item["spell"])
            service["level"] = level
        result = {"service": service, "price": price}
        if "price_per_player_level" in item:
            result["price_per_player_level"] = item["price_per_player_level"]
        return result

    def refuse_profit(self, dyes: Dyes, lies_in_world: Collection[str]) -> None:
        """Stop if somebody could buy or make something here and sell it for more.

        What the dyer offers counts, too, although `newcomers` only adds them later.
        """

        wanted: dict[str, int] = {}
        for trade in self.definitions.values():
            for one in trade.get("buys_items", ()):
                wanted[one["item"]] = max(one["price"], wanted.get(one["item"], 0))
        percent = {group: 0 for group in rules().groups}
        for trade in self.definitions.values():
            for group in trade.get("buys", {}).get("groups", ()):
                percent[group] = max(percent[group], trade["buys"]["percent"])

        def pays(item: str, group: str, value: int) -> Fraction:
            return max(Fraction(value * percent.get(group, 0), 100), Fraction(wanted.get(item, 0)))

        rows = []
        for name, trade in self.definitions.items():
            trader = self.traders[name]
            goods = {
                thing.name.lower(): without(thing, ("value",)) for thing in trader.event.children
            }
            for shop in trader.shops:
                # There an item can have a value of its own.
                goods.update((g.name.lower(), g) for _, g in self.shops.stock[shop].goods)
            for one in trade.get("offers", ()):
                if "item" in one:
                    thing = goods.get(one["id"], Thing(one["item"], (), None, ()))
                    kind = names().kind(self.values.get(thing, "type"))
                    group = rules().group_of.get(kind, "")
                    rows.append((name, one, pays(one["item"], group, worth(self.values, thing))))
        pots = dyes.definitions()
        for one in dyes.offers():
            pot = pots[one["item"]]
            rows.append(("a dyer", one, pays(one["item"], pot["group"], pot["price"])))
        refuse_profit(rows, lies_in_world)


def refuse_profit(
    rows: Sequence[tuple[str, Mapping[str, Any], Fraction]], lies_in_world: Collection[str]
) -> None:
    """Stop if an offer comes to less than somebody pays for what it gives.

    Each row is a trader, an offer and what the best buyer pays for one piece. An item
    that has to be given for it is free if one can find it, and otherwise comes to as
    much as the cheapest offer of it, over as many steps as it takes. If all offers of an
    item need it already, somebody may still get one from a chest: then it comes to what
    one would get for it, and making more of it must not be cheaper than that.
    """

    least: dict[str, Fraction] = {}
    offered = {offer["item"] for _, offer, _ in rows}

    def comes_to(offer: Mapping[str, Any]) -> Optional[Fraction]:
        # Everybody counts as a beginner, for whom all conditions hold.
        total = Fraction(0 if "free_up_to_player_level" in offer else offer["price"])
        for cost in offer.get("costs", ()):
            item = cost["item"]
            if item in offered and item not in lies_in_world:
                if item not in least:
                    return None  # Nobody can have it yet.
                total += least[item] * cost["count"]
        return total / offer.get("gives", 1)

    def search() -> None:
        # An amount that still falls after so many rounds needs itself.
        for _ in range(len(offered) + 1):
            lower = []
            for trader, offer, _ in rows:
                amount = comes_to(offer)
                if amount is not None and amount < least.get(offer["item"], amount + 1):
                    least[offer["item"]] = amount
                    lower.append(f"{offer['id']} of {trader}")
            if not lower:
                return
        raise ConversionError(f"offers that make more and more out of each other: {lower}")

    search()
    for item in offered - least.keys():
        least[item] = max(pays for _, offer, pays in rows if offer["item"] == item)
    search()
    for trader, offer, pays in rows:
        amount = comes_to(offer)
        if amount is not None and amount < pays:
            raise ConversionError(
                f"{trader}: {offer['id']} comes to {float(amount):g} for one piece,"
                f" but somebody pays {float(pays):g}"
            )


def trade_schema() -> dict[str, Any]:
    text, flag, integer = {"type": "string"}, {"type": "boolean"}, {"type": "integer"}
    needed = {"required": True}
    proto = {"type": "reference", "target": "proto"}
    group = {"type": "string", "values": list(rules().groups)}

    def several(fields: Mapping[str, Any]) -> dict[str, Any]:
        return {"type": "list", "items": {"type": "object", "fields": fields}}

    kinds = {one["kind"]: None for found in table().services.values() for one in found}
    service = {
        "kind": {"type": "string", "values": list(kinds), **needed},
        "name": {**text, **needed},
        "text": text,
        "spell": proto,
        "level": integer,
        "items": {"type": "string", "values": ["one", "all"]},
        "feeds_up_to": integer,
    }
    number = {"stock": integer, "stock_least": integer, "stock_most": integer}
    return {
        "offers": several(
            {
                "id": {**text, **needed},
                "item": proto,
                "fields": {"type": "json"},
                "spell": proto,
                "service": {"type": "object", "fields": service},
                "price": {**integer, **needed},
                "price_per_player_level": integer,
                "free_up_to_player_level": integer,
                "costs": several(
                    {"item": {**proto, **needed}, "named": text, "count": {**integer, **needed}}
                ),
                "gives": integer,
                **number,
                "if": schemas()["dialogue"]["openings"]["items"]["fields"]["if"],
            }
        ),
        "random_offers": several(
            {
                "id": {**text, **needed},
                "list": {"type": "reference", "target": "treasure_list", **needed},
                "level": {**integer, **needed},
                "times": {**integer, **needed},
                "has_no_artifacts": flag,
                "is_what_was_made": flag,
                **number,
            }
        ),
        "refills_every_seconds": integer,
        "buys": {
            "type": "object",
            "fields": {"groups": {"type": "list", "items": group}, "percent": integer},
        },
        "buys_items": several({"item": {**proto, **needed}, "price": {**integer, **needed}}),
    }
