#!/usr/bin/env python3
"""Check figures/people.json, which says what people of the world look like.

`people` has the children and teens, on whom no item shows, and `adults` grown people. Players
never have the animations of either. docs/FIGURES.md explains the file.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Collection, Iterator, Mapping, Optional, Sequence


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.content_contracts.contracts import ContractError, load_json, validate_instance
from tools.figure_files import folders_of_people, is_playable, read_figure
from tools.validate_choices import read_shapes
from tools.validate_looks import Body
from tools.validate_wall_kinds import load_animations


FIGURES = Path("figures")
PEOPLE = FIGURES / "people.json"
SCHEMA = Path("schemas/figure-people-v1/people.schema.json")
SIZES = (".figure.json", ".half.figure.json", ".sit.figure.json", ".sit.half.figure.json")
# The areas of a body after the skin.
CLOTHES = 3
# Too close to a skin: from afar somebody would seem to wear nothing there.
LIKE_SKIN = frozenset({"walnut", "sand", "bone", "rose", "rust"})
# The sleeves of a dress lie beside its own colour, so they may be light.
SLEEVES, LIGHT = 1, "bone"
# What goes into the hands, and where it shows.
HELD = {"weapon": "weapon", "ranged": "bow"}
# How much of one person a client draws, with the body.
MOST_PARTS = 20
# Whose body has bare hands as a piece can go without gloves.
GLOVES, BARE_HANDS = "hands", "hands_bare"
CLOTHES_AT = "shirt"

Finding = dict[str, Any]
# The figure files of a folder, by the end of their name.
Files = Mapping[str, Mapping[str, Any]]


def _check_figure(look: Mapping[str, Any], files: Files) -> Iterator[Finding]:
    for end, figure in files.items():
        body = figure["bodies"].get(look["body"])
        if body is None:
            yield {"code": "unknown-body", "file": end}
            continue
        if body.get("playable", True) or body.get("age_group") != look["figure"]:
            yield {"code": "body-of-another-age", "file": end}
        if len(body["areas"]) != 1 + CLOTHES:
            yield {"code": "number-of-colours", "file": end, "areas": len(body["areas"])}
        hair = figure["shapes"].get(look["hair"])
        if hair is None or hair["place"] != "hair" or body["build"] not in hair["art"] or len(hair["areas"]) != 1:
            yield {"code": "unknown-hair", "file": end}


def _check_colours(look: Mapping[str, Any], outfits: Mapping[str, Any]) -> Iterator[Finding]:
    if look["skin"] not in {skin["name"] for skin in outfits["skins"]}:
        yield {"code": "unknown-colour", "colour": look["skin"]}
    if look["hair_colour"] not in outfits["hair"]:
        yield {"code": "unknown-colour", "colour": look["hair_colour"]}
    for area, colour in enumerate(look["clothes"]):
        if colour not in outfits["dyes"]:
            yield {"code": "unknown-colour", "colour": colour}
        light = area == SLEEVES and colour == LIGHT and look["body"].endswith("_dress")
        if colour in LIKE_SKIN and not light:
            yield {"code": "colour-like-skin", "colour": colour}


def check(
    people: Mapping[str, Any],
    figures: Mapping[str, Files],
    outfits: Mapping[str, Any],
    choices: Mapping[str, Any],
) -> list[Finding]:
    """Compare the looks with the figure files, the colours and what players can choose."""

    chosen = {row["animation"] for one in choices["peoples"] for row in one["animations"]}
    offered = {row["figure"] for one in choices["peoples"] for row in one["bodies"]}
    found: list[Finding] = [
        {"code": "players-could-choose-it", "figure": name}
        for name, files in sorted(figures.items())
        if name in offered and not all(map(is_playable, files.values()))
    ]
    for name, look in people.items():
        own: list[Finding] = [{"code": "in-choices-as-well"}] if name in chosen else []
        if look["figure"] in figures:
            own += _check_figure(look, figures[look["figure"]])
        else:
            own.append({"code": "unknown-figure"})
        own += _check_colours(look, outfits)
        found += [{**one, "who": name} for one in own]
    return found


def _places(line: Any, body: Body, roles: Mapping[str, Any], looks: Mapping[str, Any]) -> Iterator[Any]:
    """Yield the places of an item or of one line, and what is wrong with it."""

    colours = {name for group in looks["colours"].values() for name in group}
    if isinstance(line, str):
        if line not in looks["items"]:
            yield {"code": "unknown-item", "item": line}
        lines = looks["items"].get(line, [])
    else:
        lines = [line]
    for name, *dyes in lines:
        for dye in dyes:
            if dye not in colours:
                yield {"code": "unknown-colour", "colour": dye}
        if name in roles:
            if len(dyes) != len({number for _, *order in roles[name] for number in order}):
                yield {"code": "number-of-colours", "piece": name}
            yield from body.places(piece for piece, *_ in roles[name])
        else:
            wrong = list(body.check(name, len(dyes)))
            yield from wrong or body.places([name])


def _pieces(wears: Sequence[Any], roles: Mapping[str, Any], looks: Mapping[str, Any]) -> Iterator[str]:
    """Yield the names of all pieces that somebody wears, in their order."""

    for line in wears:
        for name, *_ in looks["items"].get(line, []) if isinstance(line, str) else [line]:
            yield from (piece for piece, *_ in roles[name]) if name in roles else (name,)


def _check_chosen(chosen: Mapping[str, str], shapes: Mapping[str, Any], choices: Mapping[str, Any]) -> Iterator[Finding]:
    offered = [row for people in choices["peoples"] for row in people["offers"]]
    options = {option["name"]: option for option in choices["options"] if option["kind"] != "body"}
    for name, value in chosen.items():
        if name not in options:
            yield {"code": "unknown-option", "option": name}
            continue
        option = options[name]
        found = next((one for one in option["values"] if one["name"] == value), None)
        if value == "none":
            # A colour that is not chosen is simply not in the list.
            if option["kind"] != "shape" or not any(
                row["option"] == option["number"] and 0 in row["values"] for row in offered
            ):
                yield {"code": "none-does-not-fit", "option": name}
        elif found is None:
            yield {"code": "unknown-value", "option": name, "value": value}
        elif option["kind"] == "shape" and found["shape"] not in shapes:
            yield {"code": "unknown-piece", "piece": found["shape"]}


def _count_chosen(chosen: Mapping[str, str], own: Collection[int], choices: Mapping[str, Any]) -> int:
    """Count the pieces of the body itself, such as hair, a beard or a tail."""

    count = 0
    names = {option["number"]: option["name"] for option in choices["options"]}
    for option in choices["options"]:
        value = chosen.get(option["name"])
        if option["kind"] != "shape" or value == "none" or (value is None and option["number"] not in own):
            continue
        count += 1 + sum(names[layer["coloured_by"]] in chosen for layer in option.get("layers", ()))
    return count


def _plain_clothes(figure: str, outfits: Mapping[str, Any]) -> Collection[str]:
    """Return the pieces of the plain clothes of a body, which may be those of another one."""

    body = outfits["bodies"].get(figure)
    if body is None:
        return outfits["areas"][figure]
    return body["areas"] if "areas" in body else _plain_clothes(body["outfits"], outfits)


def check_adults(
    adults: Mapping[str, Any],
    figures: Mapping[str, Mapping[str, Any]],
    looks: Mapping[str, Any],
    choices: Mapping[str, Any],
    outfits: Mapping[str, Any],
    bodies: Mapping[str, Any],
    others: Collection[str],
) -> list[Finding]:
    """Compare grown people with the pieces of their bodies, what players choose and what items look like."""

    found: list[Finding] = []
    own = {body["figure"]: {row["option"] for row in body["own"]} for one in choices["peoples"] for body in one["bodies"]}
    for who, look in adults.items():
        wrong: list[Finding] = [{"code": "in-another-list-as-well"}] if who in others else []
        if look["figure"] not in figures or look["figure"] not in looks["bodies"]:
            found += [{**one, "who": who} for one in [*wrong, {"code": "unknown-figure"}]]
            continue
        if "sits" not in bodies.get(look["figure"], {}):
            wrong.append({"code": "cannot-sit"})
        shapes = figures[look["figure"]]
        body, roles = Body({"shapes": shapes}), looks["bodies"][look["figure"]]
        wrong += _check_chosen(look["chosen"], shapes, choices)
        # Hair, beard, ears, horns and tail are chosen, not worn.
        grown = {
            shapes[value["shape"]]["place"]
            for option in choices["options"] if option["kind"] == "shape"
            for value in option["values"] if value["shape"] in shapes
        }
        shown: set[str] = set()
        for field, lines in (("wears", look["wears"]), *((held, [look[held]]) for held in HELD if held in look)):
            for line in lines:
                places = list(_places(line, body, roles, looks))
                if not places:
                    wrong.append({"code": "shows-nothing", "field": field, "line": line})
                for place in places:
                    if not isinstance(place, str):
                        wrong.append(place)
                        continue
                    if place != HELD[field] if field in HELD else place in {*HELD.values(), *grown}:
                        wrong.append({"code": "not-for-this-place", "field": field, "place": place})
                    shown.add(place)
        # As many pieces as the plain clothes of this body have, which leave no gap.
        plain = _plain_clothes(look["figure"], outfits)
        missing = {shapes[piece]["place"] for piece in plain} - shown
        if any(shape["place"] == BARE_HANDS for shape in shapes.values()):
            missing.discard(GLOVES)
        # A dress is enough by itself, if nothing before it takes its place. Underclothes are not: nobody wears only those.
        whole = bodies.get(look["figure"], {}).get("pieces", {})
        if next((name for name in _pieces(look["wears"], roles, looks) if shapes.get(name, {}).get("place") == CLOTHES_AT), None) in whole:
            missing = set()
        if missing:
            wrong.append({"code": "without-clothes", "places": sorted(missing)})
        parts = 1 + len(shown) + _count_chosen(look["chosen"], own.get(look["figure"], ()), choices)
        if parts > MOST_PARTS:
            wrong.append({"code": "too-many-parts", "parts": parts})
        found += [{**one, "who": who} for one in wrong]
    return found


def check_images(
    people: Mapping[str, Any], animations: Mapping[str, Any], pictures: Collection[str]
) -> list[Finding]:
    """Whoever has no old animation needs an old picture, and nobody else has one here."""

    found: list[Finding] = []
    for name, look in people.items():
        if (name in animations) == ("image" in look):
            found.append({"code": "image-or-animation", "who": name})
        elif "image" in look and look["image"] not in pictures:
            found.append({"code": "unknown-image", "who": name, "image": look["image"]})
    return found


def validate(root: Path) -> dict[str, Any]:
    diagnostics: list[Finding] = []
    scan = {"people": 0, "adults": 0}
    try:
        table = load_json(root / PEOPLE)
        validate_instance(table, load_json(root / SCHEMA))
        folder = root / FIGURES
        choices, outfits = (load_json(folder / name) for name in ("choices.json", "outfits.json"))
        figures = {
            path.name: {end: read_figure(path / (path.name + end))[0] for end in SIZES}
            for path in folders_of_people(folder)
        }
        diagnostics += check(
            table["people"], figures, outfits, choices
        )
        adults = table.get("adults", {})
        others = {
            *table["people"],
            *load_json(folder / "creatures.json")["creatures"],
            *(row["animation"] for one in choices["peoples"] for row in one["animations"]),
        }
        looks = load_json(folder / "looks.json")
        bodies = load_json(folder / "bodies.json")["bodies"]
        diagnostics += check_adults(adults, read_shapes(root), looks, choices, outfits, bodies, others)
        pictures = {path.stem for path in (root / "arch").rglob("*.png")}
        diagnostics += check_images({**table["people"], **adults}, load_animations(root), pictures)
        scan.update(people=len(table["people"]), adults=len(adults))
    except (ContractError, OSError, KeyError, TypeError, ValueError, AttributeError) as error:
        diagnostics.append({"code": "bad-file", "message": f"{type(error).__name__}: {error}"})
    return {"ok": not diagnostics, "diagnostics": diagnostics, "scan": scan}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true", help="fail on findings")
    arguments = parser.parse_args(argv)
    report = validate(arguments.root.resolve())
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if arguments.check and not report["ok"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
