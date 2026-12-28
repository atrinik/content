"""The children and teens of the world: who they are, where they are and what they say.

`young.json` beside this file is kept by hand. Some people of Classic become teens, two children
get looks of their own, and new teens come. This is after the comparison with Classic and before
`ages.py`, which marks all of them. `docs/WORLD_AGES.md` explains it.
"""

from __future__ import annotations

import copy
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Mapping, Optional

from . import ConversionError
from .newcomers import _has_something, _problem
from .world import CHUNK


TABLE = Path(__file__).with_name("young.json")
SPAWN = "spawn_point"
LEVEL = 10  # As the other new people. It means nothing, since nobody can fight them.

Documents = Mapping[str, Any]
Fields = Mapping[str, Any]


@lru_cache(maxsize=1)
def by_hand() -> Fields:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def _wrong(what: str) -> ConversionError:
    return ConversionError(f"{TABLE.name}: {what}")


def _says(dialogue: str) -> dict[str, Any]:
    return {"proto": "event_obj", "fields": {"event": {"trigger": "say", "dialogue": dialogue}}}


def _change(chunk: Fields, tile: list[int], who: Fields) -> None:
    """Give somebody who is there another definition, and maybe words."""

    found = [
        inner
        for thing in chunk["objects"]
        if thing["at"] == tile and thing["proto"] == SPAWN
        for inner in thing.get("inventory", ())
        if inner["proto"] == who["proto"] and inner.get("fields", {}).get("name") == who["name"]
    ]
    if len(found) != 1:
        raise _wrong(f"{who['name']} is not at {who['at']}")
    person = found[0]
    person["proto"] = who["becomes"]
    person["fields"] = {**person["fields"], **who.get("fields", {})}
    if "dialogue" in who:
        if "text" in person["fields"] or any(i["proto"] == "event_obj" for i in person.get("inventory", ())):
            raise _wrong(f"{who['name']} already says something")
        person.setdefault("inventory", []).append(_says(who["dialogue"]))


def _place(documents: Documents, chunk: Any, above: str, tile: list[int], who: Fields) -> None:
    """Put somebody new where nobody and nothing is in the way."""

    problem = _problem(documents, chunk, tile)
    has_roof = above in documents and _has_something(documents[above], tile)
    if has_roof != who.get("is_inside", False):
        problem = "it is under a roof" if has_roof else "it has no roof"
    if problem:
        raise _wrong(f"{who['name']} cannot be at {who['at']}: {problem}")
    fields = {
        "kind": "spawned_monster",
        "name": who["name"],
        "animation": who["animation"],
        "direction": who["direction"],
        "level": LEVEL,
        "faction": {"name": who["faction"]},
    }
    person = {"proto": who["proto"], "fields": fields, "inventory": [_says(who["dialogue"])]}
    chunk["objects"].append({"at": tile, "proto": SPAWN, "inventory": [person]})


def add(documents: Documents, table: Optional[Fields] = None) -> dict[str, Any]:
    """Return the documents that are new or change."""

    table = table or by_hand()
    found: dict[str, Any] = {}
    for kind, entries in (
        ("proto", table["definitions"]),
        ("dialogue", table["talks"]),
    ):
        for name, fields in entries.items():
            path = f"defs/{kind}/{name}.jsonc"
            if path in documents:
                raise _wrong(f"Classic has {path} as well")
            found[path] = {"format": "tilewright.def/1", "type": kind, "id": name, "fields": fields}
    said = {who["dialogue"] for who in (*table["changed"], *table["new"]) if "dialogue" in who}
    if said != table["talks"].keys():
        raise _wrong(f"nobody says it, or it is not there: {sorted(said ^ table['talks'].keys())}")
    for who in (*table["changed"], *table["new"]):
        x, y = who["at"]
        path, above = (
            f"planes/{table['plane']}/layers/{layer}/{x // CHUNK}_{y // CHUNK}.jsonc"
            for layer in (0, 1)
        )
        if path not in documents:
            raise _wrong(f"nothing is at {x},{y}")
        chunk = found.setdefault(path, copy.deepcopy(documents[path]))
        tile = [x % CHUNK, y % CHUNK]
        if "becomes" in who:
            _change(chunk, tile, who)
        else:
            _place({**documents, **found}, chunk, above, tile, who)
    return found
