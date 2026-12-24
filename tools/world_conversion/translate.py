"""Turn Classic fields into clear names and plain units."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
from typing import Any, Mapping, NamedTuple, Optional

from . import ConversionError
from .names import Entry, Names, companion, companion_applies
from .rules import rules
from .source import Material, Source, Thing, Values


# Values with a place of their own, in the format or in the definition.
PLACED_FIELDS = ("x", "y", "layer", "sub_layer", "z")
RATE = Decimal(8)  # A rate per tick of 0.125 seconds, as a rate per second.


class LeftOut(NamedTuple):
    kind: str
    field: str
    value: str
    why: str


def number(value: Decimal) -> Any:
    return int(value) if value == value.to_integral_value() else float(value)


def material_ids(materials: Mapping[str, Material]) -> dict[str, str]:
    """Name materials by their word, with the quality where several share it."""

    words = {
        key: re.sub(r"[^a-z0-9]+", "_", item.name or item.made_of)
        for key, item in materials.items()
    }
    shared = [word for word in words.values() if list(words.values()).count(word) > 1]
    ids = {
        key: f"{word}_{materials[key].quality}" if word in shared else word
        for key, word in words.items()
    }
    if len(set(ids.values())) != len(ids):
        raise ConversionError("two materials share a name and quality")
    return ids


class Translator:
    def __init__(self, names: Names, values: Values, source: Source):
        self.names = names
        self.values = values
        self.rules = rules()
        self.materials = material_ids(source.materials)
        self.lists = {"treasure_list": source.treasures, "faction": source.factions}
        self._known: dict[tuple, dict[str, Any]] = {}

    def fields(self, thing: Thing) -> tuple[dict[str, Any], list[LeftOut]]:
        """Translate what an object changes about its definition."""

        return self._fields(thing, thing.fields, Thing(thing.name, (), None, ()))

    def group(self, thing: Thing) -> Optional[str]:
        """Return the group of an item, or None if it has none or is no item."""

        return self._everything(thing).get("group")

    def definition(self, name: str) -> tuple[dict[str, Any], list[LeftOut]]:
        """Translate what an archetype says, or what an artifact changes."""

        source = self.values.prototype(name)
        base = Thing(source.base, (), None, ()) if source.base else None
        return self._fields(
            Thing(name, (), None, ()), tuple(source.fields.items()), base
        )

    def listed(
        self, kind: str, classic: Mapping[str, str], where: str
    ) -> tuple[dict[str, Any], list[LeftOut]]:
        """Translate a treasure entry, or a part of a faction."""

        table = self.names.list_entries(kind)
        result: dict[str, Any] = {}
        left_out = []
        for field, value in classic.items():
            entry = table.get(field)
            if entry is None:
                raise ConversionError(f"{where}: {field} has no name for a {kind}")
            if "only" in entry and not re.fullmatch(entry["only"], value):
                raise ConversionError(f"{where}: {field} {value} has no name yet")
            if entry.get("unless") in classic:
                raise ConversionError(f"{where}: both {field} and {entry['unless']}")
            if "unused" in entry:
                left_out.append(LeftOut(kind, field, value, entry["unused"]))
                continue
            try:
                if "range" in entry:
                    self._check_range(value, *entry["range"])
                result[entry["name"]] = self._value(entry, value)
            except ConversionError as error:
                raise ConversionError(f"{where}: {error}") from None
            except (InvalidOperation, ValueError):
                raise ConversionError(f"{where}: {field} {value} has no meaning") from None
        for field, entry in table.items():
            if "default" in entry and not {field, entry.get("unless")} & classic.keys():
                result[entry["name"]] = self._value(entry, entry["default"])
        return result, left_out

    @staticmethod
    def _check_range(value: str, low: int, high: int = 2**31 - 1) -> None:
        if not re.fullmatch("-?[0-9]+", value) or not low <= int(value) <= high:
            raise ValueError(value)

    def setting(self, entry: Entry, value: str) -> Any:
        """Translate one map setting."""

        return self._value(entry, value)

    def _fields(
        self, thing: Thing, own: tuple[tuple[str, str], ...], base: Optional[Thing]
    ) -> tuple[dict[str, Any], list[LeftOut]]:
        if thing == base:
            return {}, []
        kind = self.names.kind(self.values.get(thing, "type"))
        left_out = []
        for field, value in own:
            if field not in PLACED_FIELDS and field != "type":
                entry = self._entry(thing, field)
                if "unused" in entry:
                    left_out.append(LeftOut(kind, field, value, entry["unused"]))
        inherited = self._everything(base) if base else {}
        result = self._everything(thing)
        for name in inherited.keys() - result.keys():
            if self.names.usable(name, kind):
                if not isinstance(inherited[name], bool):
                    raise ConversionError(f"{thing.name}: {name} cannot be unset")
                result[name] = False
        nested: dict[str, Any] = {}
        for name, value in result.items():
            if name not in inherited or inherited[name] != value:
                *groups, last = name.split(".")
                fields = nested
                for group in groups:
                    fields = fields.setdefault(group, {})
                fields[last] = value
        return nested, left_out

    def _everything(self, thing: Thing) -> dict[str, Any]:
        """Translate all an object has, its own and inherited, by dotted name."""

        key = thing.name, thing.fields, thing.message
        if key not in self._known:
            self._known[key] = self._translate(thing)
        return self._known[key]

    def _translate(self, thing: Thing) -> dict[str, Any]:
        classic = self.values.fields(thing)
        kind = self.names.kind(classic.pop("type", None))
        message = self.values.message(thing)
        if message is not None:
            classic["msg"] = message
        # An ability casts Firestorm if its spell is missing.
        for entry, rivals in self.names.without_neutral_zero(kind):
            if not classic.keys() & rivals:
                classic[entry["classic"]] = "0"
        result: dict[str, Any] = {"kind": kind}

        def put(name: str, value: Any) -> None:
            if result.setdefault(name, value) != value:
                raise ConversionError(f"{thing.name}: two fields disagree about {name}")

        for field, value in classic.items():
            if field in PLACED_FIELDS:
                continue
            entry = self._entry(thing, field)
            if "unused" in entry:
                continue
            settled = self.names.settled(entry, value, classic.get)
            if settled is None:
                continue
            try:
                found = self._value(entry, settled)
            except (InvalidOperation, KeyError, IndexError, ValueError):
                raise ConversionError(
                    f"{thing.name}: {field} {value} has no meaning for a {kind}"
                ) from None
            if found is not None:
                put(entry["name"], found)
            other = companion(entry)
            if other and companion_applies(entry, value):
                put(other, True)
        for name, value in self.rules.fields(self.values, thing, kind).items():
            put(name, value)
        return result

    def _entry(self, thing: Thing, field: str) -> Entry:
        def value_of(other: str) -> Optional[str]:
            return self.values.get(thing, other)

        try:
            return self.names.entry(field, self.names.kind(value_of("type")), value_of)
        except ConversionError as error:
            raise ConversionError(f"{thing.name}: {error}") from None

    def _value(self, entry: Entry, value: str) -> Any:
        convert = entry["convert"]
        if convert == "text":
            return value
        if convert == "integer":
            return int(value)
        if convert == "percent":
            if not value.endswith("%"):
                raise ValueError(value)
            return int(value[:-1])
        if convert == "number":
            return number(Decimal(value) * Decimal(entry.get("times", "1")))
        if convert == "rate":
            return number(abs(Decimal(value)) * RATE)
        if convert == "flag":
            if entry.get("on") in ("yes", "true"):
                if value != entry["on"]:
                    raise ValueError(value)
                return True
            on = entry.get("on", "1")
            if int(value) not in (0, int(on) or 1):
                raise ValueError(value)
            return int(value) == int(on)
        if convert == "enum":
            return entry["values"][str(int(value))]
        if convert == "bits":
            return self._bits(entry["values"], int(value))
        if convert == "kind":
            return self.names.kind(value)
        if value == entry.get("none"):
            return None
        if convert == "material":
            return self.materials[value]
        if convert in self.lists:
            if value not in self.lists[convert]:
                raise ConversionError(f"unknown {convert.replace('_', ' ')}: {value}")
            return value.lower()
        if convert in ("spell", "skill"):
            numbered = self.names.spells if convert == "spell" else self.names.skills
            place = int(value) - entry.get("first", 0)
            if place < 0:
                raise ValueError(value)
            value = numbered[place]
        self.values.prototype(value)
        return value.lower()

    @staticmethod
    def _bits(words: Mapping[str, str], value: int) -> list[str]:
        """List what a bit mask includes. A mask of 15 or 16 ones means all."""

        known = sum(map(int, words))
        if value in (0x7FFF, 0xFFFF):
            value = known
        if value < 0 or value & ~known:
            raise ValueError(value)
        return [word for bit, word in words.items() if value & int(bit)]
