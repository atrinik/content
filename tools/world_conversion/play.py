"""Talk to everyone twice, in Classic's own scripts and in the converted world.

Classic compiles the interface files into Python modules. This runs those modules with
its own Interface and QuestManager, on a stand-in for the server, and works through the
definitions beside them as `docs/WORLD_DIALOGUE.md` describes it. In many situations,
both must say, offer and do the same. Whoever trades also sells each offer once, and
turns away a player without money, for example.
"""

from __future__ import annotations

import contextlib
import copy
import itertools
from pathlib import Path
import random
import re
import shutil
import sys
import tempfile
import time
from types import CodeType, ModuleType, SimpleNamespace
from typing import Any, Callable, Iterable, Iterator, Mapping, NamedTuple, Optional

from . import ConversionError
from .changes import changed, changes
from .dialogue import DIRECTIONS, WAITING, within
from .interfaces import FOLDER, GENERIC, Node, Quest, Speaker, slug
from .source import LAYERS, Thing


PLAYER = "Somebody"
GENDERS = {"male": 1, "female": 2}
NONE, STARTED, COMPLETED, FAILED = "none", "started", "completed", "failed"
STATUS = {STARTED: 0, COMPLETED: 1, FAILED: 2}
REGION_MAP = 7
REPOSITORY = Path(__file__).resolve().parents[2]
SCRIPTS = REPOSITORY / "maps/python"
OWN_MODULES = ("Language", "Interface", "QuestManager")
SERVICE_MODULES = ("Merchant", "Tavern", "Smith", "Temple", "Guard")
# Classic forgets to import this, so its guards say nothing while they fight. The world
# has the words that they were meant to say.
MISSING_IMPORTS = {"services.guard": ("random",)}
CLICKS = 6
MOST_SITUATIONS = 1200
MOST_ANSWERS, MOST_TEXT = 16, 4096
AS_DEFINED = "as defined"

Event = tuple[Any, ...]
Way = tuple[str, ...]  # A topic, and perhaps a case in it; an opening.


class Item(NamedTuple):
    name: str  # Of the archetype, in small letters.
    title: str
    count: int = 1


class Situation(NamedTuple):
    """What a talk can depend on, when a player walks up."""

    quest: str
    parts: Mapping[str, tuple[str, int]]  # State and kills by part.
    items: tuple[Item, ...]
    regions: frozenset[str]
    friends: frozenset[str]
    gender: str
    enemy: Optional[str]
    option: str
    may_repeat: bool  # The time until an ended quest can begin again is over.
    is_sold_out: bool = False  # All goods of which there is only a number.
    uses_bow: bool = False  # Whoever is spoken to.


class Asked(NamedTuple):
    """What the conditions of a talk ask for."""

    items: tuple[Item, ...]
    regions: tuple[str, ...]
    factions: tuple[str, ...]
    options: tuple[str, ...]
    races: tuple[str, ...] = ()  # Of whoever is fought.


class Case(NamedTuple):
    """Everything about one speaker that both sides need."""

    speaker: Speaker
    npc: str
    carried: tuple[Thing, ...]
    asked: Asked
    level: int = 1
    event: Optional[Thing] = None  # What runs the script.
    trade: Optional[Mapping[str, Any]] = None


class Broken(Exception):
    """Classic's script stops with an error here, so there is nothing to compare."""


class _Object:
    """A stand-in for one of Classic's objects."""

    def __init__(self, arch: str = "", name: str = "", **fields: Any):
        self.archname, self.name, self.title, self.msg = arch, name, "", ""
        self.type = self.magic = self.sub_type = self.last_sp = self.exp = 0
        self.nrof = 1
        self.race = ""
        self.env: Any = None
        self.map: Any = None
        self.inv: list[_Object] = []
        self.keys: dict[str, str] = {}
        self.weight = self.carrying = self.price = self.food = 0
        self.face = [""]
        self.thing: Optional[Thing] = None
        self.f_no_drop = None
        self.f_soulbound = False
        self.f_quest_item = True
        self.arch = SimpleNamespace(
            name=arch, clone=SimpleNamespace(f_no_drop=AS_DEFINED, face=[""], value=0)
        )
        self.__dict__.update(fields)

    def GetName(self):
        return f"{self.name} {self.title}".rstrip()

    def GetCost(self):
        return self.price

    @property
    def count(self):
        return id(self)

    def ReadKey(self, key):
        return self.keys.get(key)

    def WriteKey(self, key, value=None):
        self.keys = {**self.keys, key: value}

    def CreateTreasure(self, *_, **__):
        """Random goods are compared by their lists, not here."""

    def FindObjects(self, mode=0, archname=None, name=None, type=None):  # noqa: A002
        return [
            item
            for item in self.inv
            if (archname is None or item.archname.lower() == archname.lower())
            and (name is None or item.name == name)
            and (type is None or item.type == type)
        ]

    def FindObject(self, *wanted, **named):
        return next(iter(self.FindObjects(*wanted, **named)), None)

    def CreateObject(self, arch):
        made = _Object(arch, type=REGION_MAP if arch == "region_map" else 0)
        made.InsertInto(self)
        return made

    def Clone(self):
        clone = copy.copy(self)
        clone.env = clone.map = None
        return clone

    def InsertInto(self, where):
        self.env = where
        where.inv.append(self)
        if self.thing is not None and isinstance(where, _Player):
            # An item handed over the usual way can be dropped as its kind can.
            as_usual = self.f_no_drop == AS_DEFINED
            where.happened("give", self.thing, as_usual)

    def Destroy(self, _=None):
        self.env.inv.remove(self)

    def Decrease(self, number=1, reason=None):
        self.nrof -= number
        if self.nrof <= 0:
            self.env.inv.remove(self)


class _Npc(_Object):
    def __init__(self, case: Case, events: list[Event], name_of: Callable[[Thing], str]):
        super().__init__("", case.npc, animation=(0, 0), anim_speed=0, direction=0)
        self.level = case.level
        self.f_can_use_bow = False
        self._events = events
        self._enemy: Any = None
        self.map = self
        for thing in case.carried:
            item = _Object(thing.name, name_of(thing), thing=thing)
            item.nrof = int(thing.get("nrof") or 1)
            item.InsertInto(self)

    @property
    def enemy(self):
        return self._enemy

    @enemy.setter
    def enemy(self, value):
        self._enemy = value
        self._events.append(("attack_player",))

    def Say(self, text):
        if isinstance(text, _OneOf):
            self._events.append(("say_aloud_one_of", *text.texts))
            return
        self._events.append(("say_aloud", text))

    def Cast(self, spell, _):
        self._events.append(("cast", spell.lower()))

    def CastIdentify(self, _, mode, __):
        self._events.append(("identify", mode))

    def LocateBeacon(self, name):
        def apply(*_):
            self._events.append(("use_beacon", name))

        return SimpleNamespace(env=SimpleNamespace(Apply=apply))


