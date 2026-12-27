"""Turn what people say, and the quests they give, into definitions.

Classic builds a talk from states that inherit from each other. Here every talk is
written out: the server picks the first opening whose conditions hold and works through
the steps of a topic. Conditions and effects have names, and each name has one meaning.
`docs/WORLD_DIALOGUE.md` describes them all.
"""

from __future__ import annotations

from collections import defaultdict
import re
from typing import AbstractSet, Any, Callable, Iterable, Mapping, NamedTuple, Optional, Sequence

from . import ConversionError
from .exits import Place
from .interfaces import Node, Part, Quest, Speaker, State, services, slug, speaker_id
from .source import LAYERS, Source, Thing, Values


Steps = list[dict[str, Any]]
SPELL_TYPE = "29"
EVENT_TYPE, QUEST_TYPE, BEACON_TYPE = "118", "120", "126"
HELLO = "hello"
USUAL = "usual"  # The talk of a state without a name.

# Services that are not converted yet. Only Python knows what they say.
WAITING = {
    "Guard.GuardStop": "guard_who_stops",
    "Thieves.ThievesBountyEraser": "bounty_eraser",
}
# Those that offer something in the trade window, with what builds on them.
TRADERS = (
    "Merchant.Seller",
    "Merchant.Buyer",
    "Merchant.SpellSeller",
    "Smith.Smith",
    "Temple.Temple",
)
# Parts of a talk that are heard when something happens in the trade window. A name
# that goes on, as in "bought_beer", is for that offer alone.
SAID_WHEN = {
    "::boughtitem": "bought",
    "::purchased_service": "bought",
    "::bought_spell": "bought",
    "::bought": "bought",  # Only with the name of an offer.
    "::solditem": "sold",
    "::fail_money": "too_little_money",
    "::fail_weight": "too_heavy",
    "::stockoutitem": "sold_out",
    "::buy_spell_known": "not_needed",
    "::not_needed": "not_needed",
}
# The window itself asks how many of what.
BY_THE_WINDOW = ("::buyitem", "::buy", "::sellitem", "::sell", "::noitem")
CAN_BUY = "::can_buy_"

PLACEHOLDERS = {
    "{activator.name}": "{player}",
    "{npc.name}": "{speaker}",
    "{self.gender}": "{mister_or_miss}",
    "{self.gender2}": "{sir_or_lady}",
    "{self.numtofinish}": "{missing}",
    "{self.buy_item.name}": "{item}",
    "{self.sell_item.name}": "{item}",
    "{self.buy_spell.name}": "{item}",
}
COLORS = re.compile(r"#[0-9a-f]{6}|[a-z]+")

CHECKS = {
    "quest_begun": ("quest",),
    "quest_completed": ("quest",),
    "quest_failed": ("quest",),
    "part_begun": ("quest", "part"),
    "part_completed": ("quest", "part"),
    "part_failed": ("quest", "part"),
    "part_has_all": ("quest", "part"),
    "part_misses": ("quest", "part", "count"),
    "carries": ("item", "named"),
    "knows_spell": ("spell",),
    "has_region_map": ("region",),
    "gender": ("gender",),
    "friend_of": ("faction",),
    "speaker_fights_player": (),
    "speaker_fights": (),
    "speaker_fights_a": ("race",),
    "event_option": ("option",),
    "has_offers": (),
    "speaker_uses_bow": (),
    # Only what `newcomers.json` adds.
    "can_choose_look": (),
    "has_chosen_look": (),
    # Only in triggers.
    "faces": ("direction",),
    "used_on": ("layer", "named", "tiles"),
}
EFFECTS = {
    "start_part": ("quest", "part"),
    "complete_part": ("quest", "part"),
    "fail_part": ("quest", "part"),
    "give": ("item", "count", "fields", "holds", "text"),
    "take": ("item", "named", "count"),
    "teach": ("spell", "text"),
    "give_region_map": ("region",),
    "send_to": ("plane", "layer", "x", "y", "sets_safe_place"),
    "cast": ("spell",),
    "attack_player": (),
    "use_beacon": ("beacon",),
    "say_aloud": ("text",),
    "say_aloud_one_of": ("texts",),
    "hint": ("text", "help", "seconds"),
    "close": (),
    "open_trade": (),
    # Only what `newcomers.json` adds.
    "tell_weather": ("forecast",),
    # Only in triggers.
    "change_item": ("fields",),
}

# After these, the same talk is still open.
HARMLESS = (None, "close", "hint", "say_aloud", "say_aloud_one_of", "open_trade")
# What starts a trigger, with the kind of event that Classic has for it.
WHEN = {"reach": "10", "use_item": "1", "pick_up": "5"}
DIRECTIONS = "north northeast east southeast south southwest west northwest".split()

# What the step `tell_weather` has one text for each: what comes, what there is, and its end.
FORECAST = "nothing rain snow storm fog now_rain now_snow now_storm now_fog ends stays".split()

PYTHON = "waits for step 4: Python code"
TYPED = "waits for step 4: a typed word"
SERVICE = "waits for step 4: a service"
WINDOW = "left out: the trade window asks it"
BROKEN = "broken: "
BY_SCRIPT = "waits for a trigger: only a script can give it"
LOST = "a quest item from a talk can be lost"
UNUSED = "nobody can hear it"
APARTMENT = "waits for step 4: an apartment"
LEFT_OUT = "left out: nothing uses it"


class TalkFinding(NamedTuple):
    """Something in an interface file that a person should look at."""

    kind: str
    file: str
    line: int
    place: str  # The speaker, state and topic, or the quest and part.
    reason: str


class _Method(NamedTuple):
    """A topic as one state writes it. `code` stands for Python in its place."""

    state: State
    node: Node
    code: bool = False


class Places(NamedTuple):
    """What a talk can point at in the world."""

    find: Callable[[str, int, int], Optional[Place]]  # By map path, x and y.
    is_solid: Callable[[Place], bool]
    regions: frozenset[str]
    help_topics: frozenset[str]
    factions: frozenset[str]


class Holder(NamedTuple):
    """Someone who talks, or a thing that a talk or quest is about."""

    place: str  # "/map 3,4", or "in guard_stop" for a definition.
    owner: Thing


class Container(NamedTuple):
    """Gives a player the items, or counts the kills, of one part of a quest."""

    place: str
    quest: str
    part: str
    what: str  # As in QUEST_USES.
    items: tuple[tuple[str, str], ...]  # Archetype and name.


class Uses(NamedTuple):
    """Where the world has something to do with talks and quests."""

    speakers: Mapping[str, list[Holder]]  # Who has each talk.
    beacons: Mapping[str, list[Holder]]
    containers: list[Container]
    items: frozenset[str]  # Everything that lies or is carried somewhere.
    goods: Mapping[str, set[str]]  # What the event with each talk carries.


QUEST_USES = {"1": "kill", "2": "item", "3": "one drop"}


