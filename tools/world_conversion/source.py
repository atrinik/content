"""Read the authored maps, archetypes and artifacts through the content core."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from functools import partial
import os
from pathlib import Path
from typing import Mapping, NamedTuple, Optional, Sequence

from tools.content_core import Document, Node, parse_bytes, parse_file

from . import ConversionError


MAP_MAGIC = b"arch map\n"
ARTIFACT_SETTINGS = ("Allowed", "affinity", "chance", "copy_artifact", "difficulty")
SYS, FLOOR, MASK, ITEM, ITEM2, WALL, LIVING, EFFECT = range(8)
# Test fixtures and the patterns random dungeons are built from: no player
# ever stands on these.
SKIPPED_MAPS = ("celestial-fixtures/", "python/", "styles/")


class Thing(NamedTuple):
    """One placed or carried object, with its fields as authored."""

    name: str
    fields: tuple[tuple[str, str], ...]
    message: Optional[str]
    children: tuple["Thing", ...]

    def get(self, name: str, default: Optional[str] = None) -> Optional[str]:
        return next((value for key, value in self.fields if key == name), default)


class ClassicMap(NamedTuple):
    path: str  # Relative to maps/, as in "shattered_islands/world_5_66".
    header: Mapping[str, str]
    message: Optional[str]
    things: tuple[Thing, ...]

    @property
    def size(self) -> tuple[int, int]:
        return int(self.header["width"]), int(self.header["height"])


class Prototype(NamedTuple):
    name: str
    fields: Mapping[str, str]
    message: Optional[str]
    children: tuple[Thing, ...] = ()
    base: Optional[str] = None  # The archetype an artifact changes.
    part_of: Optional[str] = None  # The head, for the other parts of a large object.
    settings: Mapping[str, str] = {}  # When random items become this artifact.


class Material(NamedTuple):
    name: Optional[str]
    quality: int
    made_of: str


def _content(
    document: Document, node: Node, *, last_wins: bool = False
) -> tuple[tuple, Optional[str]]:
    """Return an object's fields and message.

    Some archetypes repeat a field. Classic then uses the last value, and so
    does `last_wins`; in a map a repeat is an error.
    """

    fields = tuple((field.name, field.value) for field in node.fields)
    if last_wins:
        fields = tuple(dict(fields).items())
    if len({name for name, _ in fields}) != len(fields) or len(node.messages) > 1:
        raise ConversionError(
            f"{document.path}:{node.span.line}: a field or message is repeated"
        )
    return fields, node.messages[0].text if node.messages else None


def _parse(root: Path, relative: str, format_name: str) -> Document:
    document = parse_file(root, relative, format_name=format_name)
    if not document.valid:
        raise ConversionError(f"{relative}: the content core rejects this file")
    return document


def _children(document: Document, node: Node) -> tuple[Thing, ...]:
    return tuple(_thing(document, document.node(handle)) for handle in node.child_handles)


def _thing(document: Document, node: Node) -> Thing:
    fields, message = _content(document, node)
    return Thing(node.name, fields, message, _children(document, node))


def load_map(root: Path, relative: str) -> ClassicMap:
    document = _parse(root, "maps/" + relative, "map")
    header = document.map_header
    if header is None:
        raise ConversionError(f"{relative}: no map header")
    fields, message = _content(document, header)
    things = tuple(
        _thing(document, node)
        for node in map(document.node, document.top_level_handles)
        if node.kind == "object"
    )
    return ClassicMap(relative, dict(fields), message, things)


def map_paths(root: Path) -> list[str]:
    paths = []
    for path in sorted((root / "maps").rglob("*")):
        relative = path.relative_to(root / "maps").as_posix()
        if path.is_file() and not relative.startswith(SKIPPED_MAPS):
            with path.open("rb") as stream:
                if stream.read(len(MAP_MAGIC)) == MAP_MAGIC:
                    paths.append(relative)
    return paths


def load_maps(root: Path) -> dict[str, ClassicMap]:
    paths = map_paths(root)
    load = partial(load_map, root)
    if len(paths) < 64:
        return {path: load(path) for path in paths}
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        return dict(zip(paths, pool.map(load, paths, chunksize=32)))


def _artifacts(path: Path, relative: str) -> Sequence[Prototype]:
    """Read artifact blocks; the content core parses each Object part."""

    found = []
    name = base = body = None
    depth = 0
    in_message = False
    settings: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if body is not None:
            body.append(line)
            if in_message or line == "msg":
                in_message = line != "endmsg"
            elif line.startswith("arch "):
                depth += 1
            elif line == "end":
                depth -= 1
            if depth:
                continue
            document = parse_bytes(
                "\n".join([*body, ""]).encode(), path=relative, format_name="archetype"
            )
            if not (document.valid and name and base):
                raise ConversionError(f"{relative}: cannot read artifact {name}")
            node = document.node(document.top_level_handles[0])
            fields, message = _content(document, node, last_wins=True)
            children = _children(document, node)
            found.append(
                Prototype(name, dict(fields), message, children, base, None, settings)
            )
            name = base = body = None
            settings = {}
        elif line.startswith("artifact "):
            name = line.split()[1]
        elif line.startswith("def_arch "):
            base = line.split()[1]
        elif line == "Object" or line.startswith("Object "):
            body = [f"Object {name}"]
            depth = 1
        elif line.strip() and not line.startswith("#"):
            key, _, value = line.partition(" ")
            if key not in ARTIFACT_SETTINGS or key in settings:
                raise ConversionError(f"{relative}: unexpected artifact line: {line}")
            settings[key] = value
    if body is not None:
        raise ConversionError(f"{relative}: artifact {name} has no end")
    return found


def load_prototypes(root: Path) -> dict[str, Prototype]:
    """Return every archetype and artifact by name."""

    prototypes: dict[str, Prototype] = {}

    def add(prototype: Prototype, relative: str) -> None:
        if prototype.name in prototypes:
            raise ConversionError(f"{relative}: {prototype.name} is defined twice")
        prototypes[prototype.name] = prototype

    for path in sorted((root / "arch").rglob("*.arc")):
        relative = path.relative_to(root).as_posix()
        document = _parse(root, relative, "archetype")
        head, end = None, 0
        for node in map(document.node, document.top_level_handles):
            fields, message = _content(document, node, last_wins=True)
            between = document.source[end : node.span.start_byte].lower().split()
            part_of = head if b"more" in between else None
            head, end = part_of or node.name, node.span.end_byte
            children = _children(document, node)
            add(
                Prototype(node.name, dict(fields), message, children, None, part_of),
                relative,
            )
    for top in ("arch", "maps"):
        for path in sorted((root / top).rglob("*.art")):
            relative = path.relative_to(root).as_posix()
            for prototype in _artifacts(path, relative):
                add(prototype, relative)
    return prototypes


def load_materials(root: Path, words: Mapping[str, str]) -> dict[str, Material]:
    """Return Classic's numbered materials; `words` names what they are made of."""

    # Classic starts with a material 0 that has no name.
    materials = {"0": Material(None, 100, "none")}
    path = root / "arch/materials"
    block: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line != "end":
            key, _, value = line.partition(" ")
            if key:
                block[key] = value
            continue
        try:
            number = block.pop("material_real")
            item = Material(
                block.pop("name", None),
                int(block.pop("quality", "100")),
                words[block.pop("type")],
            )
        except (KeyError, ValueError) as error:
            raise ConversionError(f"arch/materials: cannot read {error}") from None
        if block or number in materials:
            raise ConversionError(f"arch/materials: unexpected lines in {number}")
        materials[number] = item
    if block:
        raise ConversionError("arch/materials: the last material has no end")
    return materials


