"""The table of clear names: what each Classic field means and is called now.

`python3 -m tools.world_conversion.names` prints the table as a document.
"""

from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Optional

from . import ConversionError


TABLE = Path(__file__).with_name("fields.json")
Entry = Mapping[str, Any]
RANDOM_START = "starts_at_random_moment"
SIMPLE = {
    "integer": "integer",
    "number": "number",
    "rate": "number",
    "text": "string",
    "flag": "boolean",
    "percent": "integer",
}


def companion(entry: Entry) -> Optional[str]:
    """The setting that holds what else Classic's value says.

    For a rate that is its minus sign, and `also` names it for other fields.
    """

    if entry.get("convert") != "rate":
        return entry.get("also")
    group, dot, _ = entry["name"].rpartition(".")
    return group + dot + RANDOM_START


def companion_applies(entry: Entry, value: str) -> bool:
    if entry["convert"] == "rate":
        return value.startswith("-")
    return value == entry["same"][0]


class Names:
    def __init__(self, table: Mapping[str, Any]):
        self.kinds: Mapping[str, str] = table["kinds"]
        self.spells: list[str] = table["spells"]
        self.skills: list[str] = table["skills"]
        self.entries: list[Entry] = table["fields"]
        self.map_settings: list[Entry] = table["map_settings"]
        self.lists: list[Entry] = table["lists"]
        self._by_field: dict[tuple[str, Optional[str]], list[Entry]] = defaultdict(list)
        self._zeros: dict[str, list[tuple[Entry, set[str]]]] = {}
        self._usable: dict[str, set[str]] = defaultdict(set)
        for entry in self.entries:
            for kind in entry.get("kinds", (None,)):
                self._by_field[entry["classic"], kind].append(entry)

    def kind(self, number: Optional[str]) -> str:
        try:
            return self.kinds[number or "0"]
        except KeyError:
            raise ConversionError(f"object type {number} has no name") from None

    def entry(
        self, field: str, kind: str, value_of: Callable[[str], Optional[str]]
    ) -> Entry:
        """Return what a field means for this kind of object.

        A few fields also depend on another one, whose value `value_of` gives.
        """

        for key in ((field, kind), (field, None)):
            for entry in self._by_field.get(key, ()):
                if "when" in entry:
                    other, value = entry["when"]
                    if (value_of(other) or "0") != value:
                        continue
                return entry
        raise ConversionError(f"the field {field} has no name for the kind {kind}")

    def list_entries(self, kind: str) -> dict[str, Entry]:
        """Return the settings of a kind of treasure entry, or part of a faction."""

        return {e["classic"]: e for e in self.lists if kind in e["kinds"]}

    def list_schema(self, *kinds: str) -> dict[str, Any]:
        fields: dict[str, Any] = {}
        for kind in kinds:
            for entry in self.list_entries(kind).values():
                if "name" in entry:
                    self._add(fields, entry["name"], self._type(entry))
        return fields

    def without_neutral_zero(self, kind: str) -> list[tuple[Entry, set[str]]]:
        """Fields that say something even when missing, as Classic reads 0.

        A missing spell is Classic's first spell, for example. With each field
        come all the Classic fields that can say the same.
        """

        if kind not in self._zeros:
            entries = [e for e in self.entries if kind in e.get("kinds", ())]
            self._zeros[kind] = [
                (entry, {e["classic"] for e in entries if e.get("name") == entry["name"]})
                for entry in entries
                if entry.get("on") == "0"
                or entry.get("convert") in ("spell", "skill")
                and "first" not in entry
            ]
        return self._zeros[kind]

    def usable(self, name: str, kind: str) -> bool:
        """Whether a name means something for this kind of object."""

        if not self._usable:
            for entry in self.entries:
                if "name" in entry:
                    kinds = set(entry.get("kinds", self.kinds.values()))
                    self._usable[entry["name"]] |= kinds
                    other = companion(entry)
                    if other:
                        self._usable[other] |= kinds
        return kind in self._usable[name]

    @staticmethod
    def settled(
        entry: Entry, value: str, value_of: Callable[[str], Optional[str]]
    ) -> Optional[str]:
        """Return the value that counts where Classic has two fields for one thing.

        None means that the other field decides.
        """

        if "unless" in entry and value_of(entry["unless"]) is not None:
            return None
        if "either" in entry:
            return max(value_of(field) or "0" for field in entry["either"])
        if "same" in entry and value == entry["same"][0]:
            return value_of(entry["same"][1]) or "0"
        return value

    def material_words(self) -> Mapping[str, str]:
        """Return the words for what things are made of, by Classic's bit."""

        return next(e["values"] for e in self.entries if e["classic"] == "material")

    def schema(self) -> dict[str, Any]:
        """Return the Tilewright field types of every kind of object together."""

        fields: dict[str, Any] = {
            "kind": {"type": "string", "values": list(self.kinds.values())}
        }
        for entry in self.entries:
            if "name" not in entry:
                continue
            self._add(fields, entry["name"], self._type(entry))
            other = companion(entry)
            if other:
                self._add(fields, other, {"type": "boolean"})
        return fields

    def zone_schema(self) -> dict[str, Any]:
        return {entry["name"]: self._type(entry) for entry in self.map_settings}

    def _type(self, entry: Entry) -> dict[str, Any]:
        convert = entry["convert"]
        if convert in SIMPLE:
            return {"type": SIMPLE[convert]}
        if convert in ("spell", "skill", "definition"):
            return {"type": "reference", "target": "proto"}
        if convert in ("material", "treasure_list", "faction"):
            return {"type": "reference", "target": convert}
        if convert == "kind":
            return {"type": "string", "values": list(self.kinds.values())}
        words = {"type": "string", "values": list(entry["values"].values())}
        return {"type": "list", "items": words} if convert == "bits" else words

    @staticmethod
    def _add(fields: dict[str, Any], name: str, new: dict[str, Any]) -> None:
        *groups, last = name.split(".")
        for group in groups:
            fields = fields.setdefault(group, {"type": "object", "fields": {}})
            if fields["type"] != "object":
                raise ConversionError(f"{name}: {group} is a field and a group")
            fields = fields["fields"]
        known = fields.setdefault(last, new)
        if known == new:
            return
        types = {known["type"], new["type"]}
        if types == {"integer", "number"}:
            known["type"] = "number"
        elif types == {"string"} and "values" in known and "values" in new:
            known["values"] = list(dict.fromkeys(known["values"] + new["values"]))
        else:
            raise ConversionError(f"{name} has two types: {known} and {new}")