class _Player(_Object):
    """The player, and in one also what Classic calls its controller."""

    def __init__(self, situation: Situation, quest: Optional[Quest], events: list[Event]):
        super().__init__("", PLAYER, type=1, level=1)
        self._events, self._situation = events, situation
        # Magic counts the used quest points here. One is needed to repeat a quest.
        self.quest_container = _Object(exp=time.time())
        if situation.parts and quest:
            top = _Object(name=quest.id, magic=STATUS[situation.quest])
            top.exp = 0 if situation.may_repeat else time.time() + 10**6
            for name, (status, kills) in situation.parts.items():
                part = _Object(name=name, magic=STATUS[status], last_sp=kills)
                part.sub_type = 2 if any(quest.parts[name].node.of("item")) else 3
                part.InsertInto(top)
            top.InsertInto(self.quest_container)
        for item in situation.items:
            _Object(item.name, item.title, nrof=item.count).InsertInto(self)
        for region in sorted(situation.regions):
            _Object("region_map", region, type=REGION_MAP).InsertInto(self)
        self.savebed_map: Optional[str] = None
        self.bed_x = self.bed_y = 0
        self.has_money = self.is_strong = True
        self.marked: Optional[_Object] = None

    def PayAmount(self, cost):
        if self.has_money:
            self._events.append(("pays", cost))
        return self.has_money

    def InsertCoins(self, cost):
        self._events.append(("gets", cost))

    def CanCarry(self, _):
        return self.is_strong

    def FindMarkedObject(self):
        return self.marked

    def happened(self, *event: Any) -> None:
        self._events.append(event)

    def Controller(self):
        return self

    def GetGender(self):
        return GENDERS[self._situation.gender]

    def FactionIsFriend(self, faction):
        return faction.lower() in self._situation.friends

    def DrawInfo(self, text, color=None):
        self._events.append(("tell", text, color))

    def TeleportTo(self, path, x, y):
        self._events.append(("send_to", path, x, y))

    def __getattr__(self, name):
        # What Classic only counts or plays: metrics, sounds and its journal.
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *_, **__: None


def _stand_ins(
    events: Callable[[], list[Event]],
    create: Callable[[str], _Object],
    meeting: Callable[[], "Meeting"],
) -> dict[str, ModuleType]:
    """Return modules in place of the server and of the services."""

    def archetype(name: str) -> SimpleNamespace:
        made = create(name)
        made.sp = name  # type: ignore[attr-defined]
        made.value = made.price  # type: ignore[attr-defined]
        return SimpleNamespace(clone=made)

    server = ModuleType("Atrinik")
    vars(server).update(
        Type=SimpleNamespace(
            PLAYER=1, MONSTER=80, REGION_MAP=REGION_MAP, SKILL=43, SPELL=29, CONTAINER=122,
            FLOOR=71,
        ),
        SetReturnValue=lambda value: events().append(("returns", value)),
        **{f"LAYER_{name.upper()}": number for number, name in enumerate(LAYERS)},
        Gender=SimpleNamespace(NEUTER=0, MALE=1, FEMALE=2, HERMAPHRODITE=3),
        QUEST_TYPE_KILL=1,
        QUEST_TYPE_ITEM=2,
        QUEST_TYPE_SPECIAL=3,
        QUEST_STATUS_INVALID=-1,
        QUEST_STATUS_STARTED=STATUS[STARTED],
        QUEST_STATUS_COMPLETED=STATUS[COMPLETED],
        QUEST_STATUS_FAILED=STATUS[FAILED],
        INVENTORY_CONTAINERS=2,
        APPLY_NORMAL=0,
        CLIENT_CMD_INTERFACE=0,
        CreateObject=create,
        GetArchetype=archetype,
        GetOptions=lambda: meeting().option(),
        WhatIsEvent=lambda: meeting().event,
        CostString=str,
        GT_ONLY_GOOD=0,
        IDENTIFY_ALL="all",
        IDENTIFY_MARKED="one",
        **{f"COLOR_{name.upper()}": name for name in COLORS},
    )
    packet = ModuleType("Packet")

    def notification(_, text, action, shortcut, delay):
        events().append(("hint", text, action.removeprefix("/help "), delay // 1000))

    vars(packet)["Notification"] = notification
    chance = ModuleType("random")
    vars(chance).update(choice=_OneOf, randint=lambda _, most: most)
    return {"Atrinik": server, "Packet": packet, "random": chance}


COLORS = "white orange navy red green blue gray brown purple pink yellow".split()


class _OneOf(str):
    """All texts of a random choice, where Classic would pick one."""

    texts: tuple[str, ...]

    def __new__(cls, texts):
        made = super().__new__(cls, texts[0])
        made.texts = tuple(texts)
        return made


class Classic:
    """Runs Classic's compiled scripts. Use it as a context manager."""

    def __init__(
        self,
        root: Path,
        name_of: Callable[[Thing], str],
        goods_of: Callable[[Thing], tuple[str, int]] = lambda _: ("", 0),
    ):
        # The last one says what follows the name of an item, and what one is worth.
        self._root, self._name_of, self._goods_of = root, name_of, goods_of
        self._events: list[Event] = []
        self._meeting: Any = None
        self._codes: dict[str, CodeType] = {}
        self._stack = contextlib.ExitStack()
        self._modules: dict[str, ModuleType] = {}

    def __enter__(self) -> "Classic":
        with self._stack as stack:
            folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            maps = folder / "maps"
            shutil.copytree(self._root / FOLDER, maps / "interfaces")
            for file in {change["file"] for change in changes()}:
                path = folder / file  # Not a map: the scripts are not given any.
                if path.exists():
                    path.write_bytes(changed(path.read_bytes(), file))
            (maps / "python").mkdir()
            stack.enter_context(_modules_of(REPOSITORY / "tools", ("utils", "compilers")))
            from compilers.interface_compiler import InterfaceCompiler  # type: ignore

            InterfaceCompiler({"maps": str(maps)}).compile()
            modules = _stand_ins(lambda: self._events, self._create, lambda: self._meeting)
            names = (*OWN_MODULES, *SERVICE_MODULES, "Thieves", *modules)
            stack.enter_context(_modules_of(None, names))
            sys.modules.update(modules)
            for name in OWN_MODULES:
                self._load(name)
            self._record(sys.modules["Interface"])
            path = maps / "python/InterfaceQuests.py"
            quests = ModuleType("InterfaceQuests")
            exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), vars(quests))
            for path in (maps / "interfaces").rglob("*.py"):
                name = path.relative_to(maps / "interfaces").with_suffix("").as_posix()
                try:
                    code = compile(path.read_text(encoding="utf-8"), str(path), "exec")
                except SyntaxError as error:
                    raise ConversionError(
                        f"{FOLDER}/{name}: Classic makes a script of it that cannot run: {error}"
                    ) from None
                self._codes[name.replace("/", ".")] = code
            for script, (name, _) in GENERIC.items():
                path = self._root / f"maps{script}"
                if path.exists():
                    text = path.read_text(encoding="utf-8")
                    self._codes[name] = compile(text, str(path), "exec")
            self._modules = {name: sys.modules[name] for name in (*OWN_MODULES, *modules)}
            self._modules["InterfaceQuests"] = quests
            self._services()
            self._stack = stack.pop_all()
        # The scripts import these when they run.
        self._stack.enter_context(_modules_of(None, tuple(self._modules)))
        sys.modules.update(self._modules)
        return self

    def __exit__(self, *error: Any) -> None:
        self._stack.__exit__(*error)

    @staticmethod
    def _load(name: str) -> ModuleType:
        path = SCRIPTS / f"{name}.py"
        module = sys.modules[name] = ModuleType(name)
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), vars(module))
        return module

    def _create(self, arch: str) -> _Object:
        return self._object(Thing(arch, (), None, ()))

    def _object(self, thing: Thing) -> _Object:
        made = _Object(thing.name, self._name_of(thing), thing=thing)
        made.title, made.price = self._goods_of(thing)
        made.nrof = int(thing.get("nrof") or 1)
        return made

    def _record(self, module: ModuleType) -> None:
        events = lambda: self._events  # noqa: E731
        original = module.InterfaceBuilder

        class Recorder(original):  # type: ignore[misc, valid-type]
            def add_msg(self, msg, color=None, newline=True, **words):
                def filled(text):
                    return text.format(
                        activator=self._activator, npc=self._npc, self=self, **words
                    )

                if isinstance(msg, _OneOf):
                    events().append(("say_one_of", *map(filled, msg.texts)))
                else:
                    events().append(("say", filled(msg), color))

            def add_link(self, link, action="", dest="", npc=None):
                events().append(("answer", link, action or None, dest or None, npc))

            def add_msg_icon_object(self, obj, desc=None):
                events().append(("show", obj.archname.lower(), desc or obj.name))

            def dialog_close(self):
                events().append(("close",))

            def set_title(self, title):
                if title != self._npc.name:
                    events().append(("title", title))

            def set_icon(self, icon):
                events().append(("shows_player",))

        module.InterfaceBuilder = Recorder  # type: ignore[attr-defined]
        module.Interface.send = lambda *_: None  # type: ignore[attr-defined]

    def _services(self) -> None:
        """Load the scripts of the services, with stand-ins for those that wait."""

        builder = self._modules["Interface"].InterfaceBuilder

        def greets(_: Any) -> None:
            self._events.append(("service", "greeting"))

        waiting: dict[str, dict[str, Any]] = {}
        for path, service in WAITING.items():
            module, name = path.split(".")
            content = {"__init__": self._starts(builder, service), "dialog_hello": greets}
            waiting.setdefault(module, {})[name] = type(name, (builder,), content)
        thieves = sys.modules["Thieves"] = self._modules["Thieves"] = ModuleType("Thieves")
        vars(thieves).update(waiting.pop("Thieves"), clear_bounty=None)
        for name in SERVICE_MODULES:
            self._modules[name] = self._load(name)
            vars(self._modules[name]).update(waiting.pop(name, {}))
        assert not waiting

    def _starts(self, builder: type, service: str) -> Callable[..., None]:
        def start(this: Any, *arguments: Any) -> None:
            builder.__init__(this, *arguments)  # type: ignore[misc]
            self._events.append(("runs", service))

        return start

    def meet(self, case: Case, situation: Situation) -> "Meeting":
        return Meeting(self, case, situation)


