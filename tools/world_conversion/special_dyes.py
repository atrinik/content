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
            "entries": [{"list": POTS, "chance_one_in": known["chests"]["chance_one_in"]}]
        },
    }


def _give_to_creatures(documents: Documents, found: dict[str, Any], one_in: int) -> None:
    changed = list(filter(_is_of_creatures, documents))
    if not changed:
        raise ConversionError(f"no treasure list starts with {OF_CREATURES}")
    for path in changed:
        document = found[path] = copy.deepcopy(documents[path])
        if document["fields"].get("picks_one"):
            raise ConversionError(f"{path} picks one thing, so a pot would be there instead of it")
        document["fields"]["entries"].append({"list": POTS, "chance_one_in": one_in})


def _lay_into_chests(
    documents: Documents, found: dict[str, Any], known: Mapping[str, Any]
) -> None:
    taken = set()
    for plane, layer, x, y in known["chests"]["at"]:
        where = f"{plane}, level {layer}, {x},{y}"
        path = f"planes/{plane}/layers/{layer}/{x // CHUNK}_{y // CHUNK}.jsonc"
        if (plane, layer, x, y) in taken or path not in documents:
            raise ConversionError(f"newcomers.json: the chest at {where} is not there, or there twice")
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
        # The level is only for the list, which gives nothing below it.
        chests[0].setdefault("inventory", []).append(
            {
                "proto": "random_treasure",
                "fields": {"treasure": {"list": IN_CHESTS, "chest_level": known["least_level"]}},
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


def refuse_other_ways(documents: Documents, dyes: Dyes, quest: Mapping[str, Any]) -> None:
    """Stop if any other definition names a special pot or a list with them.

    That covers what a talk hands over, what an item turns into and what an artifact is
    made from, which `refuse_special_pots` does not look at.
    """

    pots = set(map(pot_of, dyes.special))
    allowed = {
        _path("treasure_list", POTS): pots | {POTS},
        _path("treasure_list", IN_CHESTS): {POTS, IN_CHESTS},
        _path("dialogue", quest["dialogue"]): {pot_of(quest["dye"])},
        **{_path("proto", pot): {pot} for pot in pots},
    }
    for path, document in documents.items():
        if not path.startswith("defs/"):
            continue
        named = {word for word in _words(document) if word in pots or word in (POTS, IN_CHESTS)}
        may = {POTS} if _is_of_creatures(path) else allowed.get(path, set())
        if not named <= may:
            raise ConversionError(f"{path} leads to a special dye: {', '.join(sorted(named - may))}")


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
