"""Looks of their own for people whom Classic draws alike: the thelra, and the guards.

`faces.json` beside this file is kept by hand. The new looks are in `figures/people.json`, by the
name of the animation. Classic has nothing like them, so this comes after the comparison with
Classic. `docs/WORLD_LOOKS.md` explains it.
"""

from __future__ import annotations

from collections import defaultdict
import copy
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Iterator, Mapping, NamedTuple, Optional

from . import ConversionError
from .ages import PEOPLE
from .world import CHUNK, MAPS_FILE
from .young import SPAWN


TABLE = Path(__file__).with_name("faces.json")

Documents = Mapping[str, Any]
Fields = Mapping[str, Any]


@lru_cache(maxsize=1)
def by_hand() -> Fields:
    return json.loads(TABLE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def looks_by_hand() -> Mapping[str, Fields]:
    """Return what grown people of the world look like, by animation."""

    return json.loads(PEOPLE.read_text(encoding="utf-8"))["adults"]


class Added(NamedTuple):
    documents: Mapping[str, Any]
    report: Mapping[str, int]  # How many people have each look.


def _wrong(what: str) -> ConversionError:
    return ConversionError(f"{TABLE.name}: {what}")


def _maps(documents: Documents) -> Mapping[tuple[str, int], list[Fields]]:
    """Return the old maps by plane and layer."""

    found = defaultdict(list)
    for item in documents[MAPS_FILE]["maps"]:
        found[item["plane"], item["layer"]].append(item)
    return found


def _place(maps: Mapping[tuple[str, int], list[Fields]], path: str, tile: list[int]) -> tuple[str, int, int]:
    """Return the old map of a square, and its place there."""

    _, plane, _, layer, name = path.split("/")
    x, y = (
        int(chunk) * CHUNK + at
        for chunk, at in zip(name.removesuffix(".jsonc").split("_"), tile, strict=True)
    )
    found = [
        (item["path"], x - item["at"][0], y - item["at"][1])
        for item in maps[plane, int(layer)]
        if 0 <= x - item["at"][0] < item["size"][0] and 0 <= y - item["at"][1] < item["size"][1]
    ]
    if len(found) != 1:
        raise _wrong(f"{len(found)} maps are at {tile} in {path}")
    return found[0]


def _people(chunk: Fields) -> Iterator[tuple[list[int], dict[str, Any]]]:
    for thing in chunk["objects"]:
        if thing["proto"] == SPAWN:
            for person in thing.get("inventory", ()):
                yield thing["at"], person


def _face(group: Fields, person: Fields, x: int, y: int) -> str:
    """Return the look of one of many, which goes by the place, so that it never changes."""

    faces = group["faces"]
    face = faces[(x + y) % len(faces)]
    name = person.get("fields", {}).get("name")
    if name in group["men"]:
        return group["instead"].get(face, face)
    if name is not None and name not in group["nameless"]:
        raise _wrong(f"{name} is new: a man goes into men, a name that anybody can have into nameless")
    return face


def add(
    documents: Documents,
    table: Optional[Fields] = None,
    looks: Optional[Mapping[str, Fields]] = None,
) -> Added:
    """Return the chunks in which somebody gets another look."""

    table, looks = table or by_hand(), looks_by_hand() if looks is None else looks
    own = {(who["map"], *who["at"]): who for who in table["own"]}
    if len(own) != len(table["own"]) or len({who["animation"] for who in table["own"]}) != len(own):
        raise _wrong("two people are at one place, or have the same look")
    groups = {group["proto"]: group for group in table["groups"]}
    maps, waiting, unseen = _maps(documents), dict(own), {name for g in groups.values() for name in g["men"]}
    found: dict[str, Any] = {}
    report: dict[str, int] = defaultdict(int)
    for path in sorted(path for path in documents if path.startswith("planes/") and "/layers/" in path):
        chunk = None
        for index, (tile, person) in enumerate(_people(documents[path])):
            place = _place(maps, path, tile)
            who, group = own.get(place), groups.get(person["proto"])
            fields = person.get("fields", {})
            if who and (person["proto"], fields.get("name", "")) == (who["proto"], who["name"]):
                if waiting.pop(place, None) is None:
                    raise _wrong(f"{who['animation']} is twice at {place}")
                look = who["animation"]
            elif group and "animation" not in fields:
                look = _face(group, person, *place[1:])
                unseen.discard(fields.get("name"))
            else:
                continue
            report[look] += 1
            if group and look == group["faces"][0]:
                continue  # As it is.
            if look not in looks:
                raise _wrong(f"{look} is not in people.json")
            if chunk is None:
                chunk = found[path] = copy.deepcopy(documents[path])
                people = [person for _, person in _people(chunk)]
            changes = {"animation": look, "image": looks[look]["image"]}
            if group and look in group["women"]:
                changes.update(is_female=True, is_male=False)
            people[index]["fields"] = {**fields, **changes}
    if waiting or unseen:
        raise _wrong(f"not there: {sorted([who['animation'] for who in waiting.values()] + sorted(unseen))}")
    return Added(found, dict(sorted(report.items())))