def find_uses(source: Source, values: Values) -> Uses:
    speakers: dict[str, list[Holder]] = defaultdict(list)
    beacons: dict[str, list[Holder]] = defaultdict(list)
    containers: list[Container] = []
    items: set[str] = set()
    goods: dict[str, set[str]] = defaultdict(set)

    def walk(place: str, thing: Thing, around: tuple[Thing, ...]) -> None:
        items.add(thing.name)
        kind = values.get(thing, "type")
        if kind == EVENT_TYPE:
            owner = around[-1] if around else thing
            name = values.get(owner, "name") if around else None
            speaker = speaker_id(values.get(thing, "race") or "", name)
            if speaker:
                speakers[speaker].append(Holder(place, owner))
                goods[speaker].update(child.name for child in thing.children)
        elif kind == BEACON_TYPE:
            beacons[values.get(thing, "name") or ""].append(Holder(place, thing))
        elif kind == QUEST_TYPE and around:
            outer = around[-1]
            inside = values.get(outer, "type") == QUEST_TYPE
            what = QUEST_USES.get(values.get(thing, "sub_type") or "", "")
            inner = any(values.get(c, "type") == QUEST_TYPE for c in thing.children)
            if inside or (what != "one drop" and not inner):
                quest, part = (outer, thing) if inside else (thing, None)
                found = tuple(
                    (child.name, values.get(child, "name") or "")
                    for child in thing.children
                    if values.get(child, "type") != EVENT_TYPE
                )
                part_name = (values.get(part, "name") or "") if part else ""
                quest_name = values.get(quest, "name") or ""
                containers.append(Container(place, quest_name, part_name, what, found))
        for child in thing.children:
            walk(place, child, (*around, thing))

    for path, item in source.maps.items():
        for thing in item.things:
            place = f"/{path} {thing.get('x', '0')},{thing.get('y', '0')}"
            walk(place, thing, ())
    for name, prototype in source.prototypes.items():
        thing = Thing(name, (), None, ())
        if values.get(thing, "type") == EVENT_TYPE:
            walk(f"in {name}", thing, ())
        for child in prototype.children:
            walk(f"in {name}", child, (thing,))
    return Uses(speakers, beacons, containers, frozenset(items), goods)


class Dialogues:
    """All talks and quests as definitions, and what to look at by hand."""

    def __init__(
        self,
        speakers: Mapping[str, Speaker],
        quests: Mapping[str, Quest],
        values: Values,
        fields: Callable[[Thing], dict[str, Any]],
        places: Places,
        uses: Uses,
        treasure: frozenset[str],
        shops: Mapping[str, Sequence[str]] = {},
        given_by_triggers: AbstractSet[str] = frozenset(),
        comes_with: Callable[[Thing, Thing], bool] = lambda item, inside: False,
    ):
        self.speakers, self.quests = speakers, quests
        self.values, self.fields = values, fields
        self.places, self.uses = places, uses
        self.treasure = treasure  # What treasure lists give.
        # Who has a walk-in shop, and which topics besides the greeting offer its goods.
        self.shops = shops
        self.given_by_triggers = given_by_triggers
        # Whether an event inside an item is a trigger that all such items have.
        self.comes_with = comes_with
        self.found: dict[TalkFinding, None] = {}
        self.given: list[tuple[str, dict[str, Any], TalkFinding]] = []
        self.given_again: set[tuple[str, str]] = set()  # Item and name.
        self.quest_definitions = {
            quest.id: self._quest(quest) for quest in quests.values()
        }
        self.talks = {speaker.id: _Talk(self, speaker) for speaker in speakers.values()}
        self.definitions = {name: talk.definition() for name, talk in self.talks.items()}
        for speaker in speakers.values():
            if not uses.speakers.get(speaker.id):
                node = next(iter(speaker.states.values())).node
                self.find(UNUSED, speaker.file, node, speaker.id, "no character has this talk")
        for name in uses.speakers.keys() - speakers.keys():
            for holder in uses.speakers[name]:
                place, reason = f"{holder.owner.name} on {holder.place}", f"runs {name}"
                self.found[TalkFinding(BROKEN + "no such talk", "", 0, place, reason)] = None
        self._items_to_lose()
        self._items_to_find()

    @property
    def findings(self) -> tuple[TalkFinding, ...]:
        return tuple(sorted(self.found))

    def find(self, kind: str, file: str, node: Node, place: str, reason: str) -> None:
        self.found[TalkFinding(kind, "/" + file, node.line, place, reason)] = None

    def exists(self, node: Node, file: str) -> None:
        """Without this item, a condition or a quest would mean something else."""

        if node.get("arch") and node.get("arch") not in self.values.prototypes:
            raise ConversionError(f"{file}:{node.line}: no such item: {node.get('arch')}")

    def item(self, node: Node, file: str, place: str) -> Optional[Thing]:
        """Return the item a node names, or None if there is no such definition."""

        name = node.get("arch")
        if name and name not in self.values.prototypes:
            self.find(BROKEN + "no such item", file, node, place, name)
            return None
        return Thing(name or "", (), None, ())

    def _quest(self, quest: Quest) -> dict[str, Any]:
        fields: dict[str, Any] = {"name": quest.node.attributes["name"]}
        if quest.node.get("repeat"):
            if quest.node.get("repeat") != "1":
                raise ConversionError(f"{quest.file}: repeat is neither 1 nor missing")
            fields["can_be_repeated"] = True
            fields["repeat_after_seconds"] = int(quest.node.get("repeat_delay") or 0)
        fields["parts"] = [self._part(quest, part) for part in quest.parts.values()]
        return fields

    def _part(self, quest: Quest, part: Part) -> dict[str, Any]:
        node = part.node
        fields: dict[str, Any] = {"id": part.id, "name": node.get("name") or part.id}
        if part.inside:
            fields["inside"] = part.inside[-1]
        texts = [info.text for info in node.of("info")]
        items, kills = list(node.of("item")), list(node.of("kill"))
        if len(texts) != 1 or len(items) + len(kills) > 1:
            raise ConversionError(f"{quest.file}:{node.line}: unclear part {part.id}")
        fields["text"] = texts[0]
        for item in items:
            self.exists(item, quest.file)
            needs: dict[str, Any] = {"item": item.attributes["arch"].lower()}
            if item.get("name"):
                needs["named"] = item.get("name")
            needs["count"] = int(item.get("nrof") or 1)
            if item.get("keep"):
                needs["is_kept"] = True
            fields["needs_item"] = needs
        for kill in kills:
            fields["needs_kills"] = int(kill.get("nrof") or 1)
        return fields

    def _items_to_find(self) -> None:
        """Compare what quests need with what the world has for them."""

        ready = set()
        for box in self.uses.containers:
            quest = self.quests.get(box.quest)
            part = quest and quest.parts.get(box.part)
            place = f"{box.quest} / {box.part}"
            if not quest or not part:
                self.found[
                    TalkFinding(
                        BROKEN + "no such quest or part",
                        quest.file if quest else "",
                        quest.node.line if quest else 0,
                        place,
                        f"something on {box.place} belongs to it",
                    )
                ] = None
                continue
            wanted = "kill" if any(part.node.of("kill")) else "item"
            items = [(i.get("arch"), i.get("name")) for i in part.node.of("item")]
            good = box.what == wanted and (
                wanted == "kill"
                or any(
                    arch == item and name in (None, named)
                    for arch, name in items
                    for item, named in box.items
                )
            )
            if good:
                ready.add((quest.id, part.id))
            else:
                self.find(
                    BROKEN + "a quest does not count this",
                    quest.file,
                    part.node,
                    place,
                    f"{box.what or 'nothing'} on {box.place}",
                )
        given = {name for name, _, _ in self.given}
        for quest in self.quests.values():
            for part in quest.parts.values():
                place = f"{quest.id} / {part.id}"
                for node in part.node.of("kill"):
                    if (quest.id, part.id) not in ready:
                        reason = "nothing in the world counts for it"
                        self.find(BROKEN + "cannot be done", quest.file, node, place, reason)
                for node in part.node.of("item"):
                    arch = node.attributes["arch"]
                    if (quest.id, part.id) not in ready and arch not in (
                        given | self.uses.items | self.treasure | self.given_by_triggers
                    ):
                        reason = f"no map, treasure or talk gives {arch}"
                        self.find(BY_SCRIPT, quest.file, node, place, reason)

    def title(self, proto: str, own: Mapping[str, Any]) -> str:
        """Return the name of an item that a talk gives."""

        return own.get("name") or self.values.get(Thing(proto, (), None, ()), "name") or proto

    def trades(self, speaker: str) -> set[str]:
        """Return the kinds of trade that Classic's script of a speaker has."""

        return self.bases_of(speaker) & set(TRADERS)

    def bases_of(self, speaker: str) -> set[str]:
        """Return the services on which the talk of a speaker builds."""

        found: set[str] = set()

        def add(bases: Iterable[str]) -> None:
            for base in bases:
                if base in services():
                    found.add(base)
                    add(services()[base].bases)

        for state in self.speakers[speaker].states.values():
            add(state.bases)
        return found

    def _items_to_lose(self) -> None:
        """List items that a talk gives once, that count later and that can be dropped."""

        sold = {
            item
            for name in self.definitions
            if "Merchant.Seller" in self.trades(name)
            for item in self.uses.goods.get(name, ())
        }
        wanted: list[tuple[str, Optional[str], str]] = []  # Item, name and why.
        for quest, definition in self.quest_definitions.items():
            for part in definition["parts"]:
                needs = part.get("needs_item")
                if needs:
                    why = f"{quest} / {part['id']} needs it"
                    wanted.append((needs["item"], needs.get("named"), why))
        for name, definition in self.definitions.items():
            for step in _all_steps(definition):
                for use in (step, *step.get("if", ())):
                    if use.get("do") == "take" or use.get("check") == "carries":
                        if "item" in use:
                            why = f"{name} asks for it"
                            wanted.append((use["item"], use.get("named"), why))
        for proto, own, finding in self.given:
            of_kind = Thing(proto, (), None, ())
            title = self.title(proto, own)
            if (proto, title) in self.given_again or (proto in sold and not own):
                continue  # A player who lost it can have another.

            def is_set(name: str, classic: str) -> bool:
                return own.get(name, self.values.get(of_kind, classic) == "1")

            why = next(
                (
                    why
                    for item, named, why in wanted
                    if item == proto.lower() and named in (None, title)
                ),
                None,
            )
            if is_set("is_quest_item", "quest_item"):
                why = why or "it is marked as a quest item"
            if why and not is_set("cannot_be_dropped", "no_drop"):
                gone = is_set("vanishes_when_dropped", "startequip")
                how = "vanishes" if gone else "is left behind"
                reason = f"{title}: {why}, and it {how} if dropped"
                self.found[finding._replace(reason=reason)] = None


