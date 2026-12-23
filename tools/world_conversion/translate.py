"""Turn Classic fields into clear names and plain units."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
from typing import Any, Mapping, NamedTuple, Optional

from . import ConversionError
from .names import Entry, Names, random_start
from .source import Material, Thing, Values


# Values with a place of their own, in the format or in the definition.
PLACED_FIELDS = ("x", "y", "layer", "sub_layer", "z")
# What the meaning of other fields can depend on.
DECIDING_FIELDS = ("type", "layer", "sub_type")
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
    def __init__(
        self, names: Names, values: Values, materials: Mapping[str, Material]
    ):
        self.names = names
        self.values = values
        self.materials = material_ids(materials)

    def fields(self, thing: Thing) -> tuple[dict[str, Any], list[LeftOut]]:
        """Translate an object's own fields."""

        base = Thing(thing.name, (), None, ())
        return self._fields(thing, dict(thing.fields), thing.message, base)

    def definition(self, name: str) -> tuple[dict[str, Any], list[LeftOut]]:
        """Translate what an archetype says, or what an artifact changes."""

        source = self.values.prototype(name)
        base = source.base and Thing(source.base, (), None, ())
        thing = Thing(name, (), None, ())
        return self._fields(thing, dict(source.fields), source.message, base or None)

    def setting(self, entry: Entry, value: str) -> Any:
        """Translate one map setting."""

        return self._value(entry, value)

    def _fields(
        self,
        thing: Thing,
        own: dict[str, str],
        message: Optional[str],
        base: Optional[Thing],
    ) -> tuple[dict[str, Any], list[LeftOut]]:
        def value_of(field: str) -> Optional[str]:
            return self.values.get(thing, field)

        def base_value(field: str) -> Optional[str]:
            return self.values.get(base, field) if base else None

        kind = self.names.kind(value_of("type"))
        result: dict[str, Any] = {}
        left_out = []
        changed = base is None or any(
            field in own and own[field] != base_value(field) for field in DECIDING_FIELDS
        )
        if base is None or "type" in own:
            result["kind"] = kind
        if message is not None:
            own["msg"] = message
        if changed and base is not None:
            own = {**self._reinterpreted(thing, own, base), **own}
        if changed:
            # A bow does not shoot Firestorm just because its spell is missing.
            for entry in self.names.without_neutral_zero(kind):
                rivals = [
                    other["classic"]
                    for other in self.names.entries
                    if other.get("name") == entry["name"]
                    and kind in other.get("kinds", ())
                ]
                if all(value_of(field) is None for field in rivals):
                    own.setdefault(entry["classic"], "0")
        for field, value in own.items():
            if field in PLACED_FIELDS or field == "type":
                continue
            entry = self._entry(thing, field)
            if "unused" in entry:
                left_out.append(LeftOut(kind, field, value, entry["unused"]))
                continue
            if entry.get("unless", field) not in own and value_of(entry.get("unless", "")):
                raise ConversionError(f"{thing.name}: {field} comes too late")
            settled = self.names.settled(entry, value, value_of)
            if settled is None:
                continue
            value = settled
            try:
                found = self._value(entry, value)
            except (InvalidOperation, KeyError, IndexError, ValueError):
                raise ConversionError(
                    f"{thing.name}: {field} {value} has no meaning for a {kind}"
                ) from None
            if found is None:
                # Leaving it out only says "none" if nothing else is inherited.
                if self._value(entry, base_value(field) or entry["none"]) is not None:
                    raise ConversionError(f"{thing.name}: {field} cannot be unset")
                continue
            _put(thing, result, entry["name"], found)
            if entry["convert"] == "rate":
                negative = value.startswith("-")
                if negative or (base_value(field) or "").startswith("-"):
                    _put(thing, result, random_start(entry["name"]), negative)
        return result, left_out

    def _entry(self, thing: Thing, field: str) -> Entry:
        def value_of(other: str) -> Optional[str]:
            return self.values.get(thing, other)

        try:
            return self.names.entry(field, self.names.kind(value_of("type")), value_of)
        except ConversionError as error:
            raise ConversionError(f"{thing.name}: {error}") from None

    def _reinterpreted(self, thing, own, base) -> dict[str, str]:
        """Inherited fields that mean something else for this kind of object."""

        found = {}
        for field in self.values.fields(base):
            if field in own or field in PLACED_FIELDS or field == "type":
                continue
            old, new = self._entry(base, field), self._entry(thing, field)
            if "name" in new and any(
                old.get(key) != new.get(key) for key in ("name", "convert", "times", "on")
            ):
                found[field] = self.values.get(base, field)
        return found

    def _value(self, entry: Entry, value: str) -> Any:
        convert = entry["convert"]
        if convert == "text":
            return value
        if convert == "integer":
            return int(value)
        if convert == "number":
            return number(Decimal(value) * Decimal(entry.get("times", "1")))
        if convert == "rate":
            return number(abs(Decimal(value)) * RATE)
        if convert == "flag":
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


def _put(thing: Thing, fields: dict[str, Any], name: str, value: Any) -> None:
    *groups, last = name.split(".")
    for group in groups:
        fields = fields.setdefault(group, {})
    if fields.setdefault(last, value) != value:
        raise ConversionError(f"{thing.name}: two fields disagree about {name}")
