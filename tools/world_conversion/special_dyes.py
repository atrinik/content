"""Hide the pots of special dyes: in creatures, in chests, and as the thanks for a quest.

Where and how often is in `special_dyes` of `newcomers.json`, which is kept by hand.
`docs/WORLD_DYES.md` says why, and how long it takes to find one.
"""

from __future__ import annotations

import copy
from typing import Any, Iterator, Mapping

from . import ConversionError
from .dyes import Dyes, pot_of
from .world import CHUNK


# Which of the pots it is. Creatures and chests have the first list, some of them more often.
POTS = "special_dyes"
IN_CHESTS = "special_dyes_in_chests"
# What makes a treasure list one of a creature.
OF_CREATURES = "mob_"

Documents = Mapping[str, Any]


def add(documents: Documents, dyes: Dyes, known: Mapping[str, Any]) -> dict[str, Any]:
    """Return the documents that change."""

    found = {
        _path("treasure_list", name): {
            "format": "tilewright.def/1", "type": "treasure_list", "id": name, "fields": fields
        }
        for name, fields in _lists(dyes, known).items()
    }
    for path in found:
        if path in documents:
            raise ConversionError(f"newcomers.json: Classic has {path} as well")
    _give_to_creatures(documents, found, known["creatures"]["chance_one_in"])
    _lay_into_chests(documents, found, known)
    _thank_for_quest(documents, found, dyes, known["quest"])
    return found


def _is_of_creatures(path: str) -> bool:
    return path.startswith(_path("treasure_list", OF_CREATURES).removesuffix(".jsonc"))


def _path(kind: str, name: str) -> str:
    return f"defs/{kind}/{name}.jsonc"


def _lists(dyes: Dyes, known: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        POTS: {
            "picks_one": True,
            "entries": [
                # An item is an artifact once in twenty times, unless a list says otherwise.
                {
                    "item": pot_of(dye),
                    "weight": 1,
                    "minimum_level": known["least_level"],
                    "artifact_chance_percent": 0,
                }
                for dye in dyes.special
            ],
        },
        IN_CHESTS: {
            "entries": [
                # The server fills a chest anew only after somebody took something out of it,
                # and one in 120 treasures is nothing at all. So there are always some coins.
                {**known["chests"]["coins"], "chance_percent": 100},
                {"list": known["chests"]["treasure"], "chance_percent": 100},
                {"list": POTS, "chance_one_in": known["chests"]["chance_one_in"]},
            ]
        },
    }


def _give_to_creatures(documents: Documents, found: dict[str, Any], one_in: int) -> None:
    changed = list(filter(_is_of_creatures, documents))
    if not changed:
        raise ConversionError(f"no treasure list starts with {OF_CREATURES}")
    # What another list of creatures leads to would give a second chance.
    inner = {
        entry["list"]
        for path in changed
        for entry in _entries(documents[path]["fields"]["entries"])
        if "list" in entry
    }
    for path in changed:
        if path.rpartition("/")[2].removesuffix(".jsonc") in inner:
            continue
        document = found[path] = copy.deepcopy(documents[path])
        if document["fields"].get("picks_one"):
            raise ConversionError(f"{path} picks one thing, so a pot would be there instead of it")
        document["fields"]["entries"].append({"list": POTS, "chance_one_in": one_in})


def _entries(entries: Any) -> Iterator[Mapping[str, Any]]:
    for entry in entries:
        yield entry
        yield from _entries(entry.get("then", ()))
        yield from _entries(entry.get("otherwise", ()))


