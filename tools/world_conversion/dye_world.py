"""Write a small world to try dyes in, which nobody can reach from the real one.

    python3 -m tools.world_conversion.dye_world --output build/dyes --tilewright PATH

It has every real definition, a meadow around the place where the server lets players
start, a dyer, and whatever dyeing needs. `docs/WORLD_DYES.md` says what lies where.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from typing import Any, Iterator, Mapping, Optional, Sequence

from . import ConversionError
from .dyes import Dyes, pot_of, refuse_special_pots
from .interfaces import simple_speaker, speaker_id
from .names import names
from .source import ClassicMap, Source, Thing, load
from .trade import table
from .world import CHUNK, Builder, World, write


# Tile 24,1632 to 47,1655 of the overworld. Players start at 36,1651, which is 12,19 here.
MAP, SIZE, LEFT, TOP = "shattered_islands/world_1_68", 24, 24, 1632
GROUND, KETTLE = "grassd_1", "cauldron"
DYER, SCRIPT = "dyer", "/interfaces/tests/dyer.xml"
WORDS = "Pick what grows here and I make a dye of it. I also have finished ones."
KNOWN = {"identified": "1"}
# Cloth, leather, wood and painted metal, metal alone, and what shows nothing.
CLOTHES = (
    ("cloak", KNOWN),
    ("cloak", {**KNOWN, "nrof": "3"}),  # Dyeing one of them splits the stack.
    ("cloak", {}),  # Not identified.
    ("robe", KNOWN),
    ("leather_armour", KNOWN),
    ("splint_mail", KNOWN),  # Its two pieces share a colour that takes dye.
    ("pants_brown", KNOWN),
    ("high_boots", KNOWN),
    ("hat_blue", KNOWN),
    ("gauntlets_leather", KNOWN),
    ("shield", KNOWN),
    ("bow", KNOWN),
    ("axe_battle", KNOWN),
    ("gauntlets_plate", KNOWN),
    ("ring_generic", KNOWN),
)
EACH = 9  # Places with one of each thing to gather.
# The server refuses a world in which nothing has the fields that it hides from players,
# because one could be misspelled. A room that nobody can get to has them all.
ROOM, ROOM_SIZE = "tests/room", 8
IN_ROOM: tuple[Mapping[str, Any], ...] = (
    {"proto": "wall_flagstone2.141"},  # Blocks, and is drawn double.
    {"proto": "roof_wood"},
    {"proto": "lantern2_magic.131"},  # A light with a colour.
    {"proto": "rune_fire"},  # Invisible.
    {"proto": "dwarven_machine"},  # Secret.
    {"proto": "lo_tree7_c"},  # One part of several.
    {"proto": "flag_01"},  # Shows only from its side.
    {"proto": "pearl_beauty_gold"},  # Has another definition as its base.
    {"proto": "rock1", "fields": {"offset_x": 6}},
    {"proto": "plant2_wall.151", "fields": {"rotation_degrees": 180}},
    {"proto": "grain4.101", "fields": {"scale": 0.96}},
)


def _placed(name: str, x: int, y: int, *inside: Thing, **fields: str) -> Thing:
    return Thing(name, (("x", str(x)), ("y", str(y)), *fields.items()), None, inside)


def _source(root: Path) -> Source:
    speaker = speaker_id(SCRIPT, None)
    assert speaker
    event = Thing("event_obj", (("sub_type", "6"), ("race", SCRIPT)), None, ())
    own = ("name", "Dyer"), ("level", "10"), ("type", "83")
    dyer = Thing("woman_old", own, None, (event,))
    things = [_placed(GROUND, x, y) for y in range(SIZE) for x in range(SIZE)]
    things += [
        _placed("spawn_point", 12, 14, dyer),
        _placed(KETTLE, 14, 14),
        _placed("silvercoin", 13, 18, nrof="50"),
        *(
            _placed(name, 5 + index, 21, **fields)
            for index, (name, fields) in enumerate(CLOTHES)
        ),
    ]
    header = {
        "name": "Dyes", "width": str(SIZE), "height": str(SIZE), "difficulty": "1", "region": "brynknot"
    }
    room = {
        "name": "Room", "width": str(ROOM_SIZE), "height": str(ROOM_SIZE), "difficulty": "1",
        "region": "brynknot", "light": "40", "sky_above": "sealed", "weather": "fog",
    }
    floor = [_placed(GROUND, x, y) for y in range(ROOM_SIZE) for x in range(ROOM_SIZE)]
    maps = {
        MAP: ClassicMap(MAP, header, None, tuple(things)),
        ROOM: ClassicMap(ROOM, room, None, tuple(floor)),
    }
    source = load(root, names().material_words(), maps)
    # Nobody of the real world is here, so nobody else talks and there are no quests.
    talk = simple_speaker(speaker, "a test", "Merchant.Seller", words=WORDS)
    return source._replace(speakers={speaker: talk}, quests={})


def build(root: Path) -> World:
    """Return the small world."""

    builder = Builder(_source(root))
    builder.looks.is_whole_world = False
    world = builder.build()
    documents = dict(world.documents)
    dyes = builder.looks.dyes
    services = [
        {
            "id": item["id"],
            "service": {key: value for key, value in item.items() if key not in ("id", "price")},
            "price": item["price"],
        }
        for item in table().services[DYER]
    ]
    documents[f"defs/trade/{DYER}.jsonc"]["fields"]["offers"] = [*dyes.offers(), *services]
    (talk,) = (item for path, item in documents.items() if path.startswith("defs/dialogue/"))
    talk["fields"]["topics"][0]["steps"].append({"do": "open_trade"})
    # The special pots lie here only so that they can be tried.
    chest = {"proto": "chest", "inventory": [{"proto": pot_of("madder")}]}
    for (x, y), thing in [*_loose(dyes), ((10, 14), chest)]:
        x, y = LEFT + x, TOP + y
        path = f"planes/overworld/layers/0/{x // CHUNK}_{y // CHUNK}.jsonc"
        documents[path]["objects"].append({"at": [x % CHUNK, y % CHUNK], **thing})
    (room,) = (
        document
        for path, document in documents.items()
        if "/layers/" in path and document["plane"] != "overworld"
    )
    for index, thing in enumerate(IN_ROOM):
        at = [index % ROOM_SIZE, index // ROOM_SIZE]
        room["objects"].append({"at": at, **thing})
    refuse_special_pots(documents, dyes.special)
    return world._replace(documents=documents)


def _loose(dyes: Dyes) -> Iterator[tuple[tuple[int, int], dict[str, Any]]]:
    for row, name in enumerate(dyes.table["ingredients"]):
        for index in range(EACH):
            yield (index, 1 + 2 * row), {"proto": name}
            yield (SIZE - 1 - index, 1 + 2 * row), {"proto": name}
    for index, dye in enumerate(dyes.special):
        yield (8 + index, 17), {"proto": pot_of(dye)}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m tools.world_conversion.dye_world")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, required=True, help="a folder that is not there")
    parser.add_argument(
        "--tilewright", type=Path, help="Tilewright tool that checks and packs the world"
    )
    arguments = parser.parse_args(argv)
    output = arguments.output.resolve()
    try:
        if output.exists():
            raise ConversionError(f"{output} is there already")
        write(build(arguments.root.resolve(strict=True)), output / "world")
        if arguments.tilewright:
            tool = arguments.tilewright.resolve(strict=True)
            (output / "pack").mkdir()
            subprocess.run([tool, "validate", output / "world"], check=True)
            subprocess.run([tool, "compile", output / "world", output / "pack"], check=True)
    except (ConversionError, subprocess.CalledProcessError) as error:
        print(f"world for dyes: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
