"""Find authored map things that sink below the only floor of their tile.

Both clients and the world converter put a thing on the floor of its own
sub-layer. Where that sub-layer has no floor, the thing stands at height 0,
which is inside a deck or below a hill when every floor of the tile is raised.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys
from typing import Any, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.world_conversion.source import Values, load_maps, load_prototypes


SYSTEM_LAYER = 0
FLOOR_LAYER = 1
# Walls reach below a deck on purpose, for example the wall that carries it.
WALL_TYPE = 77
SPAWNED_CREATURE_TYPE = 83
SPAWN_POINT_TYPE = 81
# Neighbouring ground joins across steps this small, and ladders start a few
# pixels below the floor that they stand on.
STEP = 8


def validate(root: Path) -> dict[str, Any]:
    values = Values(load_prototypes(root))
    integer = values.integer
    maps = load_maps(root)
    diagnostics: list[dict[str, Any]] = []
    for path, authored in sorted(maps.items()):
        tiles: dict[tuple[int, int], list[Any]] = defaultdict(list)
        for thing in authored.things:
            tiles[int(thing.get("x", "0")), int(thing.get("y", "0"))].append(thing)
        for (x, y), things in sorted(tiles.items()):
            floors = {
                integer(thing, "sub_layer"): integer(thing, "z")
                for thing in things
                if integer(thing, "layer") == FLOOR_LAYER
            }
            if not floors or min(floors.values()) <= 0:
                continue
            for thing in things:
                if integer(thing, "type") == SPAWN_POINT_TYPE:
                    # A spawned creature keeps its own sub-layer.
                    standing = [("spawn-point", thing)] + [
                        ("spawned-creature", child)
                        for child in thing.children
                        if integer(child, "type") == SPAWNED_CREATURE_TYPE
                    ]
                elif (
                    integer(thing, "layer") not in (SYSTEM_LAYER, FLOOR_LAYER)
                    and integer(thing, "type") != WALL_TYPE
                ):
                    standing = [("thing", thing)]
                else:
                    continue
                for kind, item in standing:
                    sub_layer = integer(item, "sub_layer")
                    if sub_layer in floors:
                        continue
                    height = integer(item, "z")
                    if kind == "thing" and height >= min(floors.values()) - STEP:
                        continue
                    diagnostics.append(
                        {
                            "code": "{}-below-raised-floor".format(kind),
                            "map": path,
                            "x": x,
                            "y": y,
                            "archetype": item.name,
                            "sub_layer": sub_layer,
                            "height": height,
                            "floors": {
                                str(key): value for key, value in sorted(floors.items())
                            },
                        }
                    )
    return {
        "ok": not diagnostics,
        "diagnostics": diagnostics,
        "scan": {"maps": len(maps)},
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true", help="fail on findings")
    arguments = parser.parse_args(argv)
    report = validate(arguments.root.resolve())
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if arguments.check and not report["ok"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
