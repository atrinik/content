"""Add what this world has and Classic does not: the dyer, the tailor, the fisherman and the
barber of Brynknot, plants to pick, pots of special dyes, and scrolls that call the weather.

All of it is in `newcomers.json`, which is kept by hand, in the form of the world itself.
It comes after the comparison with Classic, which therefore stays as strict as it was.
`docs/WORLD_DYES.md`, `docs/WORLD_WEATHER.md` and `docs/WORLD_LOOKS.md` say who and what this is.
"""

from __future__ import annotations

import copy
from fractions import Fraction
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Collection, Mapping, NamedTuple

from . import ConversionError, special_dyes, weather_scrolls
from .dyes import Dyes, refuse_special_pots
from .trade import refuse_profit, table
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

    return [*dyes.offers(), *service_offers("dyer")]


def service_offers(who: str) -> list[dict[str, Any]]:
    """Return the services of `trade.json` that somebody new has."""

    of_offer = ("id", "price", "if")
    return [
        {
            "id": item["id"],
            "service": {key: value for key, value in item.items() if key not in of_offer},
            "price": item["price"],
            **({"if": item["if"]} if "if" in item else {}),
        }
        for item in table().services[who]
    ]


def tailor_offers() -> list[dict[str, Any]]:
    """Return what a tailor sells: every piece of warm clothing, for what it is worth."""

    clothes = by_hand()["tailor"]["clothes"]
    return [{"id": name, "item": name, "price": item["price"]} for name, item in clothes.items()]


def add(documents: Documents, dyes: Dyes, maps: Collection[str]) -> Added:
    """Return the documents of the world that change, and what is in them."""

    known = by_hand()
    if not any(name.startswith(known["maps"]) for name in maps):
        return Added({}, {})  # A small world of the tests.
    if known["plants"].keys() != dyes.table["ingredients"].keys():
        raise ConversionError(f"{TABLE.name}: other plants than in dyes.json")
    dyer, tailor, fisherman = known["dyer"], known["tailor"], known["fisherman"]
    barber = known["barber"]
    found = {
        f"defs/{kind}/{name}.jsonc": {
            "format": "tilewright.def/1", "type": kind, "id": name, "fields": fields
        }
        for kind, name, fields in (
            ("proto", KETTLE, known["kettle"]),
            ("dialogue", dyer["dialogue"], known["talk"]),
            ("trade", dyer["trade"], {"offers": dyer_offers(dyes)}),
            *(("proto", name, fields) for name, fields in tailor["clothes"].items()),
            ("dialogue", tailor["dialogue"], tailor["talk"]),
            ("trade", tailor["trade"], {"offers": tailor_offers()}),
            ("dialogue", fisherman["dialogue"], fisherman["talk"]),
            ("dialogue", barber["dialogue"], barber["talk"]),
            ("trade", barber["trade"], {"offers": service_offers("barber")}),
            ("trigger", barber["mirror"]["trigger"], barber["mirror"]["does"]),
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
        is_covered = above in documents and _has_something(documents[above], tile)
        if is_covered and not thing.get("is_inside"):
            problem = "it is under a roof or a floor"
        if thing.get("is_inside") and not is_covered:
            problem = "it has no roof"
        if (x, y) in taken:
            problem = "it is taken twice"
        if problem:
            raise ConversionError(f"{TABLE.name}: {thing['proto']} cannot be at {x},{y}: {problem}")
        taken.add((x, y))
        chunk = found.setdefault(path, copy.deepcopy(documents[path]))
        own = {key: value for key, value in thing.items() if key != "is_inside"}
        chunk["objects"].append({**own, "at": tile})
    _refuse_profit(documents, tailor["clothes"])
    hidden, scrolls = known["special_dyes"], known["weather_scrolls"]
    found.update(special_dyes.add({**documents, **found}, dyes, hidden))
    levels = [chest[-1] for chest in hidden["chests"]["at"]]
    found.update(weather_scrolls.add({**documents, **found}, scrolls, levels))
    everything = {**documents, **found}
    refuse_special_pots(everything, dyes.special)
    special_dyes.refuse_other_ways(everything, found, dyes, hidden)
    weather_scrolls.refuse_other_ways(everything, found, scrolls)
    return Added(
        found,
        {
            "why": known["why"],
            "dyer": dyer["trade"],
            "tailor": tailor["trade"],
            "plants": {name: len(places) for name, places in known["plants"].items()},
            "special_dyes": {name: value for name, value in hidden.items() if name != "why"},
            "fisherman": fisherman["dialogue"],
            "barber": barber["trade"],
            "weather_scrolls": {
                **{name: scrolls[name] for name in ("least_level", "creatures", "chests", "quest")},
                "scrolls": list(scrolls["scrolls"]),
            },
        },
    )


def _refuse_profit(documents: Documents, clothes: Mapping[str, Any]) -> None:
    """Stop if somebody pays more for clothes than the tailor asks. Nobody else has them."""

    trades = [item["fields"] for path, item in documents.items() if path.startswith("defs/trade/")]
    rows = []
    for offer in tailor_offers():
        item = clothes[offer["item"]]
        pays = [Fraction(0)]
        for trade in trades:
            buys = trade.get("buys", {})
            if item["group"] in buys.get("groups", ()):
                pays.append(Fraction(item["price"] * buys["percent"], 100))
            pays += [
                Fraction(one["price"])
                for one in trade.get("buys_items", ())
                if one["item"] == offer["item"]
            ]
        rows.append(("a tailor", offer, max(pays)))
    refuse_profit(rows, ())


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
