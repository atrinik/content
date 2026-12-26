"""Write a small world to try the weather in, which nobody can reach from the real one.

    python3 -m tools.world_conversion.weather_world --output build/weather --tilewright PATH

It has every real definition, and the calendar, which the real world does not have yet.
Players start on a mild meadow. West of it is the edge of the cold mountains. There are a
house, a cave, a strip of each ground, warm clothes, a fire and torches. All effects of the
weather are on. `docs/WORLD_WEATHER.md` says what lies where.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

from .names import names
from .small_world import ROOM, fill_room, placed, room, run
from .source import ClassicMap, Source, Thing, load
from .weather import add
from .world import Builder, World


# Tiles 24,1632 to 47,1655 of the overworld. Players start at 36,1651, which is 12,19 here.
MILD, COLD, CAVE = (f"shattered_islands/world_{name}" for name in ("1_68", "0_68", "1_68_-1"))
SIZE = 24
MEADOW, WOOD, ROCK = "grassd_1", "floor_wood1", "floor_cave1"
# From the north: two rows of each, on both sides of the border between the areas.
STRIPS = ("grassd_1", "floor_flagstone1a", "snow_path.111", "snow1", "water_lt", "lava", "desert.101")
HOUSE = range(15, 21), range(15, 21)  # Its floor and roof, by x and y.
DOOR = 15, 18
CAVE_STAIRS = 3, 21
CLOTHES = ("cape", "coat", "hat_blue", "gloves", "high_boots", "pants_brown", "plate_mail")
KNOWN = {"identified": "1"}


def _ground(x: int, y: int, plain: str) -> str:
    strip = y // 2
    if strip < len(STRIPS):
        return STRIPS[strip]
    return plain


def _mild() -> Iterator[Thing]:
    columns, rows = HOUSE
    for y in range(SIZE):
        for x in range(SIZE):
            inside = x in columns and y in rows
            yield placed(WOOD if inside else _ground(x, y, MEADOW), x, y)
            if inside:
                yield placed("roof_wood", x, y)
                if (x in (columns[0], columns[-1]) or y in (rows[0], rows[-1])) and (x, y) != DOOR:
                    yield placed("wall_flagstone2.141", x, y)
    yield placed("campfire", 9, 21)
    for index, name in enumerate(CLOTHES):
        yield placed(name, 5 + index, 16, **KNOWN)
    yield placed("torch", 5, 18, nrof="5", **KNOWN)
    yield placed("lamp", 6, 18, **KNOWN)
    yield placed("stairs_stone_down", *CAVE_STAIRS)
    # Only there at night, from 19 to 7.
    night = ("type", "83"), ("level", "1"), ("spawn_time", "19:00 - 6:59")
    yield placed("spawn_point", 22, 22, Thing("bat_brown", night, None, ()))


def _cold() -> Iterator[Thing]:
    for y in range(SIZE):
        for x in range(SIZE):
            yield placed(_ground(x, y, ROCK if y > 20 else MEADOW), x, y)
    yield placed("brazier_lit", 12, 18)


def _cave() -> Iterator[Thing]:
    for y in range(SIZE):
        for x in range(SIZE):
            yield placed(ROCK, x, y)
    yield placed("stairs_stone_up", *CAVE_STAIRS)


def _source(root: Path) -> Source:
    def header(name: str, region: str, sky: str) -> dict[str, str]:
        size = str(SIZE)
        return {
            "name": name, "width": size, "height": size, "difficulty": "1", "region": region,
            "sky_above": sky,
        }

    maps = {
        path: ClassicMap(path, header(name, region, sky), None, tuple(things))
        for path, name, region, sky, things in (
            (MILD, "Mild", "brynknot", "open", _mild()),
            (COLD, "Cold", "strakewood_island_gm", "open", _cold()),
            (CAVE, "Cave", "strakewood_abandoned_mine", "linked", _cave()),
        )
    }
    maps[ROOM] = room(MEADOW)
    source = load(root, names().material_words(), maps)
    return source._replace(speakers={}, quests={})


def build(root: Path) -> World:
    """Return the small world."""

    builder = Builder(_source(root))
    builder.looks.is_whole_world = False
    world = builder.build()
    documents = dict(world.documents)
    fill_room(documents)
    documents.update(add(documents, is_whole_world=False, effects=True).documents)
    return world._replace(documents=documents)


if __name__ == "__main__":
    raise SystemExit(run("weather_world", build))
