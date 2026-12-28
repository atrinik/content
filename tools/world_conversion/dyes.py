"""Dyes: what takes them, the pots, how they are made, and who may not have them.

`dyes.json` beside this file is kept by hand. `docs/WORLD_DYES.md` explains all of it.
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Optional, Sequence

from tools.figure_files import is_playable, read_figure

from . import ConversionError


TABLE = Path(__file__).with_name("dyes.json")
DYES = "dyes"  # The group of colours that are dyes.
DYE, METAL = "dye", "metal"
METAL_COLOURS = ("metals", "stones")
POT = "dye_"
# What all pots and ingredients are. Barter only takes what is identified.
ITEM = {
    "layer": "item",
    "kind": "inorganic",
    "group": "materials",
    "is_identified": True,
    "condition_percent": 100,
    "quality_percent": 100,
}

Fields = Mapping[str, Any]
Parts = Sequence[Sequence[str]]  # As in figures/looks.json: a name and its colours.


@lru_cache(maxsize=1)
def by_hand() -> Mapping[str, Any]:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def pot_of(dye: str) -> str:
    return POT + dye


def image_of(dye: str) -> str:
    """Return the name of the picture of a pot, which is in materials/items/."""

    return by_hand()["pot"]["image"].format(dye=dye)


def numbers(parts: Parts) -> list[int]:
    """Return the number of each area. Equal colours share one, in the order they come."""

    known: dict[str, int] = {}
    return [
        known.setdefault(colour, len(known) + 1) for _, *colours in parts for colour in colours
    ]


def read_figures(root: Path) -> dict[str, dict[str, list[str]]]:
    """Return what the areas of each piece are made of, by body, for all who can wear items."""

    figures = {
        path.name: read_figure(path / f"{path.name}.figure.json")[0]
        for path in sorted((root / "figures").glob("*"))
        if path.is_dir()
    }
    return {
        name: {
            piece: [area if isinstance(area, str) else area["material"] for area in shape["areas"]]
            for piece, shape in figure["shapes"].items()
        }
        for name, figure in figures.items()
        if is_playable(figure)
    }


class Dyes:
    def __init__(self, looks: Fields, figures: Mapping[str, Mapping[str, Sequence[str]]]):
        self.table = by_hand()
        self.looks, self.figures = looks, figures
        self.group = {name: group for group, named in looks["colours"].items() for name in named}
        self.ordinary: Mapping[str, Fields] = self.table["ordinary"]
        self.special: list[str] = self.table["special"]
        self._check()
        self._by_hand_used: set[tuple[str, str]] = set()
        self.takes = {
            picture: self._takes(picture, parts) for picture, parts in looks["items"].items()
        }
        for picture, changes in self.table["takes"].items():
            for number in changes:
                # The small worlds of the tests do not have every picture.
                if picture in looks["items"] and (picture, number) not in self._by_hand_used:
                    raise ConversionError(
                        f"{TABLE.name}: number {number} of {picture} is not there, or takes that anyway"
                    )

    def _check(self) -> None:
        dyes = set(self.looks["colours"].get(DYES, ()))
        named = [*self.ordinary, *self.special]
        if len(set(named)) != len(named) or set(named) != dyes:
            raise ConversionError(
                f"{TABLE.name}: each colour in the group {DYES} has to be either ordinary or"
                f" special, but not so: {sorted(dyes ^ set(named))}"
            )
        if not dyes <= self.table["texts"].keys():
            raise ConversionError(f"{TABLE.name}: not every dye has a text")
        payable = {*self.table["ingredients"], *map(pot_of, self.ordinary)}
        for dye, recipe in self.ordinary.items():
            if not recipe["costs"] or not recipe["costs"].keys() <= payable:
                raise ConversionError(f"{TABLE.name}: {dye} is made of nothing, or of something else")

    def _takes(self, picture: str, parts: Parts) -> list[str]:
        """Return what each number takes: metal if it covers metal in the colour of one."""

        has_metal: dict[int, bool] = {}
        colours: dict[int, str] = {}
        areas = iter(numbers(parts))
        for part, *named in parts:
            made_of = [self._materials(picture, part, len(named), body) for body in self.figures]
            for place, (colour, number) in enumerate(zip(named, areas)):
                colours[number] = colour
                if any(METAL in found.get(place, ()) for found in made_of):
                    has_metal[number] = True
        result = [
            METAL if has_metal.get(number) and self.group.get(colour) in METAL_COLOURS else DYE
            for number, colour in sorted(colours.items())
        ]
        for number, what in self.table["takes"].get(picture, {}).items():
            place = int(number) - 1
            if what in (DYE, METAL) and 0 <= place < len(result) and result[place] != what:
                result[place] = what
                self._by_hand_used.add((picture, number))
        return result

    def _materials(
        self, picture: str, part: str, colours: int, body: str
    ) -> dict[int, set[str]]:
        """Return what each colour of a part covers, by its place in the part."""

        pieces = self.looks["bodies"].get(body, {}).get(part)
        if pieces is None:
            pieces = [[part, *range(colours)]]
        found: dict[int, set[str]] = {}
        for piece, *order in pieces:
            if piece not in self.figures[body] or len(order) != len(self.figures[body][piece]):
                raise ConversionError(f"the look of {picture}: {body} has no such piece {piece}")
            for place, material in zip(order, self.figures[body][piece]):
                found.setdefault(place, set()).add(material)
        return found

    def definitions(self) -> dict[str, dict[str, Any]]:
        """Return the pots and what they are made from, none of which Classic has."""

        found = {
            name: {**ITEM, **fields, "price": 0}
            for name, fields in self.table["ingredients"].items()
        }
        for dye in (*self.ordinary, *self.special):
            fields = {**ITEM, **self.table["pot"], "dyes_with": dye}
            for name in ("name", "plural_name", "image", "text"):
                fields[name] = fields[name].format(dye=dye, text=self.table["texts"][dye])
            fields["price"] = self.table["special_price" if dye in self.special else "price"]
            found[pot_of(dye)] = fields
        return found

    def offers(self) -> list[dict[str, Any]]:
        """Return what a dyer sells and makes. The first is the finished pot of each dye."""

        found = []
        for dye, recipe in self.ordinary.items():
            pot = pot_of(dye)
            found.append({"id": pot, "item": pot, "price": self.table["price"]})
            costs = [{"item": item, "count": count} for item, count in recipe["costs"].items()]
            made = {"id": f"make.{pot}", "item": pot, "price": recipe["price"], "costs": costs}
            if recipe.get("gives", 1) != 1:
                made["gives"] = recipe["gives"]
            found.append(made)
        return found


def refuse_special_pots(documents: Mapping[str, Any], special: Iterable[str]) -> None:
    refuse_sale(documents, map(pot_of, special), "a special dye")


def refuse_sale(documents: Mapping[str, Any], items: Iterable[str], what: str) -> None:
    """Stop if any trader can get one of the items, also by way of other lists and items."""

    wanted = {f"proto/{item}" for item in items}
    for path, document in documents.items():
        if path.startswith("defs/trade/"):
            way = _way(documents, f"trade/{document['id']}", wanted)
            if way:
                raise ConversionError(
                    f"nobody may sell {what}, but this leads to one: " + ", ".join(way)
                )


def _way(documents: Mapping[str, Any], start: str, wanted: set[str]) -> Optional[list[str]]:
    came_from: dict[str, Optional[str]] = {start: None}
    waiting = [start]
    for place in waiting:
        if place in wanted:
            way = []
            step: Optional[str] = place
            while step:
                way.append(step.partition("/")[2])
                step = came_from[step]
            return way[::-1]
        document = documents.get(f"defs/{place}.jsonc")
        for following in _leads_to(document["fields"]) if document else ():
            if following not in came_from:
                came_from[following] = place
                waiting.append(following)
    return None


def _leads_to(value: Any) -> Iterator[str]:
    """Name every definition of an item and every treasure list that is in some fields.

    What an offer costs is what the trader gets, not what they have.
    """

    if isinstance(value, list):
        for one in value:
            yield from _leads_to(one)
    elif isinstance(value, dict):
        for name, inside in value.items():
            if name in ("item", "proto", "base") and isinstance(inside, str):
                yield f"proto/{inside}"
            elif name in ("list", "loot") and isinstance(inside, str):
                yield f"treasure_list/{inside}"
            elif name not in ("costs", "buys_items"):
                yield from _leads_to(inside)
