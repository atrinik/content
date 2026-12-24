"""Turn Classic exits into portals."""

from __future__ import annotations

from collections import defaultdict
from typing import Mapping, NamedTuple, Optional

from .layout import DOWN, UP, Layout, resolve_path
from .source import ClassicMap, Thing, Values


EXIT_TYPE = 66
EVENT_TYPE = 118
PAIR_RANGE = 5
# Directions 1 to 8, clockwise from north.
STEPS = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))


class Place(NamedTuple):
    plane: str
    layer: int
    x: int
    y: int


class Exit(NamedTuple):
    """How an exit was understood; `problem` lists it for a person to check."""

    kind: str
    target: Optional[Place] = None
    problem: bool = False


class Exits:
    def __init__(self, maps: Mapping[str, ClassicMap], layout: Layout, values: Values):
        self._maps, self._layout, self._values = maps, layout, values
        self._pairs = defaultdict(list)
        self._tiles: dict[str, dict[tuple[int, int], list[Thing]]] = {}
        for path, item in maps.items():
            for thing in item.things:
                if self.is_exit(thing) and values.integer(thing, "sub_type"):
                    place = self.place(path, thing)
                    key = place.plane, place.layer, values.integer(thing, "sub_type")
                    self._pairs[key].append(place)

    def is_exit(self, thing: Thing) -> bool:
        return self._values.integer(thing, "type") == EXIT_TYPE

    def place(self, path: str, thing: Thing) -> Place:
        x, y, layer = self._layout.positions[path]
        plane = self._layout.planes[path]
        return Place(
            plane, layer, x + int(thing.get("x", "0")), y + int(thing.get("y", "0"))
        )

    def is_solid(self, place: Place) -> bool:
        path = self._layout.tiles.map_at(*place)
        if path is None:
            return True
        if path not in self._tiles:
            tiles = self._tiles[path] = defaultdict(list)
            for thing in self._maps[path].things:
                tiles[int(thing.get("x", "0")), int(thing.get("y", "0"))].append(thing)
        left, top, _ = self._layout.positions[path]
        return self._values.is_solid(
            self._tiles[path].get((place.x - left, place.y - top), ())
        )

    def _on_map(self, path: str, x: int, y: int) -> Place:
        left, top, layer = self._layout.positions[path]
        return Place(self._layout.planes[path], layer, left + x, top + y)

    def _to(self, kind: str, target: Place, missing: str) -> Exit:
        if self._layout.tiles.map_at(*target) is None:
            return Exit(missing, problem=True)
        return Exit(kind, target)

    def understand(self, path: str, thing: Thing) -> Exit:
        """Follow the order in which Classic looks for a destination.

        Two rules are left out, since no map relies on them. For coordinates
        outside the target map Classic uses the map's entry, and for -1, -1 it
        first tries a neighbour to the north-west.
        """

        number = self._values.integer
        written = (self._values.get(thing, "slaying") or "").strip()
        x, y = number(thing, "hp"), number(thing, "sp")
        if written.startswith("/random/"):
            return Exit("random dungeon, closed for now", problem=True)
        if written:
            target = resolve_path(path, written)
            if target not in self._maps:
                return Exit("leads to a map that does not exist", problem=True)
            if (x, y) == (-1, -1):
                header = self._maps[target].header
                x, y = int(header.get("enter_x", 0)), int(header.get("enter_y", 0))
            place = self._on_map(target, x, y)
            return self._to("to a named map", place, "leads outside its map")

        here = self.place(path, thing)
        level = number(thing, "last_heal")
        linked = level in self._layout.links[path]
        if linked and level in (UP, DOWN):
            dx = dy = 0
            if number(thing, "xrays"):
                direction = number(thing, "direction")
                if not 1 <= direction <= 8:
                    return Exit("stairs without a direction", problem=True)
                if level == UP:
                    direction = (direction + 3) % 8 + 1
                dx, dy = STEPS[direction - 1]
            layer = here.layer + (1 if level == UP else -1)
            place = Place(here.plane, layer, here.x + dx, here.y + dy)
            missing = "stairs with nothing above or below"
            return self._to("stairs to the next level", place, missing)
        if linked:
            return Exit("leads to a neighbouring map", problem=True)
        if x != -1 and y != -1:
            place = self._on_map(path, x, y)
            return self._to("elsewhere on the same map", place, "leads outside its map")
        if number(thing, "sub_type"):
            return self._paired(here, number(thing, "sub_type"))
        if level in (UP, DOWN):
            return Exit("stairs with nothing above or below", problem=True)
        if any(number(child, "type") == EVENT_TYPE for child in thing.children):
            return Exit("run by a script", problem=True)
        return Exit("no destination", problem=True)

    def _paired(self, here: Place, sub_type: int) -> Exit:
        near = [
            place
            for place in self._pairs[here.plane, here.layer, sub_type]
            if place != here
            and abs(place.x - here.x) <= PAIR_RANGE
            and abs(place.y - here.y) <= PAIR_RANGE
        ]
        if len(near) == 1:
            return Exit("paired with one nearby", near[0])
        what = "several exits nearby to pair with" if near else "no exit nearby to pair with"
        return Exit(what, problem=True)
