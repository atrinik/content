"""What the small worlds to try things in share: a room that has every field, and the command."""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from typing import Any, Callable, Mapping, Optional, Sequence

from . import ConversionError
from .source import ClassicMap, Thing
from .world import World, write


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


def placed(name: str, x: int, y: int, *inside: Thing, **fields: str) -> Thing:
    return Thing(name, (("x", str(x)), ("y", str(y)), *fields.items()), None, inside)


def room(ground: str) -> ClassicMap:
    header = {
        "name": "Room", "width": str(ROOM_SIZE), "height": str(ROOM_SIZE), "difficulty": "1",
        "region": "brynknot", "light": "40", "sky_above": "sealed", "weather": "fog",
    }
    floor = [placed(ground, x, y) for y in range(ROOM_SIZE) for x in range(ROOM_SIZE)]
    return ClassicMap(ROOM, header, None, tuple(floor))


def fill_room(documents: Mapping[str, Any]) -> None:
    (found,) = (
        document
        for path, document in documents.items()
        if "/layers/" in path and document["plane"] != "overworld"
    )
    for index, thing in enumerate(IN_ROOM):
        at = [index % ROOM_SIZE, index // ROOM_SIZE]
        found["objects"].append({"at": at, **thing})


def run(
    module: str, build: Callable[[Path], World], argv: Optional[Sequence[str]] = None
) -> int:
    """Write what `build` returns, for `python3 -m` with this module."""

    parser = argparse.ArgumentParser(prog=f"python3 -m tools.world_conversion.{module}")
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
        print(f"{module}: {error}", file=sys.stderr)
        return 1
    return 0
