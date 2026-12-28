"""Children and teens: a mark for the server, so that nobody can harm them.

`ages.json` beside this file is kept by hand. Classic has nothing like it, so this comes after
the comparison with Classic. `docs/WORLD_AGES.md` explains it.
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Iterator, Mapping, Optional

from . import ConversionError


TABLE = Path(__file__).with_name("ages.json")
# What each of them looks like, by animation.
PEOPLE = Path(__file__).resolve().parents[2] / "figures" / "people.json"
AGE_GROUP = "age_group"
GROUPS = ("child", "teen", "adult")  # As in the server. Without the mark somebody is an adult.
LOOKS = ("animation", "image")
GIVES = {"loot", "carries"}

Documents = Mapping[str, Any]


@lru_cache(maxsize=1)
def by_hand() -> Mapping[str, Any]:
    return json.loads(TABLE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def looks_by_hand() -> Mapping[str, Mapping[str, Any]]:
    """Return what everybody with a look of their own looks like, by animation."""

    return json.loads(PEOPLE.read_text(encoding="utf-8"))["people"]


def proto_schema() -> dict[str, Any]:
    """Return the new field of a definition. What is placed cannot have it."""

    return {AGE_GROUP: {"type": "string", "values": list(GROUPS)}}


def _wrong(what: str) -> ConversionError:
    return ConversionError(f"{TABLE.name}: {what}")


def add(
    documents: Documents,
    table: Optional[Mapping[str, Any]] = None,
    drawn: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> dict[str, Any]:
    """Return the definitions of children and teens with their mark, and without loot."""

    table, drawn = table or by_hand(), looks_by_hand() if drawn is None else drawn
    if not table["groups"].keys() <= {"child", "teen"}:
        raise _wrong(f"unknown groups: {sorted(table['groups'].keys() - {'child', 'teen'})}")
    paths = {
        document["id"]: path for path, document in documents.items() if path.startswith("defs/proto/")
    }
    group_of: dict[str, str] = {}
    for group, names in table["groups"].items():
        for name in names:
            if name in group_of:
                raise _wrong(f"{name} is there twice")
            if name not in paths:
                raise _wrong(f"there is no {name}")
            group_of[name] = group
    changed = {}
    for name, group in group_of.items():
        document = documents[paths[name]]
        if _of(documents, paths, name, "kind") != "monster":
            raise _wrong(f"{name} is nobody")
        fields = {**document["fields"], AGE_GROUP: group}
        fields.pop("loot", None)
        changed[paths[name]] = {**document, "fields": fields}
    _check({**documents, **changed}, paths, group_of, table["may_carry"])
    _check_looks(documents, paths, group_of, drawn)
    return changed


def _of(documents: Documents, paths: Mapping[str, str], name: str, field: str) -> Any:
    """Return a field of a definition, which may come from what it builds on."""

    while name:
        fields = documents[paths[name]]["fields"]
        if field in fields:
            return fields[field]
        name = fields.get("base", "")
    return None


def _look(field: str, value: Any) -> Any:
    """Return what all pictures of somebody share: `kid1` of `kid1.131`."""

    return value.rpartition(".")[0] or value if field == "image" and value else value


def _inside(thing: Mapping[str, Any]) -> Iterator[Mapping[str, Any]]:
    for item in thing.get("inventory", ()):
        yield item
        yield from _inside(item)


def _things(documents: Documents) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """Yield all that is placed, also what is inside something, with its document."""

    for path, document in documents.items():
        if "/layers/" in path:
            for thing in document["objects"]:
                yield path, thing
                for item in _inside(thing):
                    yield path, item


def _check(
    documents: Documents, paths: Mapping[str, str], group_of: Mapping[str, str], may_carry: Mapping[str, str]
) -> None:
    """Everybody who looks like a child is one, and no child has anything to win or to fight with."""

    looks = {
        (field, _look(field, value))
        for name, group in group_of.items()
        for field in LOOKS
        # A teen has the picture of an adult, for clients that do not know the new one.
        if (field, group) != ("image", "teen")
        and (value := _of(documents, paths, name, field)) is not None
    }
    for name in paths.keys() - group_of.keys():
        for field in LOOKS:
            if (field, _look(field, _of(documents, paths, name, field))) in looks:
                raise _wrong(f"{name} looks like a child or a teen, but has no line")
        if documents[paths[name]]["fields"].get("base") in group_of:
            raise _wrong(f"{name} is made from a child or a teen, but has no line")
    for name in group_of:
        for field in GIVES:
            if _of(documents, paths, name, field) is not None:
                raise _wrong(f"{name} may not have {field}")
    for path, thing in _things(documents):
        name = thing["proto"]
        if name in group_of:
            carried = {item["proto"] for item in _inside(thing)} - may_carry.keys()
            carried |= GIVES & thing.get("fields", {}).keys()
            if carried:
                raise _wrong(f"{name} in {path} may not carry {sorted(carried)}")
        else:
            fields = thing.get("fields", {})
            if any((field, _look(field, fields.get(field))) in looks for field in LOOKS):
                raise _wrong(f"{name} in {path} looks like a child or a teen, but is none")


def _check_looks(
    documents: Documents,
    paths: Mapping[str, str],
    group_of: Mapping[str, str],
    drawn: Mapping[str, Mapping[str, Any]],
) -> None:
    """Every child and teen on a map has a look, and nobody has that of another age."""

    seen = set()
    for path, thing in _things(documents):
        name = thing["proto"]
        look, image = (
            thing.get("fields", {}).get(field) or _of(documents, paths, name, field) for field in LOOKS
        )
        if name in group_of:
            seen.add(look)
        known = drawn.get(look, {})
        if known.get("figure") != group_of.get(name):
            raise _wrong(f"{name} in {path} has a look in people.json that is not for them, or none: {look}")
        if known.get("image", image) != image:
            raise _wrong(f"{look} has another image in people.json than in {path}")
    if drawn.keys() - seen:
        raise _wrong(f"nobody has these looks in people.json: {sorted(drawn.keys() - seen)}")
