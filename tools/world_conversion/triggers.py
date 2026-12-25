"""Turn scripts that say "when, if, then" into definitions of the type `trigger`.

`triggers.json` holds them, written by hand, with the script that each replaces and
what becomes of all other scripts. The conditions and effects are those of the talks.
`play` runs Classic's own scripts beside them. `docs/WORLD_TRIGGERS.md` describes them.
"""

from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import posixpath
from typing import Any, Iterator, Mapping, NamedTuple, Optional

from . import ConversionError
from .dialogue import CHECKS, EFFECTS, EVENT_TYPE, WHEN
from .interfaces import speaker_id
from .source import LAYERS, Source, Thing, Values


TABLE = Path(__file__).with_name("triggers.json")
MAP_EVENT_TYPE = "127"
SIGN_TYPE = "98"  # Also a magic mouth.
# Effects of a talk that need its window or its speaker.
ONLY_IN_TALKS = {
    "cast", "attack_player", "say_aloud", "say_aloud_one_of", "close", "open_trade", "use_beacon"
}  # fmt: skip
CHECKS_ONLY_IN_TALKS = {
    "speaker_fights_player", "speaker_fights", "speaker_fights_a", "event_option", "has_offers",
    "speaker_uses_bow",
}  # fmt: skip
# Settings of effects and conditions that can be left out.
OPTIONAL = {"named", "fields", "holds", "sets_safe_place"}
UNDECIDED = "nobody has decided this yet"


class Table:
    def __init__(self, table: Mapping[str, Any]):
        self.triggers: Mapping[str, Mapping[str, Any]] = table["triggers"]
        self.waits: Mapping[str, str] = {
            script: owner for owner, scripts in table["waits"].items() for script in scripts
        }

    def owner(self, script: str) -> str:
        """Return what a script waits for. A name with "/" at its end is a folder."""

        fitting = [
            name
            for name in self.waits
            if name == script or name.endswith("/") and script.startswith(name)
        ]
        return self.waits[max(fitting, key=len)] if fitting else UNDECIDED


@lru_cache(maxsize=1)
def table() -> Table:
    return Table(json.loads(TABLE.read_text(encoding="utf-8")))


class Script(NamedTuple):
    """A script that is still in the world, and what it waits for."""

    script: str
    waits_for: str
    places: tuple[str, ...]


def script_of(values: Values, event: Thing, place: str) -> Optional[str]:
    """Return the full path of the script that an event runs.

    `place` is "/map 3,4", because a script can be named from the folder of its map.
    """

    if values.get(event, "type") not in (EVENT_TYPE, MAP_EVENT_TYPE):
        return None
    script = values.get(event, "race")
    # Without a "." it is a word for another plugin, such as that of the arena.
    if not script or script.startswith("/") or "." not in script:
        return script or None
    if not place.startswith("/"):
        raise ConversionError(f"{place}: {script} is named from the folder of a map")
    folder = posixpath.dirname(place.rpartition(" ")[0])
    return posixpath.normpath(posixpath.join(folder, script))


def walk(source: Source) -> Iterator[tuple[str, Thing, Optional[Thing]]]:
    """Return everything in the world with its place, and what it is inside of."""

    def inside(place: str, thing: Thing, owner: Optional[Thing]):
        yield place, thing, owner
        for child in thing.children:
            yield from inside(place, child, thing)

    for path, item in source.maps.items():
        for thing in item.things:
            yield from inside(f"/{path} {thing.get('x', '0')},{thing.get('y', '0')}", thing, None)
    for name, prototype in source.prototypes.items():
        yield from inside(f"in {name}", Thing(name, (), None, prototype.children), None)