class Meeting:
    """One player in front of one speaker in Classic."""

    def __init__(self, classic: Classic, case: Case, situation: Situation):
        self._classic, self._case, self._situation = classic, case, situation
        self._events: list[Event] = []
        self._npc = _Npc(case, self._events, classic._name_of)
        quest = case.speaker.quest
        self._player = _Player(situation, quest, self._events)
        enemies: dict[str, Any] = {"player": self._player, "other": self._npc}
        enemies.update((race, _Object(race=race)) for race in case.asked.races)
        self._npc._enemy = enemies.get(situation.enemy or "")
        self._npc.f_can_use_bow = situation.uses_bow
        self.event = _Object(type=118)
        # By the text and target of a link. If goods share a name, only the first of them
        # can be bought in Classic.
        self.offers: dict[tuple[str, str], tuple[str, ...]] = {}
        event = case.event
        if event:
            is_limited = event.get("stock") == "1"
            self.event.keys = {"stock": event.get("stock") or ""}
            for thing in event.children:
                good = classic._object(thing)
                good.InsertInto(self.event)
                if is_limited and situation.is_sold_out:
                    good.keys = {"stock_nrof": "0"}
                    self.event.keys = {}
        modules, kinds = classic._modules, set(case.trade["kinds"]) if case.trade else set()
        for kind, word in (("Merchant.Seller", "buy"), ("Merchant.Buyer", "sell")):
            for good in self.event.inv if kind in kinds else ():
                link = good.GetName().capitalize(), f"{word} {good.GetName()}"
                self.offers[link] = (*self.offers.get(link, ()), good.archname.lower())
        if "Merchant.SpellSeller" in kinds:
            for spell in self.option().split(","):
                spell = spell.strip()
                link = spell.capitalize(), spell
                self.offers[link] = ("spell_" + spell.replace(" ", "_"),)
        for name in ("Smith", "Temple"):
            if f"{name}.{name}" in kinds:
                for key, item in vars(modules[name])[f"{name.lower()}_services"].items():
                    self.offers[item[1], key] = (key.replace(" ", "_"),)

    def option(self) -> str:
        fixed = self._case.event and self._case.event.get("slaying")
        if fixed and not self._case.asked.options:
            return fixed
        return self._situation.option

    def buy(self, message: str, *, player: Mapping[str, Any]) -> list[Event]:
        """Return what happens to a player of this kind who wants to buy something."""

        vars(self._player).update(player)
        return self._hear(message)

    def hear(self, message: str) -> list[Event]:
        """Return what happens, with one event in place of all links that offer goods."""

        result: list[Event] = []
        offered = set()
        place = None
        for event in self._hear(message):
            if event[0] == "answer" and (event[1], event[3]) in self.offers:
                place = len(result) if place is None else place
                offered.update(self.offers[event[1], event[3]])
            else:
                result.append(event)
        if place is not None:
            result.insert(place, ("trade", *sorted(offered)))
        return result

    def _hear(self, message: str) -> list[Event]:
        self._events.clear()
        self._classic._events, self._classic._meeting = self._events, self
        names = {
            "__name__": self._case.speaker.id,
            "activator": self._player,
            "me": self._npc,
            "msg": message,
        }
        for name in MISSING_IMPORTS.get(self._case.speaker.id, ()):
            names[name] = self._classic._modules[name]
        try:
            exec(self._classic._codes[self._case.speaker.id], names)
        except KeyError as error:
            if not str(error.args[0]).startswith("InterfaceDialog"):
                raise
            return []  # No class for this situation, so nobody says anything.
        except (AssertionError, AttributeError, RecursionError) as error:
            # Anything else than a missing item or quest is a gap in the stand-in.
            if isinstance(error, AttributeError) and "'NoneType'" not in str(error):
                raise
            raise Broken(f"{type(error).__name__}: {error}") from error
        return list(self._events)

    def safe_place(self) -> Optional[tuple[str, int, int]]:
        at = self._player
        return (at.savebed_map, at.bed_x, at.bed_y) if at.savebed_map else None

    def state(self) -> tuple:
        top = self._player.quest_container.inv
        words = {number: word for word, number in STATUS.items()}
        parts = {
            part.name: words[part.magic] for quest in top for part in quest.inv
        }
        items = [
            (item.archname.lower(), item.name, item.nrof, item.f_quest_item)
            for item in self._player.inv
            if item.type != REGION_MAP
        ]
        regions = {item.name for item in self._player.inv if item.type == REGION_MAP}
        quest = words[top[0].magic] if top else NONE
        return quest, parts, items, regions


@contextlib.contextmanager
def _modules_of(folder: Optional[Path], names: Iterable[str]) -> Iterator[None]:
    """Import modules of these names afresh, and put back what was there before."""

    names = tuple(names)

    def ours() -> list[str]:
        return [n for n in sys.modules if n.partition(".")[0] in names]

    before = {name: sys.modules.pop(name) for name in ours()}
    if folder:
        sys.path.insert(0, str(folder))
    try:
        yield
    finally:
        if folder:
            sys.path.remove(str(folder))
        for name in ours():
            del sys.modules[name]
        sys.modules.update(before)


