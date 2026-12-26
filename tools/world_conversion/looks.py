"""What others see of the items that somebody wears or holds.

The world gets `figures/looks.json` as one definition, by the picture of an item. The
report says what each item shows. `looks.json` beside this file is kept by hand, and
`docs/WORLD_LOOKS.md` explains all of it.
"""

from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any, Mapping, Optional

from . import ConversionError
from .dyes import DYE, METAL, Dyes
from .names import Names
from .rules import rules
from .source import Thing, Values


TABLE = Path(__file__).with_name("looks.json")
ITEM_LOOKS = "item_looks"
NAME = re.compile(r"[a-z0-9_]{1,40}")
COLOUR = re.compile(r"#[0-9a-f]{6}")
# What one message about a figure can hold, and how many dyes an item can keep.
MOST_PARTS, MOST_COLOURS = 2, 4
NO_PICTURE = "it has no picture"
ON_PURPOSE = "nothing on purpose, by the line of its picture"
# The strongest harm that shows. The first counts if several are equal.
HARM = (("attack_fire", "flames"), ("attack_cold", "frost"), ("attack_electricity", "sparks"))


@lru_cache(maxsize=1)
def by_hand() -> Mapping[str, Any]:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def without_number(picture: str) -> str:
    return re.sub(r"\.\d+$", "", picture)


def magic(fields: Mapping[str, str]) -> str:
    """Return the kind of magic that others see, from the Classic fields of an item."""

    if not int(fields.get("is_magical", "0")) and not int(fields.get("magic", "0")):
        return "none"
    harm = [(int(fields.get(field, "0")), word) for field, word in HARM]
    strongest = max(amount for amount, _ in harm)
    if strongest <= 0:
        return "gleam"
    return next(word for amount, word in harm if amount == strongest)


def in_words(parts: list[Mapping[str, Any]]) -> str:
    """Write a look as one line, such as "sword steel gold, shield woad"."""

    return ", ".join(" ".join([part["name"], *part["colours"]]) for part in parts)


