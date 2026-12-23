"""Join the maps: give every map a plane, a layer and a position."""

from __future__ import annotations

from collections import defaultdict
import posixpath
import re
from typing import Iterable, Iterator, Mapping, NamedTuple, Optional

from . import ConversionError
from .source import ClassicMap


MAIN_PLANE = "overworld"
# Map slots 1 to 10: the eight neighbours clockwise in Classic's order (four
# sides, then four corners), then up and down.
OFFSETS = (
    (0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0),
    (1, -1, 0), (1, 1, 0), (-1, 1, 0), (-1, -1, 0),
    (0, 0, 1), (0, 0, -1),
)  # fmt: skip
UP, DOWN = 9, 10
OPPOSITE = {1: 3, 2: 4, 3: 1, 4: 2, 5: 7, 6: 8, 7: 5, 8: 6, 9: 10, 10: 9}
# These three maps form an endless loop on purpose.
LOOP = frozenset(
    "shattered_islands/berri_lur/temple_loki/desert_plane/" + name
    for name in ("passage_0101", "passage_0201", "passage_0301")
)
INTEGER = re.compile(r"-?[0-9]+")

Position = tuple[int, int, int]


class Seam(NamedTuple):
    """An edge whose neighbour cannot lie next to it, since the maps loop."""

    source: str
    target: str
    expected: Position  # Where the target would lie; it lies elsewhere.


class Layout(NamedTuple):
    planes: Mapping[str, str]
    positions: Mapping[str, Position]
    links: Mapping[str, Mapping[int, str]]
    seams: tuple[Seam, ...]
    tiles: "Tiles"


def resolve_path(source: str, target: str) -> str:
    """Resolve a map path as written in a map, relative to maps/."""

    joined = posixpath.join("/" + posixpath.dirname(source), target)
    return posixpath.normpath(joined).lstrip("/")


def filename_coordinates(path: str) -> Optional[tuple[str, Position]]:
    """Split "world_5_66_-1" into its stem and coordinates, as Classic does."""

    numbers: list[int] = []
    length = 0
    for word in posixpath.basename(path).split("_"):
        if len(word) <= 3 and INTEGER.fullmatch(word):
            numbers.append(int(word))
            length += len(word) + 1
        if len(numbers) == 3:
            break
    if len(numbers) < 2:
        return None
    x, y, z = (numbers + [0])[:3]
    return path[:-length], (x, y, z)


def map_links(maps: Mapping[str, ClassicMap]) -> dict[str, dict[int, str]]:
    """Return each map's neighbours: the written ones, then those by file name."""

    links: dict[str, dict[int, str]] = {}
    for path, item in maps.items():
        found = links[path] = {}
        named = filename_coordinates(path)
        for slot, (dx, dy, dz) in enumerate(OFFSETS, 1):
            written = item.header.get(f"tile_path_{slot}")
            if written:
                target = resolve_path(path, written)
                if target not in maps:
                    raise ConversionError(f"{path}: neighbour {target} is not converted")
                found[slot] = target
            elif named:
                stem, (x, y, z) = named
                target = f"{stem}_{x + dx}_{y + dy}" + (f"_{z + dz}" if z + dz else "")
                if target in maps:
                    found[slot] = target
    for path, found in links.items():
        for slot, target in found.items():
            if links[target].get(OPPOSITE[slot]) != path:
                raise ConversionError(f"{path}: {target} does not link back")
    return links


def _neighbour(at: Position, size: tuple, target_size: tuple, slot: int) -> Position:
    def step(direction: int, own: int, other: int) -> int:
        return own if direction > 0 else -other if direction < 0 else 0

    dx, dy, dz = OFFSETS[slot - 1]
    return (
        at[0] + step(dx, size[0], target_size[0]),
        at[1] + step(dy, size[1], target_size[1]),
        at[2] + dz,
    )