class Values:
    """An object's effective values: its own, its artifact's, its archetype's."""

    def __init__(self, prototypes: Mapping[str, Prototype]):
        self.prototypes = prototypes

    def prototype(self, name: str) -> Prototype:
        try:
            return self.prototypes[name]
        except KeyError:
            raise ConversionError(f"unknown archetype or artifact: {name}") from None

    def get(self, thing: Thing, field: str) -> Optional[str]:
        value = thing.get(field)
        prototype = self.prototype(thing.name)
        while value is None:
            value = prototype.fields.get(field)
            if prototype.base is None:
                break
            prototype = self.prototype(prototype.base)
        return value

    def message(self, thing: Thing) -> Optional[str]:
        message = thing.message
        prototype = self.prototype(thing.name)
        while message is None:
            message = prototype.message
            if prototype.base is None:
                break
            prototype = self.prototype(prototype.base)
        return message

    def fields(self, thing: Thing) -> dict[str, str]:
        """Return every effective field, without looking at the message."""

        prototype = self.prototype(thing.name)
        result = {**prototype.fields, **dict(thing.fields)}
        while prototype.base is not None:
            prototype = self.prototype(prototype.base)
            result = {**prototype.fields, **result}
        return result

    def integer(self, thing: Thing, field: str, default: int = 0) -> int:
        value = self.get(thing, field)
        try:
            return default if value is None else int(value)
        except ValueError:
            raise ConversionError(f"{thing.name}: {field} {value} is no integer") from None

    def elevations(self, things: Sequence[Thing]) -> tuple[int, list[int]]:
        """Return the ground height of a tile and the elevation of each object.

        Classic lifts an object by the floor of its own sub-layer, and stands
        creatures on the highest floor. A floor below 0 does not lower items,
        creatures or effects.
        """

        floors: dict[int, int] = {}
        for thing in things:
            if self.integer(thing, "layer") == FLOOR:
                sub_layer = self.integer(thing, "sub_layer")
                if sub_layer in floors:
                    raise ConversionError(f"{thing.name}: two floors in one place")
                floors[sub_layer] = self.integer(thing, "z")
        result = []
        for thing in things:
            layer = self.integer(thing, "layer")
            base = 0
            if layer != FLOOR:
                base = floors.get(self.integer(thing, "sub_layer"), 0)
                if layer in (ITEM, ITEM2, LIVING, EFFECT):
                    base = max(0, base)
            result.append(base + self.integer(thing, "z"))
        return max(floors.values(), default=0), result