class Looks:
    def __init__(
        self,
        looks: Mapping[str, Any],
        figures: Mapping[str, Any],
        values: Values,
        names: Names,
    ):
        self.values = values
        self.names = names
        self.is_whole_world = True  # Without it, some special looks are nowhere.
        self.colours = [
            {"name": name, "group": group, "colour": colour}
            for group, colours in looks["colours"].items()
            for name, colour in colours.items()
        ]
        self.parts = {
            picture: [{"name": name, "colours": colours} for name, *colours in parts]
            for picture, parts in looks["items"].items()
        }
        self._check()
        self.dyes = Dyes(looks, figures)
        self._definitions: dict[str, dict[str, Any]] = {}
        self._others: dict[tuple[str, str], tuple[dict[str, Any], list[str]]] = {}

    def _check(self) -> None:
        known = {colour["name"] for colour in self.colours}
        if len(known) != len(self.colours):
            raise ConversionError("two colours of looks share a name")
        for colour in self.colours:
            if not NAME.fullmatch(colour["name"]) or not COLOUR.fullmatch(colour["colour"]):
                raise ConversionError(f"bad colour of looks: {colour}")
        for picture, parts in self.parts.items():
            used = {colour for part in parts for colour in part["colours"]}
            if (
                len(parts) > MOST_PARTS
                or len(used) > MOST_COLOURS
                or not used <= known
                or any(
                    not NAME.fullmatch(part["name"]) or len(part["colours"]) > MOST_COLOURS
                    for part in parts
                )
            ):
                raise ConversionError(
                    f"the look of {picture} has a bad name, an unknown colour, more than"
                    f" {MOST_PARTS} parts or more than {MOST_COLOURS} colours"
                )

    def fields(self) -> dict[str, Any]:
        pictures = []
        for picture, parts in sorted(self.parts.items()):
            takes = self.dyes.takes[picture]
            pictures.append(
                {"picture": picture, "parts": parts, **({"takes": takes} if takes else {})}
            )
        return {"colours": self.colours, "pictures": pictures}

    def note(self, thing: Thing, where: Optional[str] = None) -> None:
        """Note what an item shows: a definition, or something at a place."""

        found = self._shown(thing)
        name = thing.name.lower()
        if where is None:
            if found:
                self._definitions[name] = found
        elif found and found != self._shown(Thing(thing.name, (), None, ())):
            key = name, json.dumps(found)
            self._others.setdefault(key, (found, []))[1].append(where.rstrip(":"))

    def _shown(self, thing: Thing) -> Optional[dict[str, Any]]:
        fields = self.values.fields(thing)
        kind = self.names.kind(fields.get("type"))
        table = by_hand()
        if kind not in table["worn"] and kind not in table["without_look"]:
            return None
        if not rules().is_item(self.values, thing):
            return None
        picture = without_number(fields.get("face", ""))
        found: dict[str, Any] = {"kind": kind, "picture": picture, "look": ""}
        if kind in table["without_look"]:
            found["why"] = table["without_look"][kind]
        elif picture in table["not_worn"]:
            found["why"] = table["not_worn"][picture]
        elif not picture:
            found["why"] = NO_PICTURE
        elif picture not in self.parts:
            raise ConversionError(
                f"{thing.name}: the picture {picture} has no line in figures/looks.json"
            )
        elif self.parts[picture]:
            found["look"] = in_words(self.parts[picture])
            found["takes"] = self.dyes.takes[picture]
        else:
            found["why"] = ON_PURPOSE
        # The server only goes by the picture.
        if not found["look"] and self.parts.get(picture):
            raise ConversionError(
                f"{thing.name}: a {kind} shows nothing, but its picture {picture} has a look"
            )
        return {**found, "magic": magic(fields)}

    def report(self) -> dict[str, Any]:
        """Return what every item shows, and the looks that only special items have.

        Special is an artifact, or something at a place, with a look that no plain
        definition has. The special looks must be those of the list kept by hand, so
        that nobody adds one unknowingly.
        """

        artifacts = {name.lower() for name, item in self.values.prototypes.items() if item.settings}
        others = [
            {"definition": name, **found, "places": sorted(places)}
            for (name, _), (found, places) in sorted(self._others.items())
        ]
        plain = {
            found["look"] for name, found in self._definitions.items() if name not in artifacts
        }
        special: dict[str, set[str]] = defaultdict(set)
        for name, found in self._definitions.items():
            if found["look"] and found["look"] not in plain:
                special[found["look"]].add(name)
        for found in others:
            if found["look"] and found["look"] not in plain:
                special[found["look"]].update(
                    f"{found['definition']}: {place}" for place in found["places"]
                )
        known = set(by_hand()["only_special"])
        new = {look: sorted(special[look]) for look in sorted(special.keys() - known)}
        gone = sorted(known - special.keys()) if self.is_whole_world else []
        if new or gone:
            raise ConversionError(
                "the looks that only special items have are not those of only_special in"
                f" {TABLE.name}. Others can tell such an item by its look. New: {new},"
                f" gone: {gone}. See docs/WORLD_LOOKS.md"
            )
        return {
            "definitions": self._definitions,
            "others": others,
            "only_special": {look: sorted(special[look]) for look in sorted(special)},
        }


def look_schema() -> dict[str, Any]:
    """Return the field types that go with `Looks.fields`."""

    text = {"type": "string", "required": True}

    def rows(fields: Mapping[str, Any]) -> dict[str, Any]:
        return {"type": "list", "items": {"type": "object", "fields": fields}}

    colours = {"type": "list", "items": {"type": "string"}, "required": True}
    takes = {"type": "list", "items": {"type": "string", "values": [DYE, METAL]}}
    parts = {**rows({"name": text, "colours": colours}), "required": True}
    return {
        "colours": rows({"name": text, "group": text, "colour": text}),
        "pictures": rows({"picture": text, "parts": parts, "takes": takes}),
    }