class Converted:
    """The same meeting, by the converted definitions alone."""

    def __init__(
        self,
        case: Case,
        dialogue: Mapping[str, Any],
        quests: Mapping[str, Any],
        situation: Situation,
        title_of: Callable[[Mapping[str, Any]], str],
    ):
        self._npc, self._dialogue, self._title_of = case.npc, dialogue, title_of
        self._trade = case.trade or {}
        self._situation = situation
        self.quest_id = dialogue.get("quest")
        quest = quests.get(self.quest_id, {})
        self._parts = {part["id"]: part for part in quest.get("parts", ())}
        self._may_repeat = situation.may_repeat and quest.get("can_be_repeated", False)
        self.quest = situation.quest if situation.parts else NONE
        self.parts = {name: status for name, (status, _) in situation.parts.items()}
        self._kills = {name: kills for name, (_, kills) in situation.parts.items()}
        self.items = [[*item, True] for item in situation.items]
        self.regions = set(situation.regions)
        self._enemy = situation.enemy
        self.safe_place: Optional[tuple] = None
        self.used: set[Way] = set()  # What came up and could be compared.
        self.offered: dict[tuple[str, str], Way] = {}  # Where an answer comes from.

    def begin_again(self) -> None:
        """Forget an ended quest that can be repeated, as every first word does."""

        if self._may_repeat and self.quest in (COMPLETED, FAILED):
            self.quest, self.parts, self._kills = NONE, {}, {}

    def _offered(self) -> list[str]:
        """Return what this player can have now, apart from the goods of a shop."""

        limited = {"stock", "stock_least"}
        found = [
            offer["id"]
            for offer in self._trade.get("offers", ())
            if offer["id"] in self._trade["known"]
            and not (self._situation.is_sold_out and offer.keys() & limited)
            and all(map(self.holds, offer.get("if", ())))
        ]
        return sorted([*found, *(one["item"] for one in self._trade.get("buys_items", ()))])

    def _topics_now(self) -> tuple[int, Mapping[str, Any], dict[str, Mapping[str, Any]]]:
        index, opening = next(
            (index, opening)
            for index, opening in enumerate([*self._dialogue["openings"], {}])
            if all(map(self.holds, opening.get("if", ())))
        )
        found = {
            topic["id"]: topic
            for topic in self._dialogue["topics"]
            if topic["talk"] == opening.get("talk")
        }
        return index, opening, found

    def after(self, when: str, offer: str, item: str) -> list[str]:
        """Return the texts that go with a purchase."""

        topics = self._topics_now()[2]
        fitting = [topic for topic in topics.values() if topic.get("said_when") == when]
        own = [topic for topic in fitting if topic.get("offer") == offer]
        usual = [topic for topic in fitting if "offer" not in topic]
        ways: list[Way] = []
        texts = []
        for topic in (own or usual)[:1]:
            for step in self._chosen(topic, topics, ways) or ():
                if "say" in step:
                    texts.append(self._filled(step["say"], {**step, "item": item}))
        self.used.update(ways)
        return texts

    def hear(self, message: str, *, clicked: bool = False) -> Optional[list[Event]]:
        """Return what happens, or None if the definition is marked as incomplete."""

        self.begin_again()
        index, opening, topics = self._topics_now()
        events: list[Event] = []
        if "service" in opening:
            events.append(("runs", opening["service"]))
        ways: list[Way] = [("opening", str(index))]
        found = topics.get(message)
        if not clicked:
            for topic in topics.values():
                if any(message.lower().startswith(word) for word in topic.get("typed", ())):
                    found = topic
                    ways.append((topic["talk"], topic["id"], "typed"))
                    break
        if not found or found.keys() & {"is_part", "said_when"}:
            self.used.update(ways)
            return events
        if "title" in found:
            events.append(("title", found["title"]))
        if "shows_player" in found:
            events.append(("shows_player",))
        # All conditions look at the world as it was before the first effect.
        steps = self._chosen(found, topics, ways)
        if steps is None:
            return None
        self.used.update(ways)
        for step in steps:
            events.extend(self._run(step))
        # The window is there once, however often it is opened.
        return [
            event
            for index, event in enumerate(events)
            if event[0] != "trade" or event not in events[:index]
        ]

    def _chosen(self, topic, topics, ways) -> Optional[list[Mapping[str, Any]]]:
        name = topic["talk"], topic["id"]
        ways.append(name)
        if topic.get("is_incomplete"):
            return None
        result: list[Mapping[str, Any]] = []
        for place, step in enumerate(topic["steps"]):
            chosen = [step]
            for index, case in enumerate(step.get("choose", ())):
                chosen = []
                if all(map(self.holds, case.get("if", ()))):
                    ways.append((*name, _case(place, index)))
                    chosen = case["steps"]
                    break
            for one in chosen:
                if "go_on_with" in one:
                    rest = self._chosen(topics[one["go_on_with"]], topics, ways)
                    if rest is None:
                        return None
                    result.extend(rest)
                else:
                    result.append(one)
                    if "leads_to" in one and "with" not in one:
                        self.offered[one["answer"], one["leads_to"]] = _click(name, one)
        return result

    def _having(self, item: Optional[str], named: Optional[str]) -> list[list]:
        return [
            one
            for one in self.items
            if item in (None, one[0]) and named in (None, one[1])
        ]

    def _missing(self, part: str) -> int:
        needs = self._parts[part]
        if "needs_kills" in needs:
            return max(0, needs["needs_kills"] - self._kills.get(part, 0))
        if "needs_item" in needs:
            wanted = needs["needs_item"]
            found = self._having(wanted["item"], wanted.get("named"))
            have = sum(one[2] for one in found) if wanted["count"] > 1 else bool(found)
            return max(0, wanted["count"] - have)
        return 0

    def _of_this_quest(self, step: Mapping[str, Any]) -> None:
        if step.get("quest", self.quest_id) != self.quest_id or (
            "part" in step and "quest" not in step
        ):
            raise ConversionError(f"{step} belongs to another quest than {self.quest_id}")

    def holds(self, condition: Mapping[str, Any]) -> bool:
        self._of_this_quest(condition)
        what, get = condition["check"], condition.get
        about, _, state = what.partition("_")
        if what in ("part_begun", "quest_begun"):
            found = get("part") in self.parts if about == "part" else self.quest != NONE
        elif what in ("quest_completed", "quest_failed"):
            found = self.quest == state
        elif what in ("part_completed", "part_failed"):
            found = self.parts.get(condition["part"]) == state
        elif what == "part_has_all":
            found = self._missing(condition["part"]) == 0
        elif what == "part_misses":
            found = self._missing(condition["part"]) == condition["count"]
        elif what == "carries":
            found = bool(self._having(get("item"), get("named")))
        elif what == "knows_spell":
            found = bool(self._having(condition["spell"], None))
        elif what == "has_region_map":
            found = condition["region"] in self.regions
        elif what == "gender":
            found = self._situation.gender == condition["gender"]
        elif what == "friend_of":
            found = condition["faction"] in self._situation.friends
        elif what == "speaker_fights_player":
            found = self._enemy == "player"
        elif what == "speaker_fights":
            found = self._enemy is not None
        elif what == "speaker_fights_a":
            found = self._enemy == condition["race"]
        elif what == "has_offers":
            found = bool(self._offered())
        elif what == "speaker_uses_bow":
            found = self._situation.uses_bow
        elif what == "event_option":
            found = self._situation.option == condition["option"]
        else:
            raise ConversionError(f"unknown condition {what}")
        return found is not get("not", False)

    def _filled(self, text: str, step: Mapping[str, Any]) -> str:
        male = self._situation.gender == "male"
        words = {
            "player": PLAYER,
            "speaker": self._npc,
            "mister_or_miss": "mister" if male else "miss",
            "sir_or_lady": "sir" if male else "lady",
        }
        if "{missing}" in text:
            self._of_this_quest(step)
            number = self._missing(step["part"])
            words["missing"] = sys.modules["Language"].int2english(number)  # type: ignore
        if "{item}" in text:
            words["item"] = step["item"]
        return re.sub(r"\{(\w+)\}", lambda match: words[match[1]], text)

    def _run(self, step: Mapping[str, Any]) -> Iterator[Event]:
        get = step.get
        color = (get("color") or "").removeprefix("#") or None
        if "say" in step:
            yield "say", self._filled(step["say"], step), color
        elif "say_one_of" in step:
            yield ("say_one_of", *(self._filled(text, step) for text in step["say_one_of"]))
        elif "tell" in step:
            yield "tell", step["tell"], color
        elif "answer" in step:
            other = step["with"] if "with" in step else None
            yield "answer", step["answer"], get("leads_to"), other
        elif "show" in step:
            yield "show", step["show"], get("text") or self._title_of({"item": step["show"]})
        elif "service" in step:
            yield "service", step["service"]
        else:
            yield from self._do(step)

    def _do(self, step: Mapping[str, Any]) -> Iterator[Event]:
        what, get = step["do"], step.get
        self._of_this_quest(step)
        if what in ("start_part", "complete_part", "fail_part"):
            self._change(what.removesuffix("_part"), step["part"])
        elif what in ("give", "teach"):
            item = step["item" if what == "give" else "spell"]
            title = self._title_of({**step, "item": item})
            if "text" in step or not self.closed:
                yield "show", item, get("text") or title
            yield "give", step
            self.items.append([item, title, get("count", 1), True])
        elif what == "take":
            having = self._having(step["item"], get("named"))
            if not having:
                raise Broken(f"no {step['item']} to take")
            found = having[0]
            found[2] -= step["count"]
            if found[2] <= 0:
                self.items.remove(found)
        elif what == "give_region_map":
            self.regions.add(step["region"])
        elif what == "send_to":
            place = step["plane"], step["layer"], step["x"], step["y"]
            if get("sets_safe_place"):
                self.safe_place = place
            yield "send_to", place
        elif what == "hint":
            yield "hint", step["text"], step["help"], step["seconds"]
        elif what == "attack_player":
            self._enemy = "player"
            yield (what,)
        elif what == "open_trade":
            offered = self._offered()
            if offered:
                yield ("trade", *offered)
        elif what == "close":
            self.closed = True
            yield (what,)
        elif what == "say_aloud_one_of":
            yield (what, *step["texts"])
        else:
            yield what, step[{"cast": "spell", "use_beacon": "beacon"}.get(what, "text")]

    closed = False  # A talk that is closed shows no items any more.

    def _change(self, what: str, part: str) -> None:
        if what == "start":
            if part not in self.parts:
                self.parts[part] = STARTED
                if self.quest == NONE:
                    self.quest = STARTED
            return
        if self.parts.get(part) != STARTED:
            return
        state = COMPLETED if what == "complete" else FAILED
        self.parts[part] = state
        needs = self._parts[part].get("needs_item")
        if needs and needs.get("is_kept"):
            for one in self._having(needs["item"], needs.get("named")):
                one[3] = False
        elif needs:
            left = needs["count"]
            for one in self._having(needs["item"], needs.get("named")):
                taken = min(one[2], left)
                one[2] -= taken
                left -= taken
                if not one[2]:
                    self.items.remove(one)
                if not left:
                    break
        if STARTED not in self.parts.values():
            self.quest = state
            self._may_repeat = False

    def state(self) -> tuple:
        return self.quest, self.parts, [tuple(one) for one in self.items], self.regions