class Triggers:
    """The triggers whose scripts are in the world, and the scripts that are left."""

    def __init__(self, source: Source, values: Values):
        self.values = values
        known = table()
        self.by_script = {item["script"]: name for name, item in known.triggers.items()}
        if len(self.by_script) != len(known.triggers):
            raise ConversionError(f"{TABLE.name}: two triggers for one script")
        used: set[str] = set()
        left: dict[str, list[str]] = defaultdict(list)
        named: set[tuple[str, str]] = set()  # Layer and name of what lies on a map.
        for place, thing, owner in walk(source):
            if owner is None and place.startswith("/"):
                named.add((values.get(thing, "layer") or "0", values.get(thing, "name") or ""))
            script = script_of(values, thing, place)
            if not script:
                continue
            speaker = speaker_id(script, values.get(owner, "name") if owner else None)
            if script in self.by_script:
                name = self.by_script[script]
                self._check_place(known.triggers[name], place, thing, owner)
                used.add(name)
            elif speaker not in source.speakers:
                left[script].append(place)
        self.definitions = {
            name: {key: value for key, value in item.items() if key != "script"}
            for name, item in known.triggers.items()
            if name in used
        }
        for name, item in self.definitions.items():
            _check(name, item, source, named)
        self._check_items(source)
        self.scripts = tuple(
            Script(script, known.owner(script), tuple(places))
            for script, places in sorted(left.items())
        )

    @property
    def given(self) -> set[str]:
        """Return the items that triggers give."""

        return {
            step["item"]
            for item in self.definitions.values()
            for case in item["cases"]
            for step in case["steps"]
            if step.get("do") == "give"
        }

    def of(self, event: Thing, place: str) -> Optional[str]:
        """Return the trigger that an event starts."""

        return self.by_script.get(script_of(self.values, event, place) or "")

    def comes_with(self, item: Thing, inside: Thing) -> bool:
        """Say whether this event inside an item is what every such item does."""

        script = self.values.get(inside, "race") or ""
        name = script.startswith("/") and self.of(inside, "")
        return bool(name) and self.definitions[name].get("item") == item.name.lower()

    def _check_place(
        self, trigger: Mapping[str, Any], place: str, event: Thing, owner: Optional[Thing]
    ) -> None:
        def refuse(why: str) -> ConversionError:
            return ConversionError(f"{place}: {trigger['script']} {why}")

        if self.values.get(event, "sub_type") != WHEN[trigger["when"]] or owner is None:
            raise refuse(f"does not run on: {trigger['when']}")
        if event.message is not None or self.values.get(event, "slaying"):
            raise refuse("has settings, which no trigger looks at")
        if trigger.get("item", owner.name.lower()) != owner.name.lower():
            raise refuse(f"is in {owner.name}, not in {trigger['item']}")
        # Reaching a place cannot be prevented, so nothing else may happen there.
        if trigger["when"] == "reach":
            does_more = any(self.values.get(owner, key) for key in ("connected", "walk_off", "fly_off"))
            is_sign = self.values.get(owner, "type") == SIGN_TYPE
            if does_more or not is_sign or self.values.message(owner) is not None:
                raise refuse("would stop what the place itself does")

    def _check_items(self, source: Source) -> None:
        """Every item of a kind must do the same, as only the kind names the trigger."""

        kinds = {item["item"]: name for name, item in self.definitions.items() if "item" in item}
        for place, thing, _ in walk(source):
            name = kinds.get(thing.name.lower())
            if name and place != f"in {thing.name}":
                if not any(self.of(child, place) == name for child in thing.children):
                    raise ConversionError(f"{place}: a {thing.name} without its script")


def _check(name: str, item: Mapping[str, Any], source: Source, named) -> None:
    """Refuse a trigger that the server could not carry out."""

    def refuse(why: str) -> ConversionError:
        return ConversionError(f"{TABLE.name}: {name}: {why}")

    def about(one: Mapping[str, Any], known: Mapping[str, tuple[str, ...]], what: str) -> None:
        settings, extra = known.get(one[what]), {what, "not"} if what == "check" else {what}
        if settings is None:
            raise refuse(f"unknown: {one}")
        wanted = set(settings) - OPTIONAL
        if what == "do":
            wanted.discard("text" if one["do"] in ("give", "teach") else "")
        if not wanted <= one.keys() or not one.keys() <= {*settings, *extra}:
            raise refuse(f"other settings than {', '.join(settings)}: {one}")
        if "quest" in one:
            quest = source.quests.get(one["quest"])
            if not quest or one.get("part", next(iter(quest.parts))) not in quest.parts:
                raise refuse(f"no such quest or part: {one}")
        if one.get("item", item.get("item")) not in items:
            raise refuse(f"no such item: {one}")
        if "help" in one and one["help"] not in source.help_topics:
            raise refuse(f"no such help: {one['help']}")

    items = {None, *(prototype.lower() for prototype in source.prototypes)}
    if item["when"] not in WHEN or (item["when"] == "use_item") != ("item" in item):
        raise refuse("unclear when it starts")
    if item.get("stays_for_others") and item["when"] != "pick_up":
        raise refuse("only what is picked up can stay for others")
    for index, case in enumerate(item["cases"]):
        if not case.keys() <= {"if", "steps", "prevents"}:
            raise refuse(f"unknown settings of a case: {sorted(case)}")
        if "if" not in case and index + 1 < len(item["cases"]):
            raise refuse("a case that always holds must be the last")
        if case.get("prevents") and item["when"] == "reach":
            raise refuse("reaching a place cannot be prevented")
        for check in case.get("if", ()):
            about(check, CHECKS, "check")
            if check["check"] in CHECKS_ONLY_IN_TALKS:
                raise refuse(f"nobody speaks here: {check}")
            if check["check"] == "used_on":
                number = str(LAYERS.index(check["layer"]))
                if item["when"] != "use_item" or (number, check["named"]) not in named:
                    raise refuse(f"nothing to use it on: {check}")
        for step in case["steps"]:
            if "tell" in step:
                if not step.keys() <= {"tell", "color"}:
                    raise refuse(f"other settings than tell and color: {step}")
                continue
            if "do" not in step or step["do"] in ONLY_IN_TALKS:
                raise refuse(f"not a step of a trigger: {step}")
            about(step, EFFECTS, "do")
            if step["do"] == "give" and step.keys() & {"fields", "holds"}:
                raise refuse("an item that differs from its definition is not compared yet")
            if step["do"] == "change_item" and item["when"] != "pick_up":
                raise refuse("only what is picked up can be changed")