def _groups(maps, links) -> Iterator[tuple[dict[str, Position], list[Seam]]]:
    placed: set[str] = set()
    for first in sorted(maps):
        if first in placed:
            continue
        positions: dict[str, Position] = {first: (0, 0, 0)}
        queue = [first]
        seams = []
        for path in queue:
            for slot, target in links[path].items():
                at = _neighbour(
                    positions[path], maps[path].size, maps[target].size, slot
                )
                if target not in positions:
                    positions[target] = at
                    queue.append(target)
                elif positions[target] != at:
                    if slot > 4 or not {path, target} <= LOOP:
                        raise ConversionError(f"{path}: {target} does not fit")
                    seams.append(Seam(path, target, at))
        placed.update(positions)
        yield _anchored(maps, positions, seams)


def _anchored(maps, positions, seams):
    """Shift a group so that numbered maps lie where their number says.

    This keeps coordinates the same when maps are added.
    """

    dx = dy = dz = 0
    for path in sorted(positions):
        named = filename_coordinates(path)
        if named:
            width, height = maps[path].size
            x, y, z = named[1]
            at = positions[path]
            dx, dy, dz = x * width - at[0], y * height - at[1], z - at[2]
            break

    def move(at: Position) -> Position:
        return at[0] + dx, at[1] + dy, at[2] + dz

    return (
        {path: move(at) for path, at in positions.items()},
        [seam._replace(expected=move(seam.expected)) for seam in seams],
    )


def _plane_names(groups: list[Iterable[str]]) -> list[str]:
    """Name the largest group, then each other by its folder or first map."""

    folders = defaultdict(set)
    for index, group in enumerate(groups):
        for path in group:
            folders[posixpath.dirname(path)].add(index)
    main = max(range(len(groups)), key=lambda index: len(list(groups[index])))
    names = []
    for index, group in enumerate(groups):
        first = min(group)
        folder = posixpath.dirname(first)
        path = folder if folder and folders[folder] == {index} else first
        name = path.removeprefix("shattered_islands/").replace("/", ".").lower()
        names.append(MAIN_PLANE if index == main else name)
    if len(set(names)) != len(names):
        raise ConversionError("two places get the same name")
    return names


class Tiles:
    """Find the map that covers a tile."""

    BUCKET = 8

    def __init__(self, maps, planes, positions):
        self._maps, self._positions = maps, positions
        self._buckets = defaultdict(list)
        for path, (x, y, layer) in positions.items():
            width, height = maps[path].size
            for bx in range(x // self.BUCKET, (x + width - 1) // self.BUCKET + 1):
                for by in range(y // self.BUCKET, (y + height - 1) // self.BUCKET + 1):
                    self._buckets[planes[path], layer, bx, by].append(path)

    def all_at(self, plane: str, layer: int, x: int, y: int) -> list[str]:
        found = []
        for path in self._buckets.get(
            (plane, layer, x // self.BUCKET, y // self.BUCKET), ()
        ):
            left, top, _ = self._positions[path]
            width, height = self._maps[path].size
            if left <= x < left + width and top <= y < top + height:
                found.append(path)
        return found

    def map_at(self, plane: str, layer: int, x: int, y: int) -> Optional[str]:
        return next(iter(self.all_at(plane, layer, x, y)), None)


def arrange(maps: Mapping[str, ClassicMap]) -> Layout:
    links = map_links(maps)
    groups = list(_groups(maps, links))
    planes: dict[str, str] = {}
    positions: dict[str, Position] = {}
    seams: list[Seam] = []
    names = _plane_names([group for group, _ in groups])
    for name, (group, group_seams) in zip(names, groups):
        planes.update(dict.fromkeys(group, name))
        positions.update(group)
        seams.extend(group_seams)
    tiles = Tiles(maps, planes, positions)
    for path, (x, y, layer) in positions.items():
        width, height = maps[path].size
        for tx in range(x, x + width):
            for ty in range(y, y + height):
                if len(tiles.all_at(planes[path], layer, tx, ty)) != 1:
                    raise ConversionError(f"{path}: overlaps another map")
    return Layout(planes, positions, links, tuple(seams), tiles)
