"""Hide the scrolls that call the weather: in creatures, in the chests with special dyes, and
as the thanks for a quest.

They, where they are and how often are in `weather_scrolls` of `newcomers.json`, which is kept
by hand. `docs/WORLD_WEATHER.md` says more.
"""

from __future__ import annotations

import copy
from typing import Any, Iterable, Mapping

from . import ConversionError
from .dyes import refuse_sale
from .special_dyes import (
    IN_CHESTS,
    Documents,
    give_to_creatures,
    refuse_other_places,
    thank_for_quest,
)


SCROLLS = "weather_scrolls"
WHAT = "a scroll that calls the weather"


def add(documents: Documents, known: Mapping[str, Any], levels: Iterable[int]) -> dict[str, Any]:
    """Return the documents that change. The special dyes are hidden already, in chests of these levels."""

    found = {
        f"defs/{kind}/{name}.jsonc": {
            "format": "tilewright.def/1", "type": kind, "id": name, "fields": fields
        }
        for kind, name, fields in (
            *(("proto", name, fields) for name, fields in known["scrolls"].items()),
            ("treasure_list", SCROLLS, _list(known)),
        )
    }
    for path in found:
        if path in documents:
            raise ConversionError(f"newcomers.json: Classic has {path} as well")
    give_to_creatures(documents, found, SCROLLS, known["creatures"]["chance_one_in"])
    if min(levels) < known["least_level"]:
        raise ConversionError("newcomers.json: a chest would never have a scroll")
    chests = _path(IN_CHESTS)
    found[chests] = copy.deepcopy(documents[chests])
    found[chests]["fields"]["entries"].append(
        {"list": SCROLLS, "chance_one_in": known["chests"]["chance_one_in"]}
    )
    quest = known["quest"]
    if quest["scroll"] not in known["scrolls"]:
        raise ConversionError(f"newcomers.json: {quest['scroll']} does not call the weather")
    thank_for_quest({**documents, **found}, found, quest["scroll"], quest)
    return found


def _path(name: str) -> str:
    return f"defs/treasure_list/{name}.jsonc"


def _list(known: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "picks_one": True,
        "entries": [
            # An item is an artifact once in twenty times, unless a list says otherwise.
            {
                "item": name,
                "weight": 1,
                "minimum_level": known["least_level"],
                "artifact_chance_percent": 0,
            }
            for name in known["scrolls"]
        ],
    }


def refuse_other_ways(documents: Documents, found: Documents, known: Mapping[str, Any]) -> None:
    """Stop if a trader or anything else has one of the scrolls or leads to them."""

    refuse_sale(documents, known["scrolls"], WHAT)
    quest = known["quest"]
    refuse_other_places(
        documents,
        found,
        WHAT,
        SCROLLS,
        set(known["scrolls"]),
        {_path(IN_CHESTS): {SCROLLS}, f"defs/dialogue/{quest['dialogue']}.jsonc": {quest["scroll"]}},
    )
