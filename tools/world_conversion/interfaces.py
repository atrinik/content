"""Read the interface files: what people say, and the quests they give.

Classic turns each speaker of a file into Python classes, one for each state of the
talk, which inherit from each other. This keeps that shape; `dialogue` flattens it.
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Iterator, Mapping, NamedTuple, Optional, Sequence
from xml.parsers import expat

from . import ConversionError


FOLDER = "maps/interfaces"
QUEST_FILE = "quest.xml"
SERVICES_FILE = Path(__file__).with_name("services.xml")
# Who has a script of their own that talks in more than one way.
CHARACTERS_FILE = Path(__file__).with_name("characters.xml")
CHANGES_FILE = Path(__file__).with_name("changes.json")
# Scripts that let many characters offer the same service.
GENERIC = {
    f"/python/generic/{name}.py": (f"services.{name}", base)
    for name, base in (
        ("merchant", "Merchant.Seller"),
        ("bartender", "Tavern.Bartender"),
        ("spell_seller", "Merchant.SpellSeller"),
        ("smith", "Smith.Smith"),
        ("guard", "Guard.Guard"),
    )
}
PART_STATES = ("need_start", "need_finish", "need_complete", "need_complete_before_start")


class Node(NamedTuple):
    tag: str
    attributes: Mapping[str, str]
    line: int
    children: list["Node"]
    texts: list[str]

    def get(self, name: str) -> Optional[str]:
        return self.attributes.get(name) or None  # Classic ignores empty ones.

    @property
    def text(self) -> str:
        return "".join(self.texts)

    def of(self, tag: str) -> Iterator["Node"]:
        return (child for child in self.children if child.tag == tag)


class Part(NamedTuple):
    id: str
    node: Node
    inside: tuple[str, ...]  # The parts around it, the outermost first.


class Quest(NamedTuple):
    id: str
    file: str
    node: Node
    parts: Mapping[str, Part]  # By their own name, in the order of the file.


class State(NamedTuple):
    """One class of a speaker in Classic."""

    name: str  # As in "need_start_get_stick"; empty for the one without a state.
    node: Node
    part: Optional[Part]
    bases: tuple[str, ...]  # Other states of the speaker, or "Module.Class".


class Speaker(NamedTuple):
    id: str
    file: str
    quest: Optional[Quest]
    states: Mapping[str, State]


def parse(data: bytes, path: str) -> Node:
    root: list[Node] = []
    stack: list[Node] = []

    def start(tag: str, attributes: dict[str, str]) -> None:
        node = Node(tag, attributes, parser.CurrentLineNumber, [], [])
        (stack[-1].children if stack else root).append(node)
        stack.append(node)

    def end(_: str) -> None:
        stack.pop()

    def text(data: str) -> None:
        if not stack[-1].children:
            stack[-1].texts.append(data)
        elif data.strip():
            raise ConversionError(
                f"{path}:{parser.CurrentLineNumber}: Classic ignores this text"
            )

    parser = expat.ParserCreate()
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = text
    try:
        parser.Parse(data, True)
    except expat.ExpatError as error:
        raise ConversionError(f"{path}: {error}") from None
    _settings(root[0], path)
    return root[0]


REQUIRED = {
    "quest": ("name",),
    "part": ("uid",),
    "item": ("arch",),
    "response": ("message",),
    "notification": ("message", "delay"),
}
NUMBERS = ("nrof", "remove", "repeat_delay", "num2finish", "delay")


def _settings(node: Node, path: str) -> None:
    for name in REQUIRED.get(node.tag, ()):
        if not node.get(name):
            raise ConversionError(f"{path}:{node.line}: <{node.tag}> has no {name}")
    for name in NUMBERS:
        if node.get(name) and not re.fullmatch("[0-9]+", node.attributes[name]):
            raise ConversionError(f"{path}:{node.line}: {name} is not a number")
    for child in node.children:
        _settings(child, path)


def speaker_id(script: str, name: Optional[str]) -> Optional[str]:
    """Return who speaks when an event runs this script, or None if no talk does.

    A quest file has several speakers, and Classic picks the one with the name of the
    character. `.py` is what Classic makes of the file, and names a speaker directly.
    """

    if script in GENERIC:
        return GENERIC[script][0]
    match = re.fullmatch(r"/interfaces/(.+)\.(?:xml|py)", script)
    if not match:
        return None
    path = match[1]
    if script.endswith("/" + QUEST_FILE):
        if name is None:
            return None
        folder = path.rpartition("/")[0]
        path = f"{folder}/{slug(name)}"
    return path.replace("/", ".")


def slug(name: str) -> str:
    return re.sub(r"\W+", "", name.lower().replace(" ", "_"))


@lru_cache(maxsize=1)
def services() -> Mapping[str, State]:
    """Return what Classic's Python classes say, as if they were interface files."""

    top = parse(SERVICES_FILE.read_bytes(), SERVICES_FILE.name)
    found: dict[str, State] = {}
    for node in top.children:
        base = node.get("inherit")
        if base and base not in found:
            raise ConversionError(f"{SERVICES_FILE.name}:{node.line}: no {base} before it")
        name = node.attributes["state"]
        found[name] = State(name, node, None, (base,) if base else ())
    return found


