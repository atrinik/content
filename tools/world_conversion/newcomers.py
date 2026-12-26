"""Add what this world has and Classic does not: the dyer of Brynknot, plants to pick, and
pots of special dyes.

All of it is in `newcomers.json`, which is kept by hand, in the form of the world itself.
It comes after the comparison with Classic, which therefore stays as strict as it was.
`docs/WORLD_DYES.md` says who and what this is.
"""

from __future__ import annotations

import copy
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Collection, Mapping, NamedTuple

from . import ConversionError, special_dyes
from .dyes import Dyes, refuse_special_pots
from .trade import table
from .world import CHUNK


TABLE = Path(__file__).with_name("newcomers.json")
KETTLE = "dye_kettle"
# Somebody stands there, or it opens and closes.
OCCUPIED = ("spawn_point", "door", "gate")

Documents = Mapping[str, Any]


class Added(NamedTuple):
    documents: dict[str, Any]  # Only those that are new or have changed.
    report: Mapping[str, Any]


@lru_cache(maxsize=1)
def by_hand() -> Mapping[str, Any]:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def dyer_offers(dyes: Dyes) -> list[dict[str, Any]]:
    """Return everything that a dyer offers: pots, making them, and washing."""

    services = [
        {
            "id": item["id"],
            "service": {key: value for key, value in item.items() if key not in ("id", "price")},
            "price": item["price"],
        }
        for item in table().services["dyer"]
    ]
    return [*dyes.offers(), *services]


def add(documents: Documents, dyes: Dyes, maps: Collection[str]) -> Added:
    """Return the documents of the world that change, and what is in them."""

    known = by_hand()
    if not any(name.startswith(known["maps"]) for name in maps):
        return Added({}, {})  # A small world of the tests.
    if known["plants"].keys() != dyes.table["ingredients"].keys():
        raise ConversionError(f"{TABLE.name}: other plants than in dyes.json")
    dyer = known["dyer"]
    found = {
        f"defs/{kind}/{name}.jsonc": {
            "format": "tilewright.def/1", "type": kind, "id": name, "fields": fields
        }
        for kind, name, fields in (
            ("proto", KETTLE, known["kettle"]),
            ("dialogue", dyer["dialogue"], known["talk"]),
            ("trade", dyer["trade"], {"offers": dyer_offers(dyes)}),
        )
    }
    for path in found:
        if path in documents:
            raise ConversionError(f"{TABLE.name}: Classic has {path} as well")
    taken: set[tuple[int, int]] = set()
    plants = [
        {"at": at, "proto": name} for name, places in known["plants"].items() for at in places
    ]
    for thing in (*known["things"], *plants):
        x, y = thing["at"]
        path, above = (
            f"planes/{known['plane']}/layers/{layer}/{x // CHUNK}_{y // CHUNK}.jsonc"
            for layer in (0, 1)
        )
        if path not in documents:
            raise ConversionError(f"{TABLE.name}: nothing is at {x},{y}")
        tile = [x % CHUNK, y % CHUNK]
        problem = _problem(documents, documents[path], tile)
        if above in documents and _has_something(documents[above], tile):
            problem = "it is under a roof or a floor"
        if (x, y) in taken:
            problem = "it is taken twice"
        if problem:
            raise ConversionError(f"{TABLE.name}: {thing['proto']} cannot be at {x},{y}: {problem}")
        taken.add((x, y))
        chunk = found.setdefault(path, copy.deepcopy(documents[path]))
        chunk["objects"].append({**thing, "at": tile})
    hidden = known["special_dyes"]
    found.update(special_dyes.add({**documents, **found}, dyes, hidden))
    refuse_special_pots({**documents, **found}, dyes.special)
    special_dyes.refuse_other_ways({**documents, **found}, dyes, hidden["quest"])
    return Added(
        found,
        {
            "why": known["why"],
            "dyer": dyer["trade"],
            "plants": {name: len(places) for name, places in known["plants"].items()},
            "special_dyes": {name: value for name, value in hidden.items() if name != "why"},
        },
    )


def _problem(documents: Documents, chunk: Mapping[str, Any], tile: list[int]) -> str:
    """Say why nothing can lie on a tile. Whether there is a way to it is not checked."""

    ground = _floor(chunk, tile)
    if not ground:
        return "there is no ground"
    if "ground" not in _fields(documents, {"proto": ground}).get("terrain", ()):
        return f"nobody can walk on {ground}"
    for thing in chunk["objects"]:
        if thing["at"] == tile:
            fields = _fields(documents, thing)
            if fields.get("blocks_movement") or fields.get("kind") in OCCUPIED:
                return f"{thing['proto']} is in the way"
            if "portal" in thing:
                return f"{thing['proto']} leads away"
    return ""


def _floor(chunk: Mapping[str, Any], tile: list[int]) -> Any:
    x, y = tile
    floor = chunk["terrain"].get("floor")
    width = floor.get("cell_width", 1) if floor else 1
    return floor and floor["palette"].get(floor["rows"][y][x * width : (x + 1) * width])


def _has_something(chunk: Mapping[str, Any], tile: list[int]) -> bool:
    return bool(_floor(chunk, tile)) or any(thing["at"] == tile for thing in chunk["objects"])


def _fields(documents: Documents, thing: Mapping[str, Any]) -> Mapping[str, Any]:
    fields = dict(thing.get("fields", {}))
    name = thing["proto"]
    while name:
        inherited = documents[f"defs/proto/{name}.jsonc"]["fields"]
        fields = {**inherited, **fields}
        name = inherited.get("base")
    return fields