def _case(place: int, index: int) -> str:
    return f"step {place + 1}, case {index + 1}"


def _click(name: Way, step: Mapping[str, Any]) -> Way:
    return (*name, f"{step['answer']!r} to {step['leads_to']}")


def _ways(dialogue: Mapping[str, Any], trade: Optional[Mapping[str, Any]]) -> set[Way]:
    """Return everything in a talk that should come up in a comparison."""

    offered = trade["known"] if trade else frozenset()

    def can_be_said(topic: Mapping[str, Any]) -> bool:
        """Whether Classic has goods for it, and says it at all."""

        if topic["said_when"] == "sold_out":
            return False
        own = {
            other.get("offer")
            for other in dialogue["topics"]
            if other["talk"] == topic["talk"] and other.get("said_when") == topic["said_when"]
        }
        return topic["offer"] in offered if "offer" in topic else not offered <= own

    topics = [t for t in dialogue["topics"] if "said_when" not in t or can_be_said(t)]
    incomplete = {(t["talk"], t["id"]) for t in topics if t.get("is_incomplete")}
    found: set[Way] = {
        ("opening", str(index)) for index in range(len(dialogue["openings"]))
    }
    for topic in topics:
        name = topic["talk"], topic["id"]
        if name in incomplete:
            continue
        found.add(name)
        if "typed" in topic:
            found.add((*name, "typed"))
        for place, step in enumerate(topic["steps"]):
            for index, case in enumerate(step.get("choose", ())):
                rest = {(topic["talk"], one.get("go_on_with")) for one in case["steps"]}
                if not rest & incomplete:
                    found.add((*name, _case(place, index)))
            for one in (step, *(s for case in step.get("choose", ()) for s in case["steps"])):
                if "leads_to" in one and "with" not in one:
                    found.add(_click(name, one))
    return found


def _words(speaker: Speaker) -> list[str]:
    """Return what a player can say to a speaker, by the interface file."""

    found = {"xyzzy"}
    for state in speaker.states.values():
        for node in state.node.of("dialog"):
            regex = node.get("regex") or ""
            words = re.sub(r"^\((.*[^\\])\)$", r"\1", regex).split("|")
            found |= {re.sub(r"\\([()])", r"\1", word) for word in words if word}
            # With such words, the name of a topic is no word itself.
            if not node.get("regex") and node.get("name") and "::" not in node.attributes["name"]:
                found.add(node.attributes["name"].replace("_", " "))
    return sorted(found - {HELLO})