def simple_speaker(name: str, file: str, *bases: str, words: Optional[str] = None) -> Speaker:
    """Return somebody without an interface file, who has one state."""

    node = Node("interface", {}, 0, [], [])
    if words is not None:
        message = Node("message", {}, 0, [], [words])
        node.children.append(Node("dialog", {"name": "hello"}, 0, [message], []))
    return Speaker(name, file, None, {"": State("", node, None, bases)})


def _check(node: Node, where: str, attributes: Sequence[str], children: Sequence[str]):
    unknown = node.attributes.keys() - set(attributes)
    unknown |= {child.tag for child in node.children} - set(children)
    if unknown:
        raise ConversionError(
            f"{where}:{node.line}: unknown in <{node.tag}>: {', '.join(sorted(unknown))}"
        )


@lru_cache(maxsize=1)
def changes() -> Sequence[Mapping[str, str]]:
    """Return what the new world says otherwise than Classic, on purpose."""

    return json.loads(CHANGES_FILE.read_text(encoding="utf-8"))


def changed(text: bytes, file: str) -> bytes:
    """Return an interface file with the changes for the new world."""

    for change in changes():
        if change["file"] == file:
            old, new = (change[key].encode() for key in ("old", "new"))
            # Findings name lines, so they must stay where they are.
            if text.count(old) != 1 or old.count(b"\n") != new.count(b"\n"):
                raise ConversionError(f"{CHANGES_FILE.name}: not once in {file}: {old!r}")
            text = text.replace(old, new)
    return text


def characters() -> Mapping[str, Speaker]:
    """Return those of characters.xml, as if their file were in a folder `services`."""

    found: dict[str, Speaker] = {}
    for node in parse(CHARACTERS_FILE.read_bytes(), CHARACTERS_FILE.name).children:
        _interface(found, node, f"services/{CHARACTERS_FILE.name}", None, None)
    return found


def load_interfaces(root: Path) -> tuple[dict[str, Speaker], dict[str, Quest]]:
    speakers: dict[str, Speaker] = {}
    quests: dict[str, Quest] = {}
    for path in sorted((root / FOLDER).rglob("*.xml")):
        file = path.relative_to(root).as_posix()
        top = parse(changed(path.read_bytes(), file), file)
        found: dict[str, Speaker] = {}
        _check(top, file, (), ("quest", "interface"))
        for node in top.children:
            if node.tag == "interface":
                _interface(found, node, file, None, None)
                continue
            quest = Quest(path.parent.name, file, node, {})
            if quest.id in quests or path.name != QUEST_FILE:
                raise ConversionError(f"{file}: a second quest, or an unusual place")
            quests[quest.id] = quest
            _check(node, file, ("name", "repeat", "repeat_delay"), ("part", "interface"))
            for child in node.children:
                if child.tag == "interface":
                    _interface(found, child, file, quest, None)
                else:
                    _part(found, child, file, quest, ())
        for speaker in found.values():
            if speaker.id in speakers:
                raise ConversionError(f"{file}: a second speaker {speaker.id}")
            speakers[speaker.id] = speaker
    for script, (name, base) in GENERIC.items():
        file = "maps" + script
        if (root / file).exists():
            speaker = characters().get(name) or simple_speaker(name, file, base)
            speakers[name] = speaker._replace(file=file)
    return speakers, quests


def _part(found, node: Node, file: str, quest: Quest, inside: tuple[str, ...]) -> None:
    _check(
        node, file, ("uid", "name"), ("info", "item", "kill", "interface", "part")
    )
    part = Part(node.attributes["uid"], node, inside)
    # Classic saves the state of a part under its own name, without those around it.
    if part.id in quest.parts:
        raise ConversionError(f"{file}:{node.line}: a second part {part.id}")
    quest.parts[part.id] = part  # type: ignore[index]
    for child in node.children:
        if child.tag == "interface":
            _interface(found, child, file, quest, part)
        elif child.tag == "part":
            _part(found, child, file, quest, (*inside, part.id))


def _interface(
    found: dict[str, Speaker],
    node: Node,
    file: str,
    quest: Optional[Quest],
    part: Optional[Part],
) -> None:
    _check(
        node,
        file,
        ("npc", "npc_id", "property_id", "state", "inherit"),
        ("dialog", "and", "code"),
    )
    folder = file.removeprefix(FOLDER + "/").removesuffix(".xml").replace("/", ".")
    name = node.get("npc_id") or (node.get("npc") and slug(node.attributes["npc"]))
    if name:
        folder = ".".join([*folder.split(".")[:-1], name])
    speaker = found.setdefault(folder, Speaker(folder, file, quest, {}))
    if speaker.quest is not quest:
        raise ConversionError(f"{file}:{node.line}: one speaker inside and outside a quest")
    state = node.get("state") or ""
    if state and part:
        state += "_" + part.id
    bases = []
    for base in (node.get("inherit") or "").split(","):
        base = base.strip()
        if base:
            bases.append("" if base == "interface" else base)
    for base in bases:
        if "." not in base and base not in speaker.states:
            raise ConversionError(f"{file}:{node.line}: no state {base} before this one")
    if state in speaker.states:
        raise ConversionError(f"{file}:{node.line}: a second state {state or 'without name'}")
    speaker.states[state] = State(state, node, part, tuple(bases))  # type: ignore[index]