def _all_steps(definition: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
    """Return openings, steps, cases and the steps in cases."""

    yield from definition["openings"]
    for topic in definition["topics"]:
        yield from all_steps(topic)


def all_steps(topic: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
    """Return the steps of a topic, its cases and the steps in cases."""

    for step in topic["steps"]:
        yield step
        for case in step.get("choose", ()):
            yield case
            yield from case["steps"]


class _Talk:
    """Writes out one speaker."""

    def __init__(self, all_talks: Dialogues, speaker: Speaker):
        self.all, self.speaker = all_talks, speaker
        self.values = all_talks.values
        self.quest = speaker.quest
        self.holders = all_talks.uses.speakers.get(speaker.id, [])
        self.keeps_shop = speaker.id in all_talks.shops
        self.states = dict(speaker.states)
        if self.keeps_shop and not all_talks.trades(speaker.id):
            # Whoever gets a shop talks about buying as other merchants do.
            for name, state in speaker.states.items():
                if not state.bases:
                    self.states[name] = state._replace(bases=("Merchant.Seller",))
        self.methods = {name: self._methods(s) for name, s in self.states.items()}
        self.orders: dict[str, tuple[str, ...]] = {}
        classes: dict[str, type] = {}
        for state in self.states.values():
            # Python itself says in which order the states are asked.
            bases = tuple(self._class(classes, base) for base in state.bases)
            try:
                made = type(state.name, bases, {})
            except TypeError as error:
                raise ConversionError(f"{speaker.file}:{state.node.line}: {error}") from None
            classes[state.name] = made
            self.orders[state.name] = tuple(c.__name__ for c in made.__mro__ if c is not object)
        self.topics: dict[str, list[dict[str, Any]]] = {}
        self.reached: set[tuple[str, str]] = set()

    def _class(self, classes: dict[str, type], name: str) -> type:
        if name not in classes:
            bases: tuple[type, ...] = ()
            if name in services():
                service = services()[name]
                self.methods[name] = self._methods(service)
                bases = tuple(self._class(classes, base) for base in service.bases)
            elif "." in name and name not in WAITING:
                raise ConversionError(f"{self.speaker.file}: unknown service {name}")
            classes[name] = type(name, bases, {})
        return classes[name]

    def _find(self, kind: str, node: Node, state: State, topic: str, reason: str) -> None:
        place = " / ".join(filter(None, (self.speaker.id, state.name, topic)))
        self.all.find(kind, self.speaker.file, node, place, reason)

    def _refuse(self, node: Node, what: str) -> ConversionError:
        return ConversionError(f"{self.speaker.file}:{node.line}: {what}")

    # Which topics there are.

    def _methods(self, state: State) -> dict[str, _Method]:
        """Return the topics of a state. "::x" is a part of others, "/x" typed only."""

        found: dict[str, _Method] = {}

        def add(name: str, method: _Method) -> None:
            if name in found and not method.code:
                raise self._refuse(method.node, f"a second topic {name}")
            found[name] = method

        for node in state.node.children:
            if node.tag == "code":
                names = re.findall(r"^def dialog_(\w+)\(self\):", node.text, re.M)
                if not names or len(names) != len(re.findall(r"^\S", node.text, re.M)):
                    raise self._refuse(node, "code that is more than topics")
                for name in names:
                    add(name, _Method(state, node, True))
                    self._find(PYTHON, node, state, name, "Python decides what this topic does")
            elif node.tag == "dialog":
                name, regex = node.get("name"), node.get("regex")
                if not name and not (regex and node.get("inherit")):
                    raise self._refuse(node, "a topic without a name")
                if not name:
                    if node.children:
                        raise self._refuse(node, "Classic ignores what is in here")
                    continue
                key = name.replace(" ", "_")
                if key != key.lower():
                    raise self._refuse(node, "nobody can reach a topic with capitals")
                add("/" + key if regex else key, _Method(state, node))
        return found

    def _typed(self, order: Sequence[str]) -> list[tuple[list[str], str]]:
        """Return the words of a talk that can be typed, each with its topic.

        Classic takes them from the first state that has any.
        """

        for name in order:
            found = []
            state = self.speaker.states.get(name)
            for node in state.node.of("dialog") if state else ():
                regex = node.get("regex")
                if regex:
                    target = node.get("name") or node.attributes["inherit"]
                    key = target.replace(" ", "_")
                    words = self._words(node, regex)
                    found.append((words, "/" + key if node.get("name") else key))
                    self._find(TYPED, node, state, target, ", ".join(words))
            if found:
                return found
        return []

    def _words(self, node: Node, regex: str) -> list[str]:
        """Classic asks whether the text begins with one of these, in any case."""

        inner = regex[1:-1] if re.fullmatch(r"\(.*[^\\]\)", regex) else regex
        words = [re.sub(r"\\([()])", r"\1", word) for word in inner.split("|")]
        if not all(re.fullmatch(r"[a-z0-9' ]+|\([a-z0-9]+\)", word) for word in words):
            raise self._refuse(node, f"unclear words: {regex}")
        return words

    def _lookup(self, order: Sequence[str], key: str) -> Optional[_Method | str]:
        """Return the first state's version of a topic, or the service that has it."""

        for name in order:
            if name in WAITING:
                if key == HELLO or key.startswith("::"):
                    return WAITING[name]
            elif key in self.methods[name]:
                return self.methods[name][key]
        return None

    # The talk as a whole.

    def definition(self) -> dict[str, Any]:
        openings, talks = [], {}
        for conditions, state, part in self._openings():
            opening: dict[str, Any] = {"if": conditions} if conditions else {}
            if state is not None:
                name = state.name or USUAL
                if name not in talks:
                    talks[name] = self._topics(state, part)
                same = next(n for n in talks if n == name or talks[n] == talks[name])
                opening["talk"] = same
                service = self._service_of(state)
                if service:
                    opening["service"] = service
            openings.append(opening)
        used = {opening.get("talk") for opening in openings}
        topics = [
            {"talk": name, **topic}
            for name, found in talks.items()
            if name in used
            for topic in found
        ]
        self._unheard(openings)
        self._answers_lead_somewhere(topics)
        result: dict[str, Any] = {}
        if self.quest:
            result["quest"] = self.quest.id
        return {**result, "openings": openings, "topics": topics}

    def _openings(self) -> list[tuple[list[dict[str, Any]], Optional[State], Optional[Part]]]:
        """Return when each state is used, in the order in which Classic asks."""

        states = self.states
        usual = states.get("")
        result: list[tuple[list[dict[str, Any]], Optional[State], Optional[Part]]] = []
        for state in states.values():
            if state.node.get("property_id"):
                reason = state.node.attributes["property_id"]
                self._find(APARTMENT, state.node, state, "", reason)
            blocks = list(state.node.of("and"))
            if len(blocks) > 1:
                raise self._refuse(blocks[1], "a second condition for a state")
            for block in blocks:
                if any(c.tag not in ("check", "ncheck", "or") for c in block.children):
                    raise self._refuse(block, "more than conditions")
                for conditions in self._conditions(block, state, state.part):
                    result.append((conditions, state, state.part))
        if self.quest:
            quest = self.quest
            ends = [("completed", "quest_completed")]
            if any(True for _ in within(quest.node, "action", "fail")):
                ends.append(("failed", "quest_failed"))
            for name, check in ends:
                state = states.get(name, usual)
                result.append(([{"check": check, "quest": quest.id}], state, None))
                if state is None:
                    first = next(iter(states.values()))
                    self._find(
                        "silent",
                        first.node,
                        first,
                        "",
                        f"says nothing once the quest has {check.removeprefix('quest_')}",
                    )
            # The parts are asked as they lie in each other.
            for part in _in_order(quest):
                for what, part_id in part:
                    state = states.get(f"{what}_{part_id}")
                    if state:
                        here = quest.parts[part_id]
                        result.append((self._part_state(what, here), state, here))
        if usual:
            result.append(([], usual, None))
        return result

    def _part_state(self, what: str, part: Part) -> list[dict[str, Any]]:
        assert self.quest

        def check(name: str, holds: bool = True, of: str = part.id) -> dict[str, Any]:
            made = {"check": name, "quest": self.quest.id, "part": of}  # type: ignore[union-attr]
            return made if holds else {**made, "not": True}

        around = [check("part_begun", of=name) for name in part.inside]
        needs = any(True for tag in ("item", "kill") for _ in part.node.of(tag))
        if what == "need_start":
            return [*around, check("part_begun", False)]
        if what == "need_complete_before_start":
            return [*around, check("part_begun", False), check("part_has_all")]
        if what == "need_finish":
            return [
                *around,
                check("part_begun"),
                check("part_has_all", False),
                check("part_completed", False),
            ]
        # Without needs a part has all that it needs from the start.
        return [
            *around,
            check("part_begun"),
            *([check("part_has_all")] if needs else []),
            check("part_completed", False),
            check("part_failed", False),
        ]

    def _unheard(self, openings: Sequence[Mapping[str, Any]]) -> None:
        opened = {state.name for _, state, _ in self._openings() if state}
        inherited = {base for name in opened for base in self.orders[name]}
        for state in self.speaker.states.values():
            if state.name not in inherited:
                self._find(UNUSED, state.node, state, "", "no opening uses this state")

    def _topics(self, state: State, part: Optional[Part]) -> list[dict[str, Any]]:
        order = self.orders[state.name]
        typed = self._typed(order)
        keys = [HELLO] if self._lookup(order, HELLO) else []
        if not keys:
            self._find("silent", state.node, state, HELLO, "has no greeting")
        for name in order:
            for key in self.methods.get(name, ()):
                if not key.startswith("::") and key not in keys:
                    keys.append(key)
        for name in order:
            if name in WAITING:
                self._find(SERVICE, state.node, state, "", f"what the {WAITING[name]} says")
        self.parts: dict[str, dict[str, Any]] = {}
        result = []
        ids = {}
        for key in keys:
            words = [word for found, target in typed if target == key for word in found]
            made = {"id": key.lstrip("/").replace("_", " ")}
            if made["id"] in ids.values():
                raise self._refuse(state.node, f"two topics {made['id']}")
            ids[key] = made["id"]
            if words:
                made["typed"] = words
            result.append({**made, **self._topic(state, part, order, key)})
        if self._trades(order):
            self._add_trade(state, part, order, result, ids)
        done: set[str] = set()
        while self.parts.keys() - done:
            for key in sorted(self.parts.keys() - done):
                done.add(key)
                name = key[2:].replace("_", " ")
                if name in ids.values():
                    raise self._refuse(state.node, f"two topics {name}")
                result.append(
                    {"id": name, "is_part": True, **self._topic(state, part, order, key)}
                )
        # A click goes the same way as a typed word in Classic.
        for topic in result:
            for step in _all_steps({"openings": (), "topics": [topic]}):
                if "leads_to" in step and "with" not in step:
                    target = step["leads_to"]
                    for words, key in typed:
                        if any(target.startswith(word) for word in words):
                            step["leads_to"] = ids[key]
                            break
                    else:
                        if "/" + target.replace(" ", "_") in keys:
                            raise self._refuse(state.node, f"{target} is only for typing")
        self._order_does_not_matter(state, result)
        return result

    def _trades(self, order: Sequence[str]) -> bool:
        return any(name in TRADERS for name in order)

    def _add_trade(self, state: State, part, order, result, ids) -> None:
        """Say what goes with the trade window, which replaces Classic's questions."""

        opens = [{"do": "open_trade"}]
        for topic in result:
            shown = self.all.shops.get(self.speaker.id, ())
            if topic["id"] == HELLO and self.keeps_shop or topic["id"] in shown:
                if opens[0] not in topic["steps"]:
                    topic["steps"].extend(opens)
        wanted = {
            step["leads_to"]
            for step in _all_steps({"openings": (), "topics": result})
            if "leads_to" in step and "with" not in step
        }
        for target in sorted(wanted - set(ids.values())):
            # Classic goes straight to the question about one of the goods.
            if target.startswith("buy "):
                ids[target] = target
                result.append({"id": target, "steps": list(opens)})
        # Not every part of a quest leads to the trade that its state builds on.
        is_open = any(opens[0] in topic["steps"] or "is_incomplete" in topic for topic in result)
        seen = set()
        for name in order:
            for key, method in self.methods.get(name, {}).items():
                if key in seen or not key.startswith("::"):
                    continue
                seen.add(key)
                when, offer = said_when(key)
                if when and is_open:
                    made = {"id": key[2:].replace("_", " "), "said_when": when}
                    if offer:
                        made["offer"] = offer
                    found = self._topic(state, part, order, key)
                    if found["steps"]:
                        ids[key] = made["id"]
                        result.append({**made, **found})
                elif name not in services() and any(
                    key == asked or key.startswith(asked + "_") for asked in BY_THE_WINDOW
                ):
                    self._find(WINDOW, method.node, method.state, key, "before a purchase")

    def may_buy(self, arch: str) -> list[dict[str, Any]]:
        """Return the conditions under which these goods are offered."""

        found = []
        for name, state in self.states.items():
            order = self.orders[name]
            if self._trades(order):
                method = self._lookup(order, f"{CAN_BUY}{arch.lower()}")
                if method is None:
                    found.append([])
                    continue
                assert isinstance(method, _Method)
                blocks = list(method.node.of("and"))
                if len(blocks) != 1 or len(method.node.children) != 1:
                    raise self._refuse(method.node, "unclear when it can be bought")
                ways = self._conditions(blocks[0], state, state.part)
                if len(ways) != 1 or len(list(blocks[0].of("check"))) != len(blocks[0].children):
                    raise self._refuse(method.node, "unclear when it can be bought")
                found.append(ways[0])
        if any(one != found[0] for one in found):
            raise self._refuse(state.node, f"{arch} can be bought in different ways")
        return found[0] if found else []

    # One topic.

    def _topic(
        self, state: State, part: Optional[Part], order: Sequence[str], key: str
    ) -> dict[str, Any]:
        method = self._lookup(order, key)
        if method is None:
            raise self._refuse(state.node, f"no topic {key}")
        made: dict[str, Any] = {}
        builder = _Steps(self, state, part, order)
        steps = builder.of(method, key)
        if isinstance(method, _Method) and not method.code:
            attributes = method.node.attributes
            unknown = attributes.keys() - {"name", "regex", "inherit", "title", "icon"}
            if unknown or attributes.get("icon") not in (None, "player"):
                raise self._refuse(method.node, "an unknown picture or setting of a topic")
            if "title" in attributes:
                made["title"] = attributes["title"]
            if "icon" in attributes:
                made["shows_player"] = True
        if builder.incomplete:
            made["is_incomplete"] = True
        return {**made, "steps": steps}

    def _conditions(
        self, block: Node, state: State, part: Optional[Part]
    ) -> list[list[dict[str, Any]]]:
        """Return the ways in which a block can hold; one of them is enough."""

        ways: list[list[dict[str, Any]]] = [[]]
        for node in block.children:
            if node.tag in ("check", "ncheck"):
                found = self._checks(node, state, part)
                if node.tag == "ncheck":
                    if len(found) != 1:
                        raise self._refuse(node, "more than one thing that must not be")
                    found = [{**found[0], "not": True}]
                ways = [way + found for way in ways]
            elif node.tag == "or":
                if any(child.tag not in ("check", "ncheck") for child in node.children):
                    raise self._refuse(node, "a block inside another")
                each = [
                    way
                    for child in node.children
                    for way in self._conditions(
                        Node("and", {}, child.line, [child], []), state, part
                    )
                ]
                ways = [way + other for way in ways for other in each]
            elif node.tag == "and":
                raise self._refuse(node, "a block inside another")
        return ways

    def _checks(self, node: Node, state: State, part: Optional[Part]) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        for child in node.children:
            if child.tag != "object" or child.attributes.keys() - {"arch", "name"}:
                raise self._refuse(child, "an unknown condition")
            self.all.exists(child, self.speaker.file)
            item = child.get("arch")
            if item and self._type(item) == SPELL_TYPE:
                found.append({"check": "knows_spell", "spell": item.lower()})
            else:
                check: dict[str, Any] = {"check": "carries"}
                if item:
                    check["item"] = item.lower()
                if child.get("name"):
                    check["named"] = child.get("name")
                found.append(check)
        for name, value in node.attributes.items():
            if name in ("started", "finished", "completed", "failed"):
                check = {
                    "started": "part_begun",
                    "finished": "part_has_all",
                    "completed": "part_completed",
                    "failed": "part_failed",
                }[name]
                found.append({"check": check, **self.part_of(node, value)})
            elif name == "for_sale":
                found.append({"check": "has_offers"})
            elif name == "uses_bow":
                found.append({"check": "speaker_uses_bow"})
            elif name == "num2finish" and part and self.quest:
                misses = {"check": "part_misses", "quest": self.quest.id, "part": part.id}
                found.append({**misses, "count": int(value)})
            elif name == "options":
                found.append({"check": "event_option", "option": value})
            elif name == "enemy" and value in ("player", "any"):
                who = "speaker_fights_player" if value == "player" else "speaker_fights"
                found.append({"check": who})
            elif name == "enemy_race":
                found.append({"check": "speaker_fights_a", "race": value})
            elif name == "gender" and value in ("male", "female"):
                found.append({"check": "gender", "gender": value})
            elif name == "faction_friend":
                self.known(node, state, "faction", value, self.all.places.factions)
                found.append({"check": "friend_of", "faction": value.lower()})
            elif name == "region_map":
                self.known(node, state, "region", value, self.all.places.regions)
                found.append({"check": "has_region_map", "region": value})
            else:
                raise self._refuse(node, f"an unknown condition: {name} {value}")
        if not found:
            raise self._refuse(node, "a condition without content")
        return found

    def known(self, node: Node, state: State, what: str, name: str, among) -> None:
        if name not in among:
            self._find(f"{BROKEN}no such {what}", node, state, "", name)

    def part_of(self, node: Node, value: str) -> dict[str, Any]:
        """Understand "part" or "around::part"."""

        *inside, name = value.split("::")
        part = self.quest and self.quest.parts.get(name)
        if not self.quest or not part or part.inside != tuple(inside):
            raise self._refuse(node, f"no part {value} of this quest")
        return {"quest": self.quest.id, "part": name}

    def _type(self, name: str) -> Optional[str]:
        return self.values.get(Thing(name, (), None, ()), "type")

    # Checks of the finished talk.

    def _state_of(self, topic: Mapping[str, Any]) -> State:
        return self.states["" if topic["talk"] == USUAL else topic["talk"]]

    def _service_of(self, state: State) -> Optional[str]:
        return next((WAITING[n] for n in self.orders[state.name] if n in WAITING), None)

    def _answers_lead_somewhere(self, topics: Sequence[Mapping[str, Any]]) -> None:
        there = defaultdict(set)
        for topic in topics:
            if not topic.keys() & {"is_part", "said_when"}:
                there[topic["talk"]].add(topic["id"])
        everywhere = set().union(*there.values()) if there else set()
        led_to = {HELLO}
        for topic in topics:
            steps = list(_all_steps({"openings": (), "topics": [topic]}))
            # What happens in a topic can open another talk, which then has the answer.
            changes = any(
                step.get("do") not in HARMLESS
                or "go_on_with" in step
                for step in steps
            ) or topic.get("is_part")
            for step in steps:
                if "leads_to" not in step or "with" in step:
                    continue
                target = step["leads_to"]
                led_to.add(target)
                if target not in (everywhere if changes else there[topic["talk"]]):
                    state = self._state_of(topic)
                    # A service understands words of its own.
                    service = self._service_of(state)
                    self._find(
                        SERVICE if service else BROKEN + "an answer leads nowhere",
                        state.node,
                        state,
                        topic["id"],
                        f"{step['answer']!r} leads to {target}",
                    )
        for topic in topics:
            if topic["id"] not in led_to and not topic.keys() & {"is_part", "said_when", "typed"}:
                state = self._state_of(topic)
                reason = "no answer leads here, a player has to type it"
                self._find(TYPED, state.node, state, topic["id"], reason)

    def _order_does_not_matter(self, state: State, topics: Sequence[Mapping[str, Any]]) -> None:
        """Conditions of a topic must not depend on what the same topic does.

        Then the server can look at all of them first and do everything together.
        """

        parts = {topic["id"]: topic for topic in topics if topic.get("is_part")}

        def go(steps: Iterable[Mapping[str, Any]], changed: set[str]) -> None:
            for step in steps:
                if "choose" in step:
                    before = set(changed)
                    for case in step["choose"]:
                        for check in case.get("if", ()):
                            if self._touched(check) & before:
                                raise self._refuse(
                                    state.node, f"{check} depends on what the topic did before"
                                )
                        inner = set(before)
                        go(case["steps"], inner)
                        changed |= inner
                elif "go_on_with" in step:
                    go(parts[step["go_on_with"]]["steps"], changed)
                elif "do" in step:
                    changed |= self._touched(step)

        for topic in topics:
            if not topic.get("is_part"):
                go(topic["steps"], set())

    def _touched(self, step: Mapping[str, Any]) -> set[str]:
        """Name what a condition looks at, or an effect changes."""

        found = {f"{k} {step[k]}" for k in ("item", "spell", "region") if k in step}
        if "part" in step:
            found.add(f"part {step['part']}")
            assert self.quest
            for item in self.quest.parts[step["part"]].node.of("item"):
                found.add(f"item {item.attributes['arch'].lower()}")
        return found


def within(node: Node, tag: str, attribute: str) -> Iterable[Node]:
    if node.tag == tag and node.get(attribute):
        yield node
    for child in node.children:
        yield from within(child, tag, attribute)


def _in_order(quest: Quest) -> Iterable[list[tuple[str, str]]]:
    """Return which state of which part Classic asks for, one after the other."""

    def go(inside: tuple[str, ...]) -> Iterable[list[tuple[str, str]]]:
        for part in quest.parts.values():
            if part.inside == inside:
                before = ("need_complete_before_start", "need_start", "need_finish")
                yield [(what, part.id) for what in before]
                yield from go((*inside, part.id))
                yield [("need_complete", part.id)]

    return go(())


class _Steps:
    """Turns the content of a topic into steps, in the order of the file."""

    def __init__(self, talk: _Talk, state: State, part: Optional[Part], order: Sequence[str]):
        self.talk, self.state, self.part, self.order = talk, state, part, order
        self.incomplete = False
        self.doing: list[tuple[str, str]] = []

    def of(self, method: _Method | str, key: str) -> Steps:
        """Write out one state's version of a topic, with what it inherits."""

        if isinstance(method, str):
            if key == HELLO:
                return [{"service": "greeting"}]
            raise ConversionError(f"{self.talk.speaker.id}: unknown part {key} of a service")
        mark = method.state.name, key
        if mark in self.doing:
            raise self.talk._refuse(method.node, f"{key} contains itself")
        self.doing.append(mark)
        if method.code:
            self.incomplete = True
            inherited = self._inherited(method, key)
            steps = self.of(inherited, key) if inherited else []
        else:
            steps = self._dialog(method, key)
        self.doing.pop()
        return steps

    def _inherited(self, method: _Method, key: str) -> Optional[_Method | str]:
        after = self.order[self.order.index(method.state.name) + 1 :]
        return self.talk._lookup(after, key)

    def _dialog(self, method: _Method, key: str) -> Steps:
        node = method.node
        wanted = (node.get("inherit") or key.lstrip("/")).replace(" ", "_")

        def inherit() -> Steps:
            # Without a base, or in a part of others, Classic asks all states again.
            if method.state.bases and not key.startswith("::"):
                found = self._inherited(method, wanted)
            else:
                found = self.talk._lookup(self.order, wanted)
            if found is None:
                raise self.talk._refuse(node, f"nothing to inherit for {wanted}")
            return self.of(found, wanted)

        steps = self._content(node, method, inherit, nested=False, closed=[False])
        if node.get("inherit") and not any(not n.get("name") for n in node.of("inherit")):
            steps = inherit() + steps
        return steps

    def _content(
        self, parent: Node, method: _Method, inherit, *, nested: bool, closed: list[bool]
    ) -> Steps:
        steps: Steps = []
        after_block = False  # Blocks that follow each other are cases of one choice.
        for node in parent.children:
            if node.tag == "and":
                conditions = self.talk._conditions(node, self.state, self.part)
                inside = self._content(node, method, inherit, nested=True, closed=closed)
                if nested or not inside:
                    raise self.talk._refuse(node, "a block inside another, or without content")
                if not after_block:
                    if conditions == [[]]:
                        raise self.talk._refuse(node, "the first case needs a condition")
                    steps.append({"choose": []})
                for way in conditions:
                    steps[-1]["choose"].append(
                        {**({"if": way} if way else {}), "steps": inside}
                    )
            elif node.tag not in ("check", "ncheck", "or"):
                if nested and (node.tag == "choice" or node.tag == "say" and node.children):
                    raise self.talk._refuse(node, "a random text in a case, not in its own topic")
                if nested and node.tag == "inherit":
                    name = (node.get("name") or "").replace(" ", "_")
                    if not name.startswith("::"):
                        raise self.talk._refuse(node, "a whole topic inside a case")
                    if self.talk._lookup(self.order, name) is None:
                        raise self.talk._refuse(node, f"no topic {name}")
                    self.talk.parts[name] = {}
                    steps.append({"go_on_with": name[2:].replace("_", " ")})
                else:
                    steps.extend(self._step(node, method, inherit, closed))
            after_block = node.tag == "and"
        return steps

    def _step(self, node: Node, method: _Method, inherit, closed: list[bool]) -> Steps:
        talk, get = self.talk, node.get
        if node.tag == "message":
            return self._message(node, method, closed[0])
        if node.tag == "choice":
            texts = [self._text(child, child.text) for child in node.children]
            return [{"say_one_of": texts}]
        if node.tag == "inherit":
            name = (get("name") or "").replace(" ", "_")
            if not name:
                return inherit()
            found = talk._lookup(self.order, name)
            if found is None:
                raise talk._refuse(node, f"no topic {name}")
            return self.of(found, name)
        if node.tag == "response":
            return self._answer(node, method)
        if node.tag == "say" and node.children:
            texts = [self._raw(child, child.text) for child in node.children[0].children]
            return [{"do": "say_aloud_one_of", "texts": texts}]
        if node.tag == "say":
            return [{"do": "say_aloud", "text": self._raw(node, node.text)}]
        if node.tag == "trade":
            return [{"do": "open_trade"}]
        if node.tag == "close":
            closed[0] = True
            return [{"do": "close"}]
        if node.tag == "notification":
            return [self._hint(node, method)]
        if node.tag == "object":
            return self._object(node, method, closed[0])
        if node.tag == "action":
            return self._action(node, method)
        raise talk._refuse(node, f"unknown: <{node.tag}>")

    def _raw(self, node: Node, text: str) -> str:
        """Return a text in which Classic replaces nothing."""

        if not text.strip() or "{" in text or "}" in text:
            raise self.talk._refuse(node, "an empty text, or one with a name in it")
        return text

    def _text(self, node: Node, text: str) -> str:
        rest = re.sub(r"\{[^{}]*\}", lambda m: "" if m[0] in PLACEHOLDERS else m[0], text)
        self._raw(node, rest or text)
        return re.sub(r"\{[^{}]*\}", lambda m: PLACEHOLDERS[m[0]], text)

    def _message(self, node: Node, method: _Method, closed: bool) -> Steps:
        text = node.text.strip()
        # Once the window is closed the text goes to the messages, as it stands.
        step = {"tell": self._raw(node, text)} if closed else {"say": self._text(node, text)}
        color = (node.get("color") or "").lower()
        if color:
            if not COLORS.fullmatch(color):
                raise self.talk._refuse(node, f"unknown color {color}")
            step["color"] = color
        if "{missing}" in text.replace("{self.numtofinish}", "{missing}"):
            if not self.part or not self.talk.quest:
                raise self.talk._refuse(node, "nothing can be missing here")
            step.update(quest=self.talk.quest.id, part=self.part.id)
        steps: Steps = [step]
        for child in node.children:
            if child.tag != "object" or child.attributes.keys() - {"arch", "message"}:
                raise self.talk._refuse(child, "an unknown thing to show")
            thing = self._carried(child, method)
            if thing:
                shown: dict[str, Any] = {"show": thing.name.lower()}
                own = self.talk.all.fields(thing).get("name")
                text = child.get("message") or own
                steps.append({**shown, **({"text": self._raw(child, text)} if text else {})})
        return steps

    def _answer(self, node: Node, method: _Method) -> Steps:
        unknown = node.attributes.keys() - {
            "message", "destination", "action", "npc", "property_action_id"
        }
        target, action = node.get("destination"), node.get("action")
        if unknown or action not in (None, "close") or bool(target) == bool(action):
            raise self.talk._refuse(node, "an unclear answer")
        step: dict[str, Any] = {"answer": self._raw(node, node.attributes["message"])}
        if target:
            step["leads_to"] = target.lower().replace("_", " ")
        if node.get("npc"):
            folder = self.talk.speaker.id.rpartition(".")[0]
            other = f"{folder}.{slug(node.attributes['npc'])}"
            step["with"] = other
            speaker = self.talk.all.speakers.get(other)
            topics = speaker and {
                (n.get("name") or "").lower()
                for state in speaker.states.values()
                for n in state.node.of("dialog")
            }
            if not topics or step.get("leads_to") not in topics:
                reason = f"{other} knows no {target}"
                self._report(BROKEN + "an answer leads nowhere", node, method, reason)
                if not speaker:
                    self.incomplete = True
                    return []
        if node.get("property_action_id"):
            self._report(APARTMENT, node, method, node.attributes["property_action_id"])
        return [step]

    def _report(self, kind: str, node: Node, method: _Method, reason: str) -> None:
        name = method.node.get("name") or ""
        self.talk._find(kind, node, method.state, name, reason)

    def _hint(self, node: Node, method: _Method) -> dict[str, Any]:
        match = re.fullmatch(r"/help (\w+)", node.get("action") or "")
        if not match or node.attributes.keys() != {"action", "message", "delay", "shortcut"}:
            raise self.talk._refuse(node, "an unknown hint")
        if match[1] not in self.talk.all.places.help_topics:
            self._report(BROKEN + "no such help", node, method, match[1])
        if int(node.attributes["delay"]) % 1000:
            raise self.talk._refuse(node, "a hint for a part of a second")
        shortcut = node.attributes["shortcut"]
        self._report(LEFT_OUT, node, method, f"the key {shortcut} of Classic's client")
        return {
            "do": "hint",
            "text": self._raw(node, node.attributes["message"]),
            "help": match[1],
            "seconds": int(node.attributes["delay"]) // 1000,
        }

    def _carried(self, node: Node, method: _Method) -> Optional[Thing]:
        """Return the thing that everyone with this talk carries for it."""

        arch, name = node.get("arch"), node.get("name")
        values = self.talk.values
        if arch and self.talk.all.item(node, self.talk.speaker.file, self.talk.speaker.id) is None:
            return None
        found: list[Thing] = []
        for holder in self.talk.holders:
            thing = next(
                (
                    child
                    for child in holder.owner.children
                    if (not arch or child.name == arch)
                    and (not name or values.get(child, "name") == name)
                ),
                None,
            )
            if thing is None:
                self._report(
                    BROKEN + "the speaker does not carry it",
                    node,
                    method,
                    f"{arch or name}, {holder.owner.name} on {holder.place}",
                )
                return None
            found.append(thing)
        if not found:
            return Thing(arch, (), None, ()) if arch else None
        if any(thing != found[0] for thing in found):
            raise self.talk._refuse(node, "speakers carry different things")
        return found[0]

    def _object(self, node: Node, method: _Method, closed: bool) -> Steps:
        talk, get = self.talk, node.get
        if node.attributes.keys() - {"arch", "name", "message", "nrof", "remove"}:
            raise talk._refuse(node, "an unknown setting of an item")
        arch, count = get("arch"), int(get("nrof") or 0)
        if get("remove"):
            if not arch or talk.all.item(node, talk.speaker.file, talk.speaker.id) is None:
                self.incomplete = True
                return []
            step = {"do": "take", "item": arch.lower()}
            if get("name"):
                step["named"] = get("name")
            return [{**step, "count": int(node.attributes["remove"])}]
        if count:
            if not arch or talk.all.item(node, talk.speaker.file, talk.speaker.id) is None:
                self.incomplete = True
                return []
            thing: Optional[Thing] = Thing(arch, (), None, ())
        else:
            thing = self._carried(node, method)
        if thing is None:
            self.incomplete = True
            return []
        text = {"text": self._raw(node, get("message"))} if get("message") else {}
        if talk._type(thing.name) == SPELL_TYPE:
            return [{"do": "teach", "spell": thing.name.lower(), **text}]
        fields = dict(talk.all.fields(thing))
        if not text and not closed and not count:
            # Classic lets the player drop it again, unless no item of this kind can be.
            if fields.get("cannot_be_dropped") is not None:
                del fields["cannot_be_dropped"]
        given = fields.pop("count", None) or count or 1
        step = {"do": "give", "item": thing.name.lower(), "count": given}
        if fields:
            step["fields"] = fields
        inside = [child for child in thing.children if not talk.all.comes_with(thing, child)]
        if inside:
            step["holds"] = [_held(talk.all, child) for child in inside]
        happens_once = any(
            True
            for name in ("start", "complete")
            for n in within(method.node, "action", name)
        )
        if happens_once or key_is_part(method):
            place = " / ".join(
                filter(None, (talk.speaker.id, method.state.name, method.node.get("name")))
            )
            finding = TalkFinding(LOST, "/" + talk.speaker.file, node.line, place, "")
            talk.all.given.append((thing.name, fields, finding))
        elif talk.all.uses.speakers.get(talk.speaker.id):
            # Whether a player can still get here after losing the item is not checked.
            talk.all.given_again.add((thing.name, talk.all.title(thing.name, fields)))
        return [{**step, **text}]

    def _action(self, node: Node, method: _Method) -> Steps:
        talk, get = self.talk, node.get
        steps: Steps = []
        if node.text.strip():
            self.incomplete = True
            self._report(PYTHON, node, method, "Python in an action of this topic")
        for name in ("start", "complete", "region_map", "enemy", "teleport", "trigger",
                     "cast", "fail"):  # fmt: skip
            value = get(name)
            if not value:
                continue
            if name in ("start", "complete", "fail"):
                steps.append({"do": f"{name}_part", **talk.part_of(node, value)})
            elif name == "region_map":
                talk.known(node, method.state, "region", value, talk.all.places.regions)
                steps.append({"do": "give_region_map", "region": value})
            elif name == "enemy" and value == "player":
                steps.append({"do": "attack_player"})
            elif name == "teleport":
                steps.extend(self._send(node, method, value))
            elif name == "trigger":
                if len(talk.all.uses.beacons.get(value, ())) != 1:
                    self._report(BROKEN + "not one beacon", node, method, value)
                steps.append({"do": "use_beacon", "beacon": value})
            elif name == "cast":
                spell = "spell_" + value.replace(" ", "_")
                if spell not in talk.values.prototypes:
                    self._report(BROKEN + "no such spell", node, method, spell)
                    self.incomplete = True
                else:
                    steps.append({"do": "cast", "spell": spell.lower()})
            else:
                raise talk._refuse(node, f"unknown action {name} {value}")
        if node.attributes.keys() - {
            "start", "complete", "region_map", "enemy", "teleport", "trigger", "cast", "fail"
        }:  # fmt: skip
            raise talk._refuse(node, "an unknown action")
        return steps

    def _send(self, node: Node, method: _Method, value: str) -> Steps:
        match = re.fullmatch(r"/(\S+) (\d+) (\d+)( savebed)?", value)
        if not match:
            raise self.talk._refuse(node, f"unclear place: {value}")
        places = self.talk.all.places
        place = places.find(match[1], int(match[2]), int(match[3]))
        if place is None:
            self._report(BROKEN + "no such place", node, method, value)
            self.incomplete = True
            return []
        if places.is_solid(place):
            self._report(BROKEN + "leads into something solid", node, method, value)
        safe = {"sets_safe_place": True} if match[4] else {}
        return [{"do": "send_to", **place._asdict(), **safe}]


def said_when(key: str) -> tuple[Optional[str], Optional[str]]:
    """Say when a part of a merchant's talk is heard, and for which offer alone."""

    if key == "::bought":
        return None, None  # The picture of what was bought.
    if key in SAID_WHEN:
        return SAID_WHEN[key], None
    for start in ("::bought_", "::not_needed_"):
        if key.startswith(start):
            return SAID_WHEN[start[:-1]], key[len(start) :]
    return None, None


def key_is_part(method: _Method) -> bool:
    """A part of others may be used by a topic that happens only once."""

    return (method.node.get("name") or "").startswith("::")


def _held(talks: Dialogues, thing: Thing) -> dict[str, Any]:
    """Write a thing inside a given one, as definitions write what they carry."""

    result: dict[str, Any] = {"proto": thing.name.lower()}
    fields = talks.fields(thing)
    if fields:
        result["fields"] = fields
    if thing.children:
        result["inventory"] = [_held(talks, child) for child in thing.children]
    return result


def schemas() -> dict[str, dict[str, Any]]:
    """Return the Tilewright fields of a dialogue, a quest and a trigger."""

    text, flag, integer = {"type": "string"}, {"type": "boolean"}, {"type": "integer"}

    def reference(target: str) -> dict[str, Any]:
        return {"type": "reference", "target": target}

    def words(values: Iterable[str]) -> dict[str, Any]:
        return {"type": "string", "values": list(values)}

    def needed(item: Mapping[str, Any]) -> dict[str, Any]:
        return {**item, "required": True}

    def record(fields: Mapping[str, Any]) -> dict[str, Any]:
        return {"type": "object", "fields": fields}

    def several(item: Mapping[str, Any]) -> dict[str, Any]:
        return {"type": "list", "items": item}

    about = {
        "quest": reference("quest"),
        "part": text,
        "count": integer,
        "item": reference("proto"),
        "named": text,
        "spell": reference("proto"),
        "region": text,
    }
    condition = {
        "check": needed(words(CHECKS)),
        **about,
        "gender": words(("male", "female")),
        "faction": reference("faction"),
        "option": text,
        "race": text,
        "direction": words(DIRECTIONS),
        "layer": words(LAYERS),
        "tiles": integer,
        "not": flag,
    }
    conditions = several(record(condition))
    service = words(WAITING.values())
    step = {
        "say": text,
        "tell": text,
        "color": text,
        "show": reference("proto"),
        "text": text,
        "answer": text,
        "leads_to": text,
        "with": reference("dialogue"),
        "go_on_with": text,
        "service": words(("greeting",)),
        "do": words(EFFECTS),
        **about,
        "fields": {"type": "json"},
        "holds": {"type": "json"},
        "plane": text,
        "layer": integer,
        "x": integer,
        "y": integer,
        "sets_safe_place": flag,
        "beacon": text,
        "help": text,
        "seconds": integer,
    }
    case = {"if": conditions, "steps": needed(several(record(step)))}
    topic = {
        "talk": needed(text),
        "id": needed(text),
        "typed": several(text),
        "title": text,
        "shows_player": flag,
        "is_part": flag,
        "said_when": words(dict.fromkeys(SAID_WHEN.values())),
        "offer": text,
        "is_incomplete": flag,
        # A schema may be 8 deep at most, so a case has no `say_one_of` of its own.
        "steps": needed(
            several(
                record(
                    {
                        **step,
                        "say_one_of": several(text),
                        "texts": several(text),
                        "forecast": record({name: needed(text) for name in FORECAST}),
                        "choose": several(record(case)),
                    }
                )
            )
        ),
    }
    opening = {"if": conditions, "talk": text, "service": service}
    part = {
        "id": needed(text),
        "name": needed(text),
        "inside": text,
        "text": needed(text),
        "needs_item": record(
            {
                "item": needed(reference("proto")),
                "named": text,
                "count": needed(integer),
                "is_kept": flag,
            }
        ),
        "needs_kills": integer,
    }
    return {
        "dialogue": {
            "quest": reference("quest"),
            "openings": needed(several(record(opening))),
            "topics": needed(several(record(topic))),
        },
        "quest": {
            "name": needed(text),
            "can_be_repeated": flag,
            "repeat_after_seconds": integer,
            "parts": needed(several(record(part))),
        },
        "trigger": {
            "when": needed(words(WHEN)),
            "item": reference("proto"),
            "stays_for_others": flag,
            "cases": needed(several(record({**case, "prevents": flag}))),
        },
    }