def situations(case: Case) -> Iterator[Situation]:
    """Return situations that differ in all that the talk asks for, without end."""

    chance = random.Random(case.speaker.id)
    parts = list(case.speaker.quest.parts.values()) if case.speaker.quest else []
    asked = case.asked
    can_fail = {
        node.attributes["fail"].rpartition("::")[2]
        for node in (within(case.speaker.quest.node, "action", "fail") if parts else ())
    }

    def some(among: Iterable[Any]) -> list[Any]:
        return [one for one in among if chance.random() < 0.5]

    for turn in itertools.count():
        # A player goes through the parts more or less in order.
        reached = turn % (len(parts) + 1)
        states: dict[str, tuple[str, int]] = {}
        for index, part in enumerate(parts):
            kills = max((int(n.get("nrof") or 1) for n in part.node.of("kill")), default=0)
            usual = COMPLETED if index < reached else NONE
            if index == reached - 1:
                usual = chance.choice((STARTED, STARTED, COMPLETED))
            if chance.random() < 0.15:
                usual = chance.choice((NONE, STARTED, COMPLETED))
            if part.id in can_fail and chance.random() < 0.3:
                usual = FAILED
            if usual != NONE:
                states[part.id] = usual, chance.choice((0, kills // 2, kills, kills + 1))
        # Parts lie in each other, and those around a running one run as well.
        running = [part for part in parts if states.get(part.id, ("",))[0] == STARTED]
        for name in sorted({name for part in running for name in part.inside}):
            if chance.random() < 0.9:
                states[name] = STARTED, states.get(name, ("", 0))[1]
        ends = sorted({status for status, _ in states.values()}) or [NONE]
        items = [
            item._replace(count=chance.choice((item.count, item.count, 1, item.count + 2)))
            for item in some(asked.items)
        ]
        chance.shuffle(items)
        yield Situation(
            STARTED if STARTED in ends else chance.choice(ends),
            states,
            tuple(items),
            frozenset(some(asked.regions)),
            frozenset(some(asked.factions)),
            chance.choice(tuple(GENDERS)),
            chance.choice((None, None, "player", "other", *asked.races)),
            chance.choice(("", *asked.options)),
            chance.random() < 0.2,
            chance.random() < 0.2,
            chance.random() < 0.5,
        )


def asked(speaker: Speaker, title_of: Callable[[Mapping[str, Any]], str]) -> Asked:
    """Collect from the interface files what the conditions of a talk ask for."""

    items: dict[Item, None] = {}
    words: dict[str, dict[str, None]] = {
        name: {} for name in ("region_map", "faction_friend", "options", "enemy_race")
    }

    def add(node: Node, count: int) -> None:
        arch = (node.get("arch") or "").lower()
        title = node.get("name") or title_of({"item": arch})
        items[Item(arch, title, count)] = None

    def walk(node: Node, in_check: bool) -> None:
        for name, found in words.items():
            if node.tag in ("check", "ncheck") and node.get(name):
                found[node.attributes[name]] = None
        if node.tag == "object" and (in_check or node.get("remove")):
            add(node, int(node.get("remove") or 1))
        for child in node.children:
            walk(child, node.tag in ("check", "ncheck"))

    for state in speaker.states.values():
        walk(state.node, False)
    for part in speaker.quest.parts.values() if speaker.quest else ():
        for node in part.node.of("item"):
            add(node, int(node.get("nrof") or 1))
    return Asked(
        tuple(items),
        tuple(words["region_map"]),
        tuple(name.lower() for name in words["faction_friend"]),
        tuple(words["options"]),
        tuple(words["enemy_race"]),
    )


class Outcome(NamedTuple):
    talks: int  # Situations times first messages.
    replies: int  # Everything that was compared.
    unused: tuple[str, ...]  # Openings, topics, cases and answers that never came up.
    broken: tuple[str, ...]  # Where Classic's own script stops with an error.
    triggers: int = 0  # Situations in which triggers were compared.


class Checks(NamedTuple):
    """What the comparison of the maps knows better than this module."""

    title_of: Callable[[Mapping[str, Any]], str]  # The name of a given item.
    place_of: Callable[[str, int, int], tuple]
    same_gift: Callable[[Thing, bool, Mapping[str, Any]], bool]
    # What the flags are called that a script can set, as in "f_quest_item".
    flags: Mapping[str, str] = {}


def play(
    classic: Classic,
    cases: Iterable[Case],
    dialogues: Mapping[str, Mapping[str, Any]],
    quests: Mapping[str, Any],
    checks: Checks,
) -> Outcome:
    """Compare every speaker, or raise at the first difference."""

    talks = replies = 0
    unused = []
    broken: dict[str, None] = {}
    # Several can have the same talk, each with a trade of their own.
    left: dict[str, set[Way]] = {}
    for case in cases:
        name = case.speaker.id
        dialogue = dialogues[name]
        wanted = _ways(dialogue, case.trade)
        thanks = {(t["talk"], t["id"]) for t in dialogue["topics"] if "said_when" in t}
        needs = sum(len(opening.get("if", ())) for opening in dialogue["openings"])
        inner = sum("choose" in step for t in dialogue["topics"] for step in t["steps"])
        number = min(400, 2 + 12 * (needs + 3 * inner))
        firsts = _words(case.speaker)
        chance = random.Random(name)
        for turn, situation in enumerate(situations(case)):
            # Go on for a while if something has not come up yet.
            if turn >= number and (not wanted or turn >= MOST_SITUATIONS):
                break
            if case.trade and (turn < 5 or not wanted.isdisjoint(thanks)):
                new = Converted(case, dialogue, quests, situation, checks.title_of)
                replies += _purchases(classic, case, situation, new)
                wanted -= new.used
            messages = [HELLO, *chance.sample(firsts, min(3, len(firsts)))]
            if turn < 30:
                messages = [HELLO, *firsts]
            for first in messages:
                old = classic.meet(case, situation)
                new = Converted(case, dialogue, quests, situation, checks.title_of)
                talks += 1
                message: Optional[tuple[str, str, str]] = (first, first, "")
                clicked = False
                said = []
                for _ in range(CLICKS):
                    if message is None:
                        break
                    said.append(message[0])
                    if clicked:
                        wanted.discard(new.offered[message[2], message[1]])
                        new.offered.clear()
                    new.closed = False
                    problems = []
                    mine: Optional[list[Event]] = []
                    try:
                        mine = new.hear(message[1], clicked=clicked)
                    except Broken as error:
                        problems.append(error)
                    if mine is None:
                        break
                    try:
                        theirs = old.hear(message[0])
                    except Broken as error:
                        problems.append(error)
                        broken[f"{name}: {message[0]}: {error}"] = None
                    if len(problems) == 1:
                        raise ConversionError(
                            f"{name}: only one side has a problem after {said} in "
                            f"{situation}: {problems[0]}"
                        )
                    if problems:
                        break
                    if message[0].startswith("buy ") and mine[:1] and mine[0][0] == "trade":
                        # Classic asks how many, which the window does here.
                        break
                    answers = _same(theirs, mine, checks)
                    safe = old.safe_place()
                    if (
                        answers is None
                        or old.state() != new.state()
                        or (safe and checks.place_of(*safe)) != new.safe_place
                    ):
                        raise ConversionError(
                            f"{name}: after {said} in {situation}\n"
                            f"Classic: {theirs}\n         {old.state()}\n"
                            f"here:    {mine}\n         {new.state()}"
                        )
                    _fits(name, said, mine)
                    replies += 1
                    # Everything is clicked at least once.
                    fresh = [a for a in answers if new.offered[a[2], a[1]] in wanted]
                    message = chance.choice(fresh or answers) if answers else None
                    clicked = True
                wanted -= new.used
        left[name] = left.get(name, wanted) & wanted
    for name, wanted in left.items():
        unused += [" / ".join((name, *way)) for way in sorted(wanted)]
    return Outcome(talks, replies, tuple(unused), tuple(broken))


HELLO = "hello"


class Deed(NamedTuple):
    """Somebody reaches a place, or uses or picks up something."""

    situation: Situation
    direction: int  # 1 to 8, clockwise from north, or 0.
    near: Optional[tuple[int, str, int, int]]  # Layer, name, and how far away.


# What a script may call without a word in its trigger: sounds, the journal, statistics.
UNSEEN = {"Sound", "JournalIntent", "JournalCommit", "JournalAbort"}
UNSEEN |= {"MetricAdd", "MetricKeyedAdd", "MetricMarkUnique", "QuestStatus"}
# What the comparison looks at in another way.
SEEN_ELSEWHERE = {"env", "inv", "quest_container", "nrof", "thing"}
SEEN_ELSEWHERE |= {"savebed_map", "bed_x", "bed_y"}


def _looks(thing: _Object) -> tuple:
    """Return everything about an object and what is in it that a script could change."""

    own = {
        key: list(value) if isinstance(value, list) else value
        for key, value in vars(thing).items()
        if not key.startswith("_") and key not in SEEN_ELSEWHERE
    }
    return own, [(inside.nrof, _looks(inside)) for inside in thing.inv]


def _notes(thing: _Object) -> list[tuple]:
    """Return what a script has written on a quest and its parts, apart from their status."""

    found = [(thing.name, thing.keys)] if thing.keys else []
    return found + [note for inside in thing.inv for note in _notes(inside)]


class _Doer(_Player):
    def __init__(self, classic: Classic, deed: Deed, quest: Optional[Quest], events):
        super().__init__(deed.situation, quest, events)
        self._classic, self._near, self.direction = classic, deed.near, deed.direction
        self.map = self

    def SquaresAround(self, tiles):
        around = range(-tiles, tiles + 1)  # Without the tile of the player.
        return [(self, x, y) for x in around for y in around if x or y]

    def GetLayer(self, x, y, layer):
        if self._near and self._near[0] == layer and self._near[2:] == (x, y):
            return [_Object(name=self._near[1], type=71)]
        return []

    def CreateObject(self, arch):
        made = self._classic._create(arch)
        made.InsertInto(self)
        return made

    def __getattr__(self, name):
        if name in UNSEEN:
            return lambda *_, **__: None
        if name.startswith("__"):
            raise AttributeError(name)
        raise ConversionError(f"no trigger has the effect of {name}")


class _Trigger(Converted):
    """Carries out the definition of a trigger, as `docs/WORLD_TRIGGERS.md` says."""

    closed = True  # There is no window.

    def __init__(self, deed: Deed, definition, quest: Optional[str], quests, title_of):
        asked = Asked((), (), (), ())
        nobody = Case(None, "", (), asked)  # type: ignore[arg-type]
        super().__init__(nobody, {"quest": quest}, quests, deed.situation, title_of)
        self._deed, self._definition = deed, definition

    def holds(self, condition: Mapping[str, Any]) -> bool:
        what = condition["check"]
        if what == "faces":
            found = self._deed.direction == 1 + DIRECTIONS.index(condition["direction"])
        elif what == "used_on":
            found = False
            if self._deed.near:
                layer, name, x, y = self._deed.near
                found = (LAYERS[layer], name) == (condition["layer"], condition["named"])
                found = found and 1 <= max(abs(x), abs(y)) <= condition["tiles"]
        else:
            return super().holds(condition)
        return found is not condition.get("not", False)

    def act(self) -> tuple[Optional[int], bool, list[Event]]:
        """Return which case it was, whether it prevents the usual, and what it did."""

        for index, case in enumerate(self._definition["cases"]):
            if all(map(self.holds, case.get("if", ()))):
                events = [event for step in case["steps"] for event in self._run(step)]
                return index, case.get("prevents", False), events
        return None, False, []

    def _do(self, step: Mapping[str, Any]) -> Iterator[Event]:
        if step["do"] == "change_item":
            yield "change_item", dict(step["fields"])
        else:
            yield from super()._do(step)


def _deeds(definition: Mapping[str, Any], quest: Optional[Quest], title_of, targets):
    """Return every situation that can matter to a trigger, and some that must not."""

    steps = [one for case in definition["cases"] for one in (*case.get("if", ()), *case["steps"])]
    parts = sorted({one["part"] for one in steps if "part" in one})
    needs = [node for part in parts for node in quest.parts[part].node.of("item")] if quest else []
    used = definition.get("item")
    own = (Item(used, title_of({"item": used})),) if used else ()
    places: list[tuple[int, Optional[tuple[int, str, int, int]]]] = [(d, None) for d in range(9)]
    around = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1)]
    for layer, name in targets:
        places += [(0, (layer, name, x, y)) for x, y in (*around, (2, 0), (0, -2))]
        places += [(0, (layer + 1, name, 1, 0)), (0, (layer, name + " ", 1, 0))]
    counts = [
        [
            (node, number)
            for number in sorted({0, 1, int(node.get("nrof") or 1) - 1,
                                  int(node.get("nrof") or 1), int(node.get("nrof") or 1) + 5})
        ]
        for node in needs
    ]  # fmt: skip
    for states in itertools.product((NONE, STARTED, COMPLETED, FAILED), repeat=len(parts)):
        known = {part: (state, 0) for part, state in zip(parts, states) if state != NONE}
        ends = {state for state, _ in known.values()}
        whole = next((s for s in (STARTED, FAILED, COMPLETED) if s in ends), NONE)
        for having in itertools.product(*counts):
            items = tuple(
                Item(node.attributes["arch"].lower(), node.get("name") or "", number)
                for node, number in having
                if number
            )
            situation = Situation(
                whole, known, own + items, frozenset(), frozenset(), "male", None, "", False
            )
            for direction, near in places:
                yield Deed(situation, direction, near)