@lru_cache(maxsize=1)
def names() -> Names:
    return Names(json.loads(TABLE.read_text(encoding="utf-8")))


def _values(entry: Entry) -> str:
    convert = entry["convert"]
    words = ", ".join(entry.get("values", {}).values())
    if convert == "enum" and "0" not in entry["values"]:
        words += "; missing means none of them"
    return {
        "integer": "whole number",
        "rate": "number",
        "flag": "yes or no",
        "enum": f"one of: {words}",
        "bits": f"any of: {words}",
        "kind": "a kind",
        "spell": "spell definition",
        "skill": "skill definition",
        "material": "material definition",
        "treasure_list": "treasure list",
        "faction": "faction",
        "percent": "whole number",
    }.get(convert, convert)


def _changed(entry: Entry) -> str:
    if entry["convert"] == "rate":
        return "times 8"
    if "times" in entry:
        return f"times {entry['times']}"
    if entry.get("on") == "0":
        return "reversed"
    if "also" in entry:
        return f"{entry['same'][0]} sets `{entry['also']}`"
    if "default" in entry:
        return f"missing becomes {entry['default'].rstrip('%')}"
    return f"{entry['on']} is yes" if entry.get("on", "yes") not in ("yes", "true") else ""


def document(table: Names) -> str:
    """Write the whole table as Markdown."""

    lines = [
        "# World fields",
        "",
        "Generated from `tools/world_conversion/fields.json`; do not edit. After a",
        "change there, run",
        "`python3 -m tools.world_conversion.names > docs/WORLD_FIELDS.md`.",
        "",
        "Every field of a converted object or definition, by its new name, with the",
        "Classic field it comes from. A name before a dot is a group. A field that is",
        "missing means no, 0, nothing or the first word listed, unless its note says",
        "otherwise. [World conversion](WORLD_CONVERSION.md) explains the rest.",
        "",
        "`group` and the groups `bag` and `spell` come from no Classic field.",
        "[Groups, bags, levels and spells](WORLD_RULES.md) describes them.",
        "",
    ]

    def table_of(title: str, heads: Iterable[str], rows: Iterable[Iterable[str]]) -> None:
        heads = list(heads)
        lines.extend([f"## {title}", "", "| " + " | ".join(heads) + " |"])
        lines.append("|" + "---|" * len(heads))
        for row in rows:
            cells = (cell.replace("|", "\\|") for cell in row)
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")

    def row(entry: Entry, where: str) -> list[str]:
        cells = [f"`{entry['name']}`", _values(entry), f"`{entry['classic']}`"]
        return [*cells, _changed(entry), where, entry.get("note", "")]

    def of(entry: Entry) -> str:
        where = ", ".join(entry.get("kinds", ())) or "all"
        if "when" in entry:
            where += " with `{}` {}".format(*entry["when"])
        return where

    named = sorted((e for e in table.entries if "name" in e), key=lambda e: e["name"])
    groups: dict[str, list[Entry]] = defaultdict(list)
    for entry in named:
        group, dot, _ = entry["name"].partition(".")
        groups[group if dot else ""].append(entry)
    heads = ("Field", "Value", "Classic", "Changed", "Kinds", "Notes")
    for group in sorted(groups):
        title = f"Group `{group}`" if group else "Fields without a group"
        table_of(title, heads, (row(entry, of(entry)) for entry in groups[group]))
    lines.extend(
        [
            f"Next to a number that was changed \"times 8\", `{RANDOM_START}` says that the",
            "first action comes at a random moment. Classic writes that as a minus sign.",
            "",
            "`ability.not_on_itself_in_combat` comes from an ability without a long range",
            "spell. If its short range spell is a friendly one, such as healing, the monster",
            "does not cast it on itself while it has an enemy. It still helps its friends.",
            "",
        ]
    )
    table_of(
        "Zone settings",
        ("Setting", "Value", "Classic", "Changed", "Notes"),
        ([*r[:4], r[5]] for r in (row(entry, "") for entry in table.map_settings)),
    )
    lines.extend(
        [
            "## Treasure lists and factions",
            "",
            "A treasure list has `entries`, and `picks_one` if it gives only one of them. A",
            "tried entry is in a list that goes through them all, a picked one in a list that",
            "picks one. Tried entries can hold more entries: `then` for what comes on top if",
            "the entry was given, `otherwise` for what is tried if it was not.",
            "",
            "A faction holds its `parents` as a list, the main one first.",
            "",
        ]
    )
    kinds = ("Where", *heads[:4], "Notes")
    for title, wanted in (
        ("Treasure lists", ("tried item", "tried list", "picked item", "picked list")),
        ("Factions", ("faction", "enemy", "parent")),
    ):
        table_of(
            title,
            kinds,
            (
                [", ".join(entry["kinds"]), *r[:4], r[5]]
                for entry in table.lists
                if "name" in entry and set(entry["kinds"]) & set(wanted)
                for r in [row(entry, "")]
            ),
        )
    table_of(
        "Left out",
        ("Classic", "Kinds", "Why"),
        (
            [f"`{entry['classic']}`", of(entry), entry["unused"]]
            for entry in (*table.entries, *table.lists)
            if "unused" in entry
        ),
    )
    return "\n".join(lines)


if __name__ == "__main__":
    print(document(names()), end="")