def _lay_into_chests(
    documents: Documents, found: dict[str, Any], known: Mapping[str, Any]
) -> None:
    treasure = known["chests"]["treasure"]
    if _path("treasure_list", treasure) not in documents:
        raise ConversionError(f"newcomers.json: there is no treasure list {treasure}")
    taken = set()
    for plane, layer, x, y, level in known["chests"]["at"]:
        where = f"{plane}, level {layer}, {x},{y}"
        path = f"planes/{plane}/layers/{layer}/{x // CHUNK}_{y // CHUNK}.jsonc"
        if (plane, layer, x, y) in taken or path not in documents:
            raise ConversionError(f"newcomers.json: the chest at {where} is not there, or there twice")
        if level < known["least_level"]:
            raise ConversionError(f"newcomers.json: the chest at {where} would never have a pot")
        taken.add((plane, layer, x, y))
        chunk = found.setdefault(path, copy.deepcopy(documents[path]))
        chests = [
            thing
            for thing in chunk["objects"]
            if thing["at"] == [x % CHUNK, y % CHUNK]
            and documents[_path("proto", thing["proto"])]["fields"].get("kind") == "container"
        ]
        if len(chests) != 1:
            raise ConversionError(f"newcomers.json: {len(chests)} chests are at {where}, not one")
        chests[0].setdefault("inventory", []).append(
            {
                "proto": "random_treasure",
                "fields": {"treasure": {"list": IN_CHESTS, "chest_level": level}},
            }
        )


def _thank_for_quest(
    documents: Documents, found: dict[str, Any], dyes: Dyes, quest: Mapping[str, Any]
) -> None:
    if quest["dye"] not in dyes.special:
        raise ConversionError(f"newcomers.json: {quest['dye']} is not a special dye")
    path = _path("dialogue", quest["dialogue"])
    if path not in documents:
        raise ConversionError(f"newcomers.json: nobody has the talk {quest['dialogue']}")
    document = found[path] = copy.deepcopy(documents[path])
    ends = [
        (topic["steps"], place)
        for topic in document["fields"]["topics"]
        for place, step in enumerate(topic["steps"])
        if step.get("do") == "complete_part"
        and (step["quest"], step["part"]) == (quest["quest"], quest["part"])
    ]
    if len(ends) != 1:
        raise ConversionError(f"newcomers.json: {quest['quest']} does not end in one place")
    (steps, place), = ends
    pot = pot_of(quest["dye"])
    text = documents[_path("proto", pot)]["fields"]["text"]
    steps[place:place] = [
        {"say": quest["say"]},
        {
            "do": "give",
            "item": pot,
            "count": 1,
            # Nobody can hand it on. The page is not told, so the text says it.
            "fields": {"vanishes_when_dropped": True, "text": f"{text} {quest['text']}"},
        },
    ]


def refuse_other_ways(
    documents: Documents, found: Documents, dyes: Dyes, known: Mapping[str, Any]
) -> None:
    """Stop if anything else names a special pot or a list with them.

    That covers what a talk hands over, what an item turns into, what an artifact is made
    from and what lies in the world, which `refuse_special_pots` does not look at. Of the
    planes, only those in `found` can have any, because Classic knows neither pots nor lists.
    """

    quest = known["quest"]
    pots = set(map(pot_of, dyes.special))
    secret = pots | {POTS, IN_CHESTS}
    allowed = {
        _path("treasure_list", POTS): pots | {POTS},
        _path("treasure_list", IN_CHESTS): {POTS, IN_CHESTS},
        _path("dialogue", quest["dialogue"]): {pot_of(quest["dye"])},
        **{_path("proto", pot): {pot} for pot in pots},
    }
    in_chests = 0
    for path, document in documents.items():
        if path.startswith("planes/"):
            if path not in found:
                continue
            may = {IN_CHESTS}
        else:
            may = {POTS} if _is_of_creatures(path) else allowed.get(path, set())
        named = [word for word in _words(document) if word in secret]
        if not set(named) <= may:
            wrong = ", ".join(sorted(set(named) - may))
            raise ConversionError(f"{path} leads to a special dye: {wrong}")
        if path.startswith("planes/"):
            in_chests += len(named)
    if in_chests != len(known["chests"]["at"]):
        raise ConversionError(f"{in_chests} places have the list {IN_CHESTS}, not only the chests")


def _words(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for name, inside in value.items():
            yield name
            yield from _words(inside)
    elif isinstance(value, (list, tuple)):
        for inside in value:
            yield from _words(inside)