def play_triggers(
    classic: Classic,
    triggers: Mapping[str, tuple[str, Mapping[str, Any]]],  # Script and definition.
    quests_of_classic: Mapping[str, Quest],
    quests: Mapping[str, Any],
    checks: Checks,
) -> int:
    """Run the script and the definition of each trigger side by side, and count."""

    count = 0
    all_steps = [one for _, item in triggers.values() for case in item["cases"]
                 for one in case.get("if", ())]  # fmt: skip
    targets = sorted(
        {(LAYERS.index(c["layer"]), c["named"]) for c in all_steps if c["check"] == "used_on"}
    )
    for name, (script, definition) in triggers.items():
        path = classic._root / f"maps{script}"
        code = compile(path.read_text(encoding="utf-8"), str(path), "exec")
        steps = [one for case in definition["cases"]
                 for one in (*case.get("if", ()), *case["steps"])]  # fmt: skip
        about = {one["quest"] for one in steps if "quest" in one}
        if len(about) > 1:
            raise ConversionError(f"{name}: a trigger about several quests is not compared yet")
        quest = next(iter(about), None)
        old_quest = quests_of_classic[quest] if quest else None
        cases = set(range(len(definition["cases"])))
        for deed in _deeds(definition, old_quest, checks.title_of, targets):
            new = _Trigger(deed, definition, quest, quests, checks.title_of)
            index, prevents, mine = new.act()
            cases.discard(index)  # type: ignore[arg-type]
            returned, theirs, state, safe = _in_classic(
                classic, code, deed, old_quest, definition, checks
            )
            if definition["when"] == "reach":
                returned = prevents  # Nothing else happens there.
            if (
                _same(theirs, mine, checks) is None
                or bool(returned) != prevents
                or state != new.state()
                or safe != new.safe_place
            ):
                raise ConversionError(
                    f"{name}: in {deed}\nClassic: {returned} {theirs}\n         {state}\n"
                    f"here:    {prevents} {mine}\n         {new.state()}"
                )
            count += 1
        if cases:
            raise ConversionError(f"{name}: these cases never come up: {sorted(cases)}")
    return count


