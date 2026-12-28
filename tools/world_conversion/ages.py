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
AGE_GROUP = "age_group"
GROUPS = ("child", "teen", "adult")  # As in the server. Without the mark somebody is an adult.
LOOKS = ("animation", "image")

Documents = Mapping[str, Any]


@lru_cache(maxsize=1)
def by_hand() -> Mapping[str, Any]:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def proto_schema() -> dict[str, Any]:
    """Return the new field of a definition. What is placed cannot have it."""

    return {AGE_GROUP: {"type": "string", "values": list(GROUPS)}}


def _wrong(what: str) -> ConversionError:
    return ConversionError(f"{TABLE.name}: {what}")


def add(
    documents: Documents,
    table: Optional[Mapping[str, Any]] = None,
    is_whole_world: bool = True,
) -> dict[str, Any]:
    """Return the definitions of children and teens with their mark."""

    table = table or by_hand()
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
                if is_whole_world:
                    raise _wrong(f"there is no {name}")
                continue
            group_of[name] = group
    changed = {}
    for name, group in group_of.items():
        document = documents[paths[name]]
        if _of(documents, paths, name, "kind") != "monster":
            raise _wrong(f"{name} is nobody")
        fields = {**document["fields"], AGE_GROUP: group}
        changed[paths[name]] = {**document, "fields": fields}
    _check(documents, paths, group_of, table["may_carry"])
    return changed


def _of(documents: Documents, paths: Mapping[str, str], name: str, field: str) -> Any:
    """Return a field of a definition, which may come from what it builds on."""

    while name:
        fields = documents[paths[name]]["fields"]
        if field in fields:
            return fields[field]
        name = fields.get("base", "")
    return None


def _things(documents: Documents) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """Yield all that is placed, also what is inside something, with its document."""

    for path, document in documents.items():
        if "/layers/" in path:
            left = list(document["objects"])
            while left:
                thing = left.pop()
                yield path, thing
                left.extend(thing.get("inventory", ()))


def _check(
    documents: Documents, paths: Mapping[str, str], group_of: Mapping[str, str], may_carry: Mapping[str, str]
) -> None:
    """Everybody who looks like a child is one, and no child has anything to win or to fight with."""

    looks = {
        (field, value)
        for name in group_of
        for field in LOOKS
        if (value := _of(documents, paths, name, field)) is not None
    }
    for name in paths.keys() - group_of.keys():
        for field in LOOKS:
            if (field, _of(documents, paths, name, field)) in looks:
                raise _wrong(f"{name} looks like a child or a teen, but has no line")
        if documents[paths[name]]["fields"].get("base") in group_of:
            raise _wrong(f"{name} is made from a child or a teen, but has no line")
    for path, thing in _things(documents):
        name = thing["proto"]
        if name in group_of:
            carried = {item["proto"] for item in thing.get("inventory", ())} - may_carry.keys()
            if carried:
                raise _wrong(f"{name} in {path} may not carry {sorted(carried)}")
        else:
            fields = thing.get("fields", {})
            if any((field, fields.get(field)) in looks for field in LOOKS):
                raise _wrong(f"{name} in {path} looks like a child or a teen, but is none")
