"""What Classic keeps in its program, and the new game's groups and bags.

`rules.json` is kept by hand. The levels and spells in it were checked against a
running Classic server. `docs/WORLD_RULES.md` says how each value is used.
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Mapping

from . import ConversionError
from .source import Thing, Values


TABLE = Path(__file__).with_name("rules.json")
LEVELS = "levels"
COLORS = ("green", "blue", "yellow", "orange", "red", "purple")
WHOLE = (
    "mana mana_growth_levels tiles tiles_growth_levels blast_tiles casts_times damage"
    " heals_least heals_most heals_per_level protection_percent protection_most_percent"
    " strength strength_most lasts_growth_levels disease_strength disease_growth_levels"
    " nutrition delay_divisor delay_growth_levels wand_charges_least wand_charges_most"
).split()
NUMBERS = "cast_seconds lasts_seconds lasts_growth_seconds delay_seconds".split()
FLAGS = "is_unfinished only_party works_in_safe_places".split()
WORDS = "path aim rule protects_from".split()
WORD_LISTS = "cures found_in".split()
DEFINITIONS = "casts effect".split()


class Rules:
    def __init__(self, table: Mapping[str, Any]):
        self.groups: list[str] = list(table["groups"])
        self.group_of = {
            kind: group for group, kinds in table["groups"].items() for kind in kinds
        }
        self.without_group: Mapping[str, str] = table["without_group"]
        self.bags: Mapping[str, Mapping[str, Any]] = table["bags"]
        self.not_bags: Mapping[str, str] = table["not_bags"]
        self.levels: list[Mapping[str, int]] = table["levels"]
        self.spells: Mapping[str, Mapping[str, Any]] = table["spells"]
        self.left_out: Mapping[str, str] = table["left_out"]

    @staticmethod
    def is_item(values: Values, thing: Thing) -> bool:
        """Whether a player can see it and pick it up."""

        return not (
            values.integer(thing, "no_pick")
            or values.integer(thing, "sys_object")
            or values.prototype(thing.name).part_of
        )

    def bag(self, values: Values, thing: Thing) -> dict[str, Any]:
        """Say how much lighter a container makes things, if it is a bag.

        An artifact has a factor of its own. It replaces that of a bag for everything,
        and comes on top of that of a bag for one group.
        """

        base = values.prototype(thing.name).base or thing.name
        if base not in self.bags:
            return {}
        plain = self.bags[base]
        percent = round(float(values.get(thing, "weapon_speed") or 1) * 100)
        if percent == 100:
            return dict(plain)
        if "only_for" in plain:
            percent = round(percent * plain["weight_percent"] / 100)
        return {**plain, "weight_percent": percent}

    def fields(self, values: Values, thing: Thing, kind: str) -> dict[str, Any]:
        """Return what the rules add to an object, by dotted name."""

        result: dict[str, Any] = {}
        if kind in self.group_of and self.is_item(values, thing):
            result["group"] = self.group_of[kind]
            if kind == "container":
                bag = self.bag(values, thing)
                result.update((f"bag.{name}", value) for name, value in bag.items())
        if kind == "spell":
            if thing.name not in self.spells:
                raise ConversionError(f"{thing.name}: a spell without values")
            for name, value in self.spells[thing.name].items():
                if name in DEFINITIONS:
                    values.prototype(value)
                    value = value.lower()
                result[f"spell.{name}"] = value
        return result

    def level_table(self) -> dict[str, Any]:
        return {"highest_level": len(self.levels), "levels": self.levels}

    def schema(self) -> dict[str, Any]:
        """Return the field types that go with `fields`."""

        def words(name: str) -> dict[str, Any]:
            found: dict[str, None] = {}
            for spell in self.spells.values():
                value = spell.get(name, [])
                found.update(dict.fromkeys(value if isinstance(value, list) else [value]))
            return {"type": "string", "values": list(found)}

        group = {"type": "string", "values": self.groups}
        spell = {
            **{name: {"type": "integer"} for name in WHOLE},
            **{name: {"type": "number"} for name in NUMBERS},
            **{name: {"type": "boolean"} for name in FLAGS},
            **{name: words(name) for name in WORDS},
            **{name: {"type": "list", "items": words(name)} for name in WORD_LISTS},
            **{name: {"type": "reference", "target": "proto"} for name in DEFINITIONS},
            "sound": {"type": "string"},
        }
        bag = {"weight_percent": {"type": "integer"}, "only_for": group}
        return {
            "group": group,
            "bag": {"type": "object", "fields": bag},
            "spell": {"type": "object", "fields": spell},
        }


def level_schema() -> dict[str, Any]:
    number = {"type": "integer", "required": True}
    row = {name: number for name in ("level", "experience", *COLORS)}
    return {
        "highest_level": number,
        "levels": {"type": "list", "items": {"type": "object", "fields": row}},
    }


@lru_cache(maxsize=1)
def rules() -> Rules:
    return Rules(json.loads(TABLE.read_text(encoding="utf-8")))