def _in_classic(classic: Classic, code: CodeType, deed: Deed, quest, definition, checks: Checks):
    """Return what a script returns and does, and the state of the player afterwards."""

    events: list[Event] = []
    player = _Doer(classic, deed, quest, events)
    if "item" in definition:
        thing = player.FindObject(archname=definition["item"])
    else:
        # Not yes and not no, so that both would be a change.
        thing = _Object(nrof=10, **dict.fromkeys(checks.flags))
    carried = list(player.inv)

    def looks() -> list:
        # The number of a used item is in the inventory, which is compared as well.
        quests = player.quest_container
        return [
            _looks(player)[0],
            _looks(thing),
            None if "item" in definition else thing.nrof,
            [(id(one), _looks(one)) for one in carried if one in player.inv or one is thing],
            quests.magic,
            _notes(quests),
        ]

    before = looks()
    classic._events, classic._meeting = events, None
    exec(code, {"__name__": "trigger", "activator": player, "pl": player, "me": thing})
    returned = None
    result: list[Event] = []
    for event in events:
        if event[0] == "returns":
            returned = event[1]
        elif event[0] == "tell":
            # Classic begins many of these lines with an empty one.
            result.append(("tell", event[1].strip("\n"), event[2] and event[2].lower()))
        else:
            result.append(event)
    if definition["when"] == "pick_up":
        own = {flag: vars(thing)[flag] for flag in checks.flags}
        fields = {checks.flags[flag]: on for flag, on in own.items() if on is not None}
        if fields:
            result.append(("change_item", fields))
        vars(thing).update(dict.fromkeys(checks.flags))
    gone = [id(one) for one in carried if one not in player.inv and one is not thing]
    before[3] = [one for one in before[3] if one[0] not in gone]
    others = list(zip(before, looks()))
    for made in player.inv:
        if not any(made is one for one in carried):
            others.append((_looks(classic._create(made.archname)), _looks(made)))
    result += [("changes something else", old, new) for old, new in others if old != new]
    where = (player.savebed_map, player.bed_x, player.bed_y)
    safe = checks.place_of(*where) if player.savebed_map else None
    state = Meeting.state(SimpleNamespace(_player=player))  # type: ignore[arg-type]
    return returned, result, state, safe


def _purchases(classic: Classic, case: Case, situation: Situation, new: Converted) -> int:
    """Buy everything once in Classic, and compare prices and words. Return how much."""

    trade = case.trade
    assert trade

    def name_of(item: str) -> str:
        return new._title_of({"item": item, **offers[item]})

    offers = {offer["id"]: offer for offer in trade.get("offers", ())}
    offers.update((one["item"], one) for one in trade.get("buys_items", ()))
    new.begin_again()
    if "open_trade" not in repr(new._topics_now()[2]):
        return 0  # Not in this part of a quest.
    visible = set(new._offered())
    count = 0
    for (link, target), (name, *_) in classic.meet(case, situation).offers.items():
        if name not in visible:
            continue
        offer, kind = offers[name], target.partition(" ")[0]
        service = offer.get("service", {})
        of_goods = kind in ("buy", "sell") and not service
        title = target.partition(" ")[2] if of_goods else target
        buy = f"{kind} 1 {title}" if of_goods else f"buy {target}"
        rich = {"has_money": True, "is_strong": True, "level": 7, "food": 0}
        rich["marked"] = _Object()
        tries: list[tuple[str, str, dict[str, Any]]] = []
        if service.get("kind") == "feed":
            tries = [("bought", target, rich), ("not_needed", target, {**rich, "food": 999})]
        elif kind == "sell":
            tries = [("sold", buy, rich)]
        else:
            tries = [("bought", buy, rich), ("too_little_money", buy, {**rich, "has_money": False})]
            if of_goods:
                tries.append(("too_heavy", buy, {**rich, "is_strong": False}))
            if "spell" in offer:
                tries.append(("not_needed", target, rich))
        price = offer["price"] + 7 * offer.get("price_per_player_level", 0)
        for when, message, player in tries:
            meeting = classic.meet(case, situation)
            if kind == "sell" or when == "not_needed" and "spell" in offer:
                _Object(name, title, type=29 if "spell" in offer else 0).InsertInto(
                    meeting._player
                )
            events = meeting.buy(message, player=player)
            paid = [event[1] for event in events if event[0] in ("pays", "gets")]
            texts = [
                event[1]
                for event in events
                if event[0] == "say"
                and not re.match(r"You (pay|receive) |\[title\]|Ah, so you want to buy", event[1])
            ]
            mine = new.after(when, name, title if "spell" in offer else name_of(name))
            done = when in ("bought", "sold") and service.get("kind") != "feed"
            if texts != mine or paid != ([price] if done else []):
                raise ConversionError(
                    f"{case.speaker.id}, {case.npc}: {when} {name}\n"
                    f"Classic: {paid} {texts}\nhere:    {price} {mine}"
                )
            if service and when == "bought":
                _same_service(service, events, meeting._player.food)
            count += 1
        if service and service["kind"] != "feed":
            _service_words(classic.meet(case, situation), link, target, service)
    return count


def _same_service(service: Mapping[str, Any], events: list[Event], food: int) -> None:
    """What Classic casts, or feeds the player with, is what the service says."""

    spell, kind = service.get("spell"), service["kind"]
    done = [event for event in events if event[0] in ("cast", "identify")]
    wanted = [("cast", spell)] if spell else []
    if kind == "identify":
        wanted = [("identify", service["items"])]
    # The kinds are named after the spells, except for one.
    usual = {"end_weakness": "remove_depletion"}.get(kind, kind)
    is_named = spell == f"spell_{usual}" if spell else kind in ("identify", "feed")
    if done != wanted or not is_named or food != service.get("feeds_up_to", 0):
        raise ConversionError(f"{service['name']}: Classic does {done}, and food is {food}")


def _service_words(meeting: "Meeting", link: str, target: str, service) -> None:
    """The window shows a name and a text, which Classic says first."""

    said = [event[1] for event in meeting.buy(target, player={}) if event[0] == "say"]
    texts = [f"[title]{service['name']}[/title]", service["text"]]
    # Nothing is marked in the new game.
    known = [text.replace("a single marked", "a single") for text in said[:2]]
    if texts != known or link.replace("a single marked", "a single") != service["name"]:
        raise ConversionError(f"{target}: other words than in Classic: {said}")


def _fits(name: str, said: list[str], events: list[Event]) -> None:
    """The new server sends at most so many answers and so much text at once."""

    answers = sum(event[0] == "answer" for event in events)
    texts = [event[1] for event in events if event[0] in ("say", "tell", "answer")]
    texts += [event[2] for event in events if event[0] == "show"]
    texts += [max(event[1:], key=len) for event in events if event[0] == "say_one_of"]
    if answers > MOST_ANSWERS or len("\n\n".join(texts).encode()) > MOST_TEXT:
        raise ConversionError(f"{name}: too much for one reply after {said}")


def _same(
    theirs: list[Event], mine: list[Event], checks: Checks
) -> Optional[list[tuple[str, str, str]]]:
    """Return the answers to click on, with their texts last, or None if the two sides differ."""

    answers = []
    if len(theirs) != len(mine):
        return None
    for old, new in zip(theirs, mine):
        if old[0] != new[0]:
            return None
        if old[0] == "give":
            if not checks.same_gift(old[1], old[2], new[1]):
                return None
            continue
        if old[0] == "answer":
            _, text, action, target, npc = old
            if text != new[1] or (action == "close") != (new[2] is None):
                return None
            if npc is not None or new[3] is not None:
                # Somebody else goes on, who has the same path with another name.
                other = (new[3] or "").rpartition(".")[2]
                if other != slug(npc or "") or new[2] != target.lower().replace("_", " "):
                    return None
            if target and new[2] and not npc:
                answers.append((target, new[2], text))
        elif old[0] == "show":
            if old[1:] != new[1:]:
                return None
        elif old[0] == "send_to":
            if checks.place_of(*old[1:]) != new[1]:
                return None
        elif old != new:
            return None
    return answers
