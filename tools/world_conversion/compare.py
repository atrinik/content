"""Read a written world back and compare it with the authored maps.

This works from the files and the documented format, so that a mistake in the
code that placed or wrote something shows up here. It shares the reading of the
source with that code, including Values.elevations, which has its own unit test,
and the table of names with its rules for which field counts.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal
import json
from pathlib import Path
import posixpath
from typing import Any, Iterable, Mapping, NamedTuple, Optional, Sequence

from . import ConversionError
from .dialogue import BROKEN, PYTHON, SERVICE, UNUSED
from .interfaces import speaker_id
from .layout import LOOP, OFFSETS, filename_coordinates
from .names import Entry, Names, companion, companion_applies, names
from .play import Case, Checks, Classic, Outcome, asked, play
from .rules import LEVELS, TABLE
from .source import (
    INTO_SOLID,
    ClassicMap,
    Faction,
    Material,
    Prototype,
    Source,
    Thing,
    TreasureList,
    Values,
)


EXIT_TYPE = 66
UP, DOWN = 9, 10
# Directions 1 to 8, clockwise from north.
STEPS = ([0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1])


class _Entry(NamedTuple):
    item: Mapping[str, Any]
    elevation: int
    portal: Optional[Mapping[str, Any]]


class _World(NamedTuple):
    tiles: dict[tuple, list[_Entry]]
    heights: dict[tuple, int]
    zones: dict[tuple, Mapping[str, Any]]
    seams: list[tuple[tuple, Mapping[str, Any]]]


Flat = Mapping[str, Any]
PLACED = ("x", "y", "layer", "sub_layer", "z")
TALKS = {"event.dialogue", "event.script"}
OBJECT_KEYS = set("at proto layer sub_layer z fields inventory portal".split())


def _flat(fields: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    """Write nested fields as one level of names with dots."""

    result: dict[str, Any] = {}
    for key, value in fields.items():
        if isinstance(value, dict):
            result.update(_flat(value, f"{prefix}{key}."))
        else:
            result[prefix + key] = value
    return result


class _Fields:
    """Turns clear names back into Classic's fields, and compares the two."""

    def __init__(
        self, values: Values, table: Names, layers: list[str], speakers: Iterable[str]
    ):
        self.values = values
        self.speakers = speakers
        self.table = table
        self.layers = layers
        self.material_numbers: dict[str, str] = {}
        self.definitions: dict[str, Flat] = {}  # With what they inherit.
        self.left_out: Counter[tuple[str, str, str]] = Counter()
        self._good: set[tuple] = set()
        self.rules = _read(TABLE)

    def materials(self, definitions, materials: Mapping[str, Material]) -> None:
        numbers = {tuple(item): number for number, item in materials.items()}
        for item in definitions:
            fields = item["fields"]
            known = fields.get("name"), fields["quality_percent"], fields["made_of"]
            if known not in numbers:
                raise ConversionError(f"material {item['id']} is not in the source")
            self.material_numbers[item["id"]] = numbers.pop(known)
        if numbers:
            raise ConversionError(f"the world lacks materials: {sorted(numbers)}")

    def check(self, thing: Thing, own: Flat, inherited: Flat, source: Thing) -> None:
        """Compare an object, or a definition whose own fields `source` holds."""

        key = thing.name, source.fields, source.message, repr(own)
        if key not in self._good:
            self._check(thing, own, inherited)
            self._good.add(key)
        kind = self.table.kind(self.values.get(thing, "type"))
        for field, value in source.fields:
            if field not in PLACED and field != "type":
                if "unused" in self._entry(thing, field, kind):
                    self.left_out[kind, field, value] += 1

    def _entry(self, thing: Thing, field: str, kind: str) -> Entry:
        return self.table.entry(field, kind, lambda other: self.values.get(thing, other))

    def _check(self, thing: Thing, own: Flat, inherited: Flat) -> None:
        classic = self.values.fields(thing)
        found = {**inherited, **own}
        kind = self.table.kind(classic.pop("type", None))
        message = self.values.message(thing)
        if message is not None:
            classic["msg"] = message
        if found.get("kind") != kind:
            raise ConversionError(f"{thing.name}: the kind is not {kind}")
        from_rules = self._from_rules(thing, kind, found)
        for name, value in from_rules.items():
            if found.get(name) != value:
                raise ConversionError(f"{thing.name}: {name} is not {value}")
        explained = {"kind", *from_rules}
        for field, value in classic.items():
            if field in PLACED:
                continue
            entry = self._entry(thing, field, kind)
            if "unused" in entry:
                continue
            name = entry["name"]
            explained.add(name)
            settled = self.table.settled(entry, value, classic.get)
            if settled is None:
                continue
            authored, value = value, settled
            good = self.same(entry, value, found.get(name))
            other = companion(entry)
            if other:
                explained.add(other)
                applies = companion_applies(entry, authored)
                good = good and found.get(other, False) == applies
            if not good:
                raise ConversionError(
                    f"{thing.name}: {field} {value} became {name} {found.get(name)}"
                )
        for entry, rivals in self.table.without_neutral_zero(kind):
            if not classic.keys() & rivals:
                explained.add(entry["name"])
                if not self.same(entry, "0", found.get(entry["name"])):
                    raise ConversionError(f"{thing.name}: {entry['name']} is missing")
        for name in found.keys() - explained:
            # A definition can say more than its object, if that is of another kind.
            if name == "layer" and name not in own:
                continue
            if name in own:
                good = own[name] is False and inherited.get(name) is True
            else:
                good = found[name] is False or not self.table.usable(name, kind)
            if not good:
                raise ConversionError(f"{thing.name}: {name} comes from nowhere")

    def _from_rules(self, thing: Thing, kind: str, found: Flat) -> Flat:
        """Return what `rules.json` says about an object, by dotted name."""

        table, proto = self.rules, self.values.prototype(thing.name)
        result: dict[str, Any] = {}
        if kind == "spell":
            for name, value in table["spells"][thing.name].items():
                is_name = name in ("casts", "effect")
                result[f"spell.{name}"] = value.lower() if is_name else value
        hidden = [self.values.integer(thing, name) for name in ("no_pick", "sys_object")]
        if any(hidden) or proto.part_of:
            return result
        groups = [group for group, kinds in table["groups"].items() if kind in kinds]
        if groups:
            (result["group"],) = groups
        if kind == "container" and (proto.base or thing.name) in table["bags"]:
            bag = table["bags"][proto.base or thing.name]
            factor = Decimal(self.values.get(thing, "weapon_speed") or 1)
            if factor != 1 and "only_for" not in bag:
                percent = factor * 100
            else:
                percent = factor * bag["weight_percent"]
            result["bag.weight_percent"] = percent
            if "only_for" in bag:
                result["bag.only_for"] = bag["only_for"]
        return result

    def same(self, entry: Entry, value: str, found: Any) -> bool:
        """Whether a translated value still says what Classic's value says."""

        convert = entry["convert"]
        if found is None:
            return value == entry.get("none")
        if convert == "text":
            return found == value
        if convert in ("definition", "treasure_list", "faction"):
            return found == value.lower()
        if convert == "percent":
            return value == f"{found}%"
        if convert == "flag":
            if entry.get("on") in ("yes", "true"):
                return found is True and value == entry["on"]
            return found is (Decimal(value) == Decimal(entry.get("on", "1")))
        if convert == "rate":
            return Decimal(str(found)) / 8 == abs(Decimal(value))
        if convert == "enum":
            return entry["values"].get(str(int(value))) == found
        if convert == "kind":
            return self.table.kinds.get(value) == found
        if convert == "material":
            return self.material_numbers[found] == value
        if convert == "spell":
            return self.table.spells.index(found) == int(value)
        if convert == "skill":
            return self.table.skills.index(found) + entry.get("first", 0) == int(value)
        if convert == "bits":
            bits = {word: int(bit) for bit, word in entry["values"].items()}
            total = sum(bits[word] for word in found)
            everything = len(found) == len(bits) and value in ("32767", "65535")
            return everything or total == int(value)
        return Decimal(str(found)) / Decimal(entry.get("times", "1")) == Decimal(value)

    def check_listed(
        self, kind: str, classic: Mapping[str, str], found: Mapping[str, Any], where: str
    ) -> None:
        """Compare a treasure entry, or a part of a faction."""

        expected = {}
        for field, entry in self.table.list_entries(kind).items():
            value = classic.get(field)
            if value is None and entry.get("unless") not in classic:
                value = entry.get("default")
            elif value is not None and "unused" in entry:
                self.left_out[kind, field, value] += 1
                continue
            if value is not None:
                expected[entry["name"]] = entry, value
        if found.keys() != expected.keys():
            raise ConversionError(f"{where}: a {kind} has other settings: {found}")
        for name, (entry, value) in expected.items():
            if not self.same(entry, value, found[name]):
                raise ConversionError(f"{where}: {value} became {name} {found[name]}")

    def with_script(self, thing: Thing, own: Flat, owner: Optional[Thing]) -> Flat:
        """Put Classic's script back where an event names a dialogue."""

        script = self.values.get(thing, "race") or ""
        name = self.values.get(owner, "name") if owner else None
        speaker = speaker_id(script, name) if own.keys() & TALKS else None
        speaker = speaker if speaker in self.speakers else None
        if own.get("event.dialogue") != speaker:
            raise ConversionError(f"{thing.name}: {script} became another dialogue")
        if not speaker:
            return own
        if "event.script" in own:
            raise ConversionError(f"{thing.name}: both a dialogue and a script")
        rest = {key: value for key, value in own.items() if key != "event.dialogue"}
        return {**rest, "event.script": script}

    def same_object(
        self,
        thing: Thing,
        item: Mapping[str, Any],
        inside: bool,
        owner: Optional[Thing] = None,
    ) -> bool:
        """Compare everything but the place of an object on a tile."""

        number = self.values.integer
        proto = item["proto"]
        inventory = item.get("inventory", ())
        definition = self.definitions.get(proto, {})
        if not item.keys() <= OBJECT_KEYS:
            return False
        if (
            proto != thing.name.lower()
            or item.get("layer", definition.get("layer"))
            != self.layers[number(thing, "layer")]
            or item.get("sub_layer", 0) != number(thing, "sub_layer")
            or inside
            and item.get("z", 0) != number(thing, "z")
            or len(inventory) != len(thing.children)
        ):
            return False
        own = self.with_script(thing, _flat(item.get("fields", {})), owner)
        self.check(thing, own, definition, thing)
        return all(
            self.same_object(child, found, True, thing)
            for child, found in zip(thing.children, inventory)
        )


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _cells(grid: Mapping[str, Any]) -> Iterable[tuple[int, int, str]]:
    width = grid.get("cell_width", 1)
    for y, row in enumerate(grid["rows"]):
        for x in range(len(row) // width):
            cell = row[x * width : (x + 1) * width]
            if cell != "." * width:
                yield x, y, grid["palette"][cell]


def _load(root: Path) -> _World:
    world = _World(defaultdict(list), {}, {}, [])
    zones = {
        path.parent.name: {zone["id"]: zone for zone in _read(path)["zones"]}
        for path in root.glob("planes/*/zones.jsonc")
    }
    for path in sorted(root.glob("planes/*/layers/*/*.jsonc")):
        chunk = _read(path)
        plane, layer, terrain = chunk["plane"], chunk["layer"], chunk["terrain"]
        left, top = (32 * value for value in chunk["chunk"])
        added = {
            tuple(item["at"])
            for item in chunk["objects"]
            if "atrinik.org/seam" in item.get("custom", {})
        }
        heights = terrain.get("height", {}).get("rows") or [[0] * 32] * 32
        for x, y, name in _cells(terrain["zone"]):
            if (x, y) not in added:
                at = plane, layer, left + x, top + y
                world.zones[at] = zones[plane][name]
                world.heights[at] = heights[y][x]
        for x, y, name in _cells(terrain.get("floor", {"rows": ()})):
            if (x, y) not in added:
                world.tiles[plane, layer, left + x, top + y].append(
                    _Entry({"proto": name, "layer": "floor"}, heights[y][x], None)
                )
        for item in chunk["objects"]:
            x, y = item["at"]
            if (x, y) in added:
                place = plane, layer, left + x, top + y
                world.seams.append((place, item["portal"]))
            else:
                world.tiles[plane, layer, left + x, top + y].append(
                    _Entry(
                        item,
                        heights[y][x] + item.get("z", 0),
                        item.get("portal"),
                    )
                )
    return world


def _artifact(settings: Mapping[str, str]) -> dict[str, Any]:
    """Return what an artifact's settings should have become."""

    words = [word.strip().lower() for word in settings["Allowed"].split(",")]
    result: dict[str, Any] = {"weight": int(settings.get("chance", "0"))}
    if words == ["none"]:
        result["is_random"] = False
    elif words != ["all"] and "all" in words:
        result["never_on"] = [word[1:] for word in words if word != "all"]
    elif words != ["all"]:
        result["only_on"] = words
    for old, new, change in (
        ("affinity", "treasure_style", str),
        ("difficulty", "minimum_level", int),
        ("copy_artifact", "replaces_item", lambda word: word in ("true", "yes")),
    ):
        if old in settings:
            result[new] = change(settings[old])
    return result


def _definitions(
    prototypes: Mapping[str, Prototype], fields: _Fields, items: Mapping[str, Any]
) -> None:
    if set(items) != {name.lower() for name in prototypes}:
        raise ConversionError("the definitions differ from the source")
    special = ("base", "part_of", "part_at", "artifact", "carries")

    def add(name: str) -> None:
        source, item = prototypes[name], items[name.lower()]
        if name.lower() in fields.definitions:
            return
        inherited: Flat = {}
        if source.base:
            add(source.base)
            inherited = fields.definitions[source.base.lower()]
        place = source.fields
        expected = {
            "base": source.base and source.base.lower(),
            "part_of": source.part_of and source.part_of.lower(),
            "part_at": [int(place.get(axis, "0")) for axis in "xy"]
            if source.part_of
            else None,
            "artifact": _artifact(source.settings) if source.settings else None,
        }
        thing = Thing(name, (), None, ())
        layer = fields.layers[fields.values.integer(thing, "layer")]
        carries = item.get("carries", [])
        own = _flat({key: item[key] for key in item if key not in special})
        good = (
            all(item.get(key) == value for key, value in expected.items())
            and own.pop("layer") == layer
            and own.pop("sub_layer", 0) == int(place.get("sub_layer", "0"))
            and own.pop("elevation", 0) == int(place.get("z", "0"))
            and len(carries) == len(source.children)
        )
        if not good:
            raise ConversionError(f"definition {name} differs from its source")
        own = dict(fields.with_script(thing, own, None))
        source_thing = Thing(name, tuple(place.items()), source.message, ())
        fields.check(thing, own, inherited, source_thing)
        fields.definitions[name.lower()] = {**inherited, **own, "layer": layer}

    for name in prototypes:
        add(name)
    for name, source in prototypes.items():
        for child, found in zip(source.children, items[name.lower()].get("carries", ())):
            if not fields.same_object(child, found, True, Thing(name, (), None, ())):
                raise ConversionError(f"definition {name}: {child.name} differs")


def _definitions_of(kind: str, source: Mapping[str, Any], root: Path) -> dict[str, Any]:
    items = [_read(path) for path in root.glob(f"defs/{kind}/*.jsonc")]
    found = {item["id"]: item["fields"] for item in items}
    good = all(item["type"] == kind for item in items)
    if not good or found.keys() != {name.lower() for name in source}:
        raise ConversionError(f"another number of {kind} than in the source")
    return found


def _treasures(source: Mapping[str, TreasureList], fields: _Fields, root: Path) -> None:
    documents = _definitions_of("treasure_list", source, root)

    def check(name: str, one: bool, entries, found, style, artifacts) -> None:
        if len(entries) != len(found):
            raise ConversionError(f"{name}: another number of entries")
        for entry, item in zip(entries, found):
            classic = dict(entry.settings)
            if not one:
                # Classic passes both on, along the list and into its branches.
                style = classic.get("affinity", style)
                artifacts = classic.get("artifact_chance", artifacts)
                if style is not None:
                    classic["affinity"] = style
                if artifacts is not None:
                    classic["artifact_chance"] = artifacts
            what = "item" if "arch" in classic else "list"
            if classic.get("list") == "NONE":
                del classic["list"]
                classic["list NONE"] = "1"
            rest = {k: v for k, v in item.items() if k not in ("then", "otherwise")}
            kind = f"picked {what}" if one else f"tried {what}"
            fields.check_listed(kind, classic, rest, name)
            for branch, key in ((entry.yes, "then"), (entry.no, "otherwise")):
                check(name, one, branch, item.get(key, ()), style, artifacts)

    for name, item in source.items():
        found = documents[name.lower()]
        if (
            not {"entries"} <= found.keys() <= {"picks_one", "entries"}
            or found.get("picks_one", False) is not item.picks_one
        ):
            raise ConversionError(f"treasure list {name} differs from its source")
        check(name, item.picks_one, item.entries, found["entries"], None, None)


def _factions(source: Mapping[str, Faction], fields: _Fields, root: Path) -> None:
    documents = _definitions_of("faction", source, root)
    for name, item in source.items():
        found = dict(documents[name.lower()])
        parents, enemies = found.pop("parents", []), found.pop("enemies", [])
        if len(parents) != len(item.parents) or enemies != [
            enemy.lower() for enemy in item.enemies
        ]:
            raise ConversionError(f"faction {name} has other parents or enemies")
        fields.check_listed("faction", item.settings, found, name)
        for classic, parent in zip(item.parents, parents):
            fields.check_listed("parent", classic, parent, name)


def _holders(source: Source, values: Values) -> dict[str, Thing]:
    """Return someone for each speaker, with what he carries."""

    found: dict[str, Thing] = {}

    def walk(thing: Thing) -> None:
        for child in thing.children:
            script = values.get(child, "race") or ""
            if script.startswith("/interfaces/"):
                speaker = speaker_id(script, values.get(thing, "name"))
                if speaker:
                    found.setdefault(speaker, thing)
            walk(child)

    for item in source.maps.values():
        for thing in item.things:
            if thing.children:
                walk(thing)
    return found


def _named_items(speaker) -> Iterable[Thing]:
    """What a speaker who is nowhere in the world would have to carry."""

    def walk(node) -> Iterable[Thing]:
        if node.tag == "object" and node.get("arch"):
            yield Thing(node.attributes["arch"], (), None, ())
        for child in node.children:
            yield from walk(child)

    for state in speaker.states.values():
        yield from walk(state.node)


def _texts(source: Source, dialogues: Mapping[str, Any], findings) -> None:
    """Every text is in the talk of its speaker, or in the list of what is left."""

    listed = {(item[1], item[2]) for item in findings if item[0] in (SERVICE, PYTHON)}
    words = {
        "{activator.name}": "{player}",
        "{npc.name}": "{speaker}",
        "{self.gender}": "{mister_or_miss}",
        "{self.gender2}": "{sir_or_lady}",
        "{self.numtofinish}": "{missing}",
    }

    def strings(value: Any) -> Iterable[str]:
        if isinstance(value, str):
            yield value
        elif isinstance(value, (dict, list)):
            for one in value.values() if isinstance(value, dict) else value:
                yield from strings(one)

    def check(node, file: str, known: set[str], is_listed: bool) -> None:
        is_listed = is_listed or ("/" + file, node.line) in listed
        text = node.text if node.tag == "say" else node.text.strip()
        for one in (text if node.tag in ("message", "say") else "", node.get("message")):
            for old, new in words.items():
                one = one and one.replace(old, new)
            if one and one not in known and not is_listed:
                raise ConversionError(f"{file}:{node.line}: a text is lost: {one}")
        for child in node.children:
            check(child, file, known, is_listed)

    for name, speaker in source.speakers.items():
        known = set(strings(dialogues[name]))
        for state in speaker.states.values():
            for node in state.node.children:
                unheard = any(
                    finding[0] == UNUSED
                    and finding[1:3] == ("/" + speaker.file, state.node.line)
                    for finding in findings
                )
                check(node, speaker.file, known, unheard)


def _incomplete(source: Source, dialogues: Mapping[str, Any], findings) -> None:
    """A topic is only marked as incomplete for a reason that is listed."""

    reasons = defaultdict(set)
    for kind, _, _, place, _ in findings:
        if kind == PYTHON or kind.startswith(BROKEN):
            speaker, *rest = place.split(" / ")
            reasons[speaker].add(_topic(rest[-1] if rest else ""))
    for name, dialogue in dialogues.items():
        uses = defaultdict(set)
        for state in source.speakers[name].states.values():
            for node in state.node.of("dialog"):
                used = [node.get("inherit"), *(n.get("name") for n in node.of("inherit"))]
                uses[_topic(node.get("name"))] |= {_topic(one) for one in used if one}
        for topic in dialogue["topics"]:
            if not topic.get("is_incomplete"):
                continue
            reached, new = {""}, {topic["id"]}
            while new:
                reached |= new
                new = set().union(*(uses[one] for one in new)) - reached
            if not reached & reasons[name]:
                raise ConversionError(
                    f"{name}: {topic['talk']} / {topic['id']} is incomplete without a reason"
                )


def _topic(name: Optional[str]) -> str:
    return (name or "").strip(":").replace("_", " ")


def _quests(source: Source, quests: Mapping[str, Any]) -> None:
    for name, quest in source.quests.items():
        found, node = quests[name], quest.node
        good = found["name"] == node.get("name") and len(found["parts"]) == len(quest.parts)
        good = good and found.get("can_be_repeated", False) == (node.get("repeat") == "1")
        delay = found.get("repeat_after_seconds", 0)
        good = good and delay == int(node.get("repeat_delay") or 0)
        for part, item in zip(quest.parts.values(), found["parts"]):
            items = [
                (n.attributes["arch"].lower(), n.get("name"), int(n.get("nrof") or 1))
                + (bool(n.get("keep")),)
                for n in part.node.of("item")
            ]
            needs = item.get("needs_item")
            mine = [
                (needs["item"], needs.get("named"), needs["count"], needs.get("is_kept", False))
            ] if needs else []
            kills = [int(n.get("nrof") or 1) for n in part.node.of("kill")]
            good = good and (
                item["id"] == part.id
                and item["name"] == (part.node.get("name") or part.id)
                and item.get("inside") == (part.inside[-1] if part.inside else None)
                and [item["text"]] == [n.text for n in part.node.of("info")]
                and mine == items
                and [item[k] for k in ("needs_kills",) if k in item] == kills
            )
        if not good:
            raise ConversionError(f"quest {name} differs from its source")


def _talks(
    source: Source, fields: _Fields, root: Path, records, findings=()
) -> Optional[Outcome]:
    """Hold every conversation in Classic's scripts and in the definitions."""

    values = fields.values
    quests = _definitions_of("quest", source.quests, root)
    dialogues = _definitions_of("dialogue", source.speakers, root)
    _quests(source, quests)
    _texts(source, dialogues, findings)
    _incomplete(source, dialogues, findings)
    if not dialogues:
        return None

    def title_of(given: Mapping[str, Any]) -> str:
        own = given.get("fields", {}).get("name")
        return own or fields.definitions.get(given["item"], {}).get("name", "")

    def place_of(path: str, x: int, y: int) -> tuple:
        record = records[path.lstrip("/")]
        left, top = record["at"]
        return record["plane"], record["layer"], left + x, top + y

    def same_gift(thing: Thing, as_usual: bool, step: Mapping[str, Any]) -> bool:
        # The number is compared with everything else that the player has.
        apart = {"x", "y", "z", "layer", "sub_layer", "nrof"}
        if as_usual:
            apart.add("no_drop")
        own = tuple(field for field in thing.fields if field[0] not in apart)
        proto = step.get("item", step.get("spell"))
        item = {
            "proto": proto,
            "layer": fields.definitions[proto]["layer"],
            "sub_layer": values.integer(Thing(thing.name, (), None, ()), "sub_layer"),
            "fields": step.get("fields", {}),
            "inventory": step.get("holds", ()),
        }
        return fields.same_object(thing._replace(fields=own), item, False)

    holders = _holders(source, values)
    cases = []
    for name, speaker in source.speakers.items():
        holder = holders.get(name)
        cases.append(
            Case(
                speaker,
                (holder and values.get(holder, "name")) or "Nobody",
                holder.children if holder else tuple(_named_items(speaker)),
                asked(speaker, title_of),
            )
        )
    checks = Checks(title_of, place_of, same_gift)

    def name_of(thing: Thing) -> str:
        return values.get(thing, "name") or ""

    with Classic(source.root, name_of) as classic:
        return play(classic, cases, dialogues, quests, checks)


def _positions(records: Mapping[str, Any]) -> None:
    """Every neighbour, written or by number, lies next to its map.

    The loop is the exception.
    """

    for path, record in records.items():
        named = filename_coordinates(path)
        for slot, offset in enumerate(OFFSETS, 1):
            target = record["header"].get(f"tile_path_{slot}")
            if not target and named:
                x, y, z = (at + step for at, step in zip(named[1], offset))
                target = f"/{named[0]}_{x}_{y}" + (f"_{z}" if z else "")
                if target[1:] not in records:
                    continue
            if not target:
                continue
            target = posixpath.normpath(
                posixpath.join("/" + posixpath.dirname(path), target)
            )
            other = records[target.lstrip("/")]
            expected = [
                at + (own if step > 0 else -size if step < 0 else 0)
                for at, own, size, step in zip(
                    record["at"], record["size"], other["size"], offset
                )
            ]
            same = (
                other["plane"] == record["plane"]
                and other["layer"] == record["layer"] + offset[2]
                and other["at"] == expected
            )
            if not same and not {path, other["path"][1:]} <= LOOP:
                raise ConversionError(f"{path}: {target} is not placed next to it")


def _zone(
    path: str, record: Mapping[str, Any], world: _World, fields: _Fields
) -> None:
    header = record["header"]
    settings = [item for item in fields.table.map_settings if item["classic"] in header]
    left, top = record["at"]
    for x in range(left, left + record["size"][0]):
        for y in range(top, top + record["size"][1]):
            zone = world.zones.get((record["plane"], record["layer"], x, y), {})
            found = zone.get("properties", {})
            if (
                zone.get("name", "") != header.get("name", "")
                or found.keys() != {item["name"] for item in settings}
                or not all(
                    fields.same(item, header[item["classic"]], found[item["name"]])
                    for item in settings
                )
            ):
                raise ConversionError(f"{path}: the zone differs from the settings")


def _seams(maps, values, records: Mapping[str, Any], world: _World) -> None:
    """Beyond each end of the loop, a portal leads to its other end.

    There is none where the other end is solid.
    """

    expected = {}
    loop = [record for path, record in records.items() if path in LOOP]
    things = defaultdict(list)
    for record in loop:
        left, top = record["at"]
        for thing in maps[record["path"][1:]].things:
            things[left + int(thing.get("x", "0")), top + int(thing.get("y", "0"))].append(
                thing
            )
    if loop:
        plane, layer = loop[0]["plane"], loop[0]["layer"]
        first = min(record["at"][0] for record in loop)
        last = max(record["at"][0] + record["size"][0] for record in loop) - 1
        top, height = loop[0]["at"][1], loop[0]["size"][1]
        for y in range(top, top + height):
            for beyond, target in ((first - 1, last), (last + 1, first)):
                if values.is_solid(things[target, y]):
                    continue
                portal = {"layer": layer, "at": [target, y]}
                expected[plane, layer, beyond, y] = portal
    if len(world.seams) != len(expected) or dict(world.seams) != expected:
        raise ConversionError("the portals beyond the ends of the loop are wrong")


def _portal(path, thing, portal, records, values) -> bool:
    """Check a portal against what the exit says."""

    record = records[path]
    number = values.integer
    here = [int(thing.get(axis, "0")) + at for axis, at in zip("xy", record["at"])]
    at, layer = portal["at"], portal["layer"]
    plane = portal.get("plane", record["plane"])
    near = max(abs(at[0] - here[0]), abs(at[1] - here[1]))
    x, y = number(thing, "hp"), number(thing, "sp")
    written = (values.get(thing, "slaying") or "").strip()
    target = record
    if written:
        joined = posixpath.join("/" + posixpath.dirname(path), written)
        target = records[posixpath.normpath(joined).lstrip("/")]
        if (x, y) == (-1, -1):
            x, y = (int(target["header"].get(f"enter_{axis}", 0)) for axis in "xy")
    elif plane != record["plane"]:
        return False
    elif layer != record["layer"]:
        step = {UP: 1, DOWN: -1}.get(number(thing, "last_heal"))
        move = [0, 0]
        if number(thing, "xrays"):
            move = STEPS[number(thing, "direction") - 1]
            if step == 1:
                move = [-value for value in move]
        moved = [new - old for new, old in zip(at, here)]
        return layer - record["layer"] == step and moved == move
    elif -1 in (x, y):
        return bool(number(thing, "sub_type")) and 0 < near <= 5
    place = target["plane"], target["layer"], [target["at"][0] + x, target["at"][1] + y]
    return place == (plane, layer, at)


def _left_out(prototypes, fields: _Fields, listed) -> None:
    expected = fields.left_out
    for name, source in prototypes.items():
        for axis in "xy":
            if axis in source.fields and not source.part_of:
                number = fields.values.get(Thing(name, (), None, ()), "type")
                kind = fields.table.kind(number)
                expected[kind, axis, source.fields[axis]] += 1
    found: Counter[tuple] = Counter()
    for (kind, field, value, _), places in listed.items():
        found[kind, field, value] += len(places)
    if found != expected:
        raise ConversionError("the list of settings left out is wrong")


class Compared(NamedTuple):
    objects: int
    talks: Optional[Outcome]  # None in a world where nobody talks.


def compare(
    root: Path,
    source: Source,
    findings: Iterable[tuple] = (),
    left_out: Mapping[tuple, Sequence[str]] = {},
    talk_findings: Sequence[tuple] = (),
) -> Compared:
    """Return what was compared, or raise on any difference.

    An exit without a portal must be among the findings, which are tuples of
    a kind, a map path, x, y and an object name. A setting nothing uses must be in
    `left_out`, by kind, field, value and reason, once for every place. A text that is
    not in the world must be on a line, or inside something, of `talk_findings`.
    """

    maps, prototypes = source.maps, source.prototypes
    values = Values(prototypes)
    layers = _read(root / "profile/profile.jsonc")["render_layers"]
    fields = _Fields(values, names(), layers, source.speakers)
    fields.materials(
        [_read(path) for path in root.glob("defs/material/*.jsonc")], source.materials
    )
    definitions = [_read(path) for path in root.glob("defs/proto/*.jsonc")]
    _definitions(prototypes, fields, {item["id"]: item["fields"] for item in definitions})
    _treasures(source.treasures, fields, root)
    _factions(source.factions, fields, root)
    table = _definitions_of("level_table", {LEVELS: None}, root)[LEVELS]
    levels = fields.rules["levels"]
    if table != {"highest_level": len(levels), "levels": levels}:
        raise ConversionError("the table of levels differs from the rules")
    # An exit into something solid has a portal all the same.
    listed = {tuple(finding[1:]) for finding in findings if finding[0] != INTO_SOLID}

    records = {item["path"][1:]: item for item in _read(root / "classic-maps.json")["maps"]}
    if set(records) != set(maps):
        raise ConversionError("the list of maps differs from the source")
    _positions(records)
    talks = _talks(source, fields, root, records, talk_findings)
    world = _load(root)
    _seams(maps, values, records, world)
    count = 0
    for path, item in maps.items():
        record = records[path]
        if record["header"] != item.header or record.get("message") != item.message:
            raise ConversionError(f"{path}: the map settings differ from the source")
        _zone(path, record, world, fields)
        left, top = record["at"]
        expected = defaultdict(list)
        for thing in item.things:
            count += 1
            expected[int(thing.get("x", "0")), int(thing.get("y", "0"))].append(thing)
        for (x, y), things in expected.items():
            place = record["plane"], record["layer"], left + x, top + y
            found = world.tiles.pop(place, [])
            ground, elevations = values.elevations(things)
            # In order: what lies on top of what must not change.
            if (
                [entry.elevation for entry in found] != elevations
                or world.heights[place] != ground
                or not all(
                    fields.same_object(thing, entry.item, False)
                    for thing, entry in zip(things, found)
                )
            ):
                raise ConversionError(f"{path}: tile {x},{y} differs")
            for thing, entry in zip(things, found):
                is_exit = values.integer(thing, "type") == EXIT_TYPE
                if entry.portal:
                    good = is_exit and _portal(path, thing, entry.portal, records, values)
                else:
                    good = (
                        not is_exit
                        or ("/" + path, x, y, thing.name) in listed
                    )
                if not good:
                    raise ConversionError(f"{path}: exit at {x},{y} leads elsewhere")
    if world.tiles:
        raise ConversionError(f"the world has objects the maps lack: {min(world.tiles)}")
    _left_out(prototypes, fields, left_out)
    return Compared(count, talks)
