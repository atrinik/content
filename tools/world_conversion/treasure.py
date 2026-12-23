"""Turn treasure lists and factions into definitions."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from .names import Names
from .source import Entry, Faction, TreasureList
from .translate import LeftOut, Translator


# In Classic these go on to the entries after one, and to what follows from it.
CARRIED = ("affinity", "artifact_chance")


def entry_kind(settings: Mapping[str, str], picks_one: bool) -> str:
    what = "item" if "arch" in settings else "list"
    return f"{'picked' if picks_one else 'tried'} {what}"


def treasure_list(
    translator: Translator, source: TreasureList
) -> tuple[dict[str, Any], list[LeftOut]]:
    left_out: list[LeftOut] = []

    def convert(entries: Sequence[Entry], carried: Mapping[str, str]) -> list[Any]:
        result = []
        for entry in entries:
            settings = {**entry.settings}
            for key, value in carried.items():
                settings.setdefault(key, value)
            if not source.picks_one:
                carried = {key: settings[key] for key in CARRIED if key in settings}
            if settings.get("list") == "NONE":
                del settings["list"]
                settings = {"list NONE": "1", **settings}
            kind = entry_kind(settings, source.picks_one)
            fields, unused = translator.listed(kind, settings, source.name)
            left_out.extend(unused)
            for name, following in (("then", entry.yes), ("otherwise", entry.no)):
                if following:
                    fields[name] = convert(following, carried)
            result.append(fields)
        return result

    picks_one = {"picks_one": True} if source.picks_one else {}
    return {**picks_one, "entries": convert(source.entries, {})}, left_out


def faction(
    translator: Translator, source: Faction
) -> tuple[dict[str, Any], list[LeftOut]]:
    left_out: list[LeftOut] = []

    def convert(kind: str, settings: Mapping[str, str]) -> dict[str, Any]:
        fields, unused = translator.listed(kind, settings, source.name)
        left_out.extend(unused)
        return fields

    fields = convert("faction", source.settings)
    if source.parents:
        fields["parents"] = [convert("parent", parent) for parent in source.parents]
    if source.enemies:
        enemies = [convert("enemy", {"enemy": name}) for name in source.enemies]
        fields["enemies"] = [enemy["faction"] for enemy in enemies]
    return fields, left_out


def depth(treasures: Mapping[str, TreasureList]) -> int:
    """How deep `then` and `otherwise` go in the deepest list."""

    def of(entries: Sequence[Entry]) -> int:
        return max((1 + max(of(e.yes), of(e.no)) for e in entries), default=0)

    return max((of(item.entries) for item in treasures.values()), default=1)


def treasure_schema(table: Names, levels: int) -> dict[str, Any]:
    kinds = [f"{how} {what}" for how in ("tried", "picked") for what in ("item", "list")]

    def entries(levels: int) -> dict[str, Any]:
        fields = table.list_schema(*kinds)
        if levels > 1:
            fields.update(then=entries(levels - 1), otherwise=entries(levels - 1))
        return {"type": "list", "items": {"type": "object", "fields": fields}}

    return {"picks_one": {"type": "boolean"}, "entries": entries(levels)}


def faction_schema(table: Names) -> dict[str, Any]:
    parent = {"type": "object", "fields": table.list_schema("parent")}
    return {
        **table.list_schema("faction"),
        "parents": {"type": "list", "items": parent},
        "enemies": {"type": "list", "items": table.list_schema("enemy")["faction"]},
    }
