"""Check what players can choose for the look of a character, and that it keeps its meaning.

A character holds only the numbers of an option and a value. `figures/choices_kept.json` has
every number that was once released; docs/FIGURES.md explains it and `figures/choices.json`.

    python3 tools/validate_choices.py --check
    python3 tools/validate_choices.py --add
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any, Collection, Iterable, Iterator, Mapping, Optional, Sequence


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.content_contracts.contracts import ContractError, load_json, validate_instance
from tools.validate_wall_kinds import load_animations
from tools.world_conversion import ConversionError
from tools.world_conversion.choices import FILE, player_looks
from tools.world_conversion.source import Values, load_prototypes


FIGURES = Path("figures")
CHOICES = Path(FILE)
KEPT = FIGURES / "choices_kept.json"
OUTFITS = FIGURES / "outfits.json"
SCHEMA = Path("schemas/look-choices-v1/choices.schema.json")
VERSION = 1
KINDS = ("peoples", "options", "values")
NONE = 0
# These options have the same colours with the same numbers.
HAIR_COLOURS = ("hair_colour", "highlight_colour")
# What an option of each kind has besides number, name, kind and values, and what its values have.
OPTION_HOLDS = {
    "body": {"coloured_by"},
    "colour": {"free_colours"},
    "shape": {"coloured_by", "areas"},
    "areas": {"coloured_by", "on"},
}
HOLDS = {"body": set(), "colour": {"colour"}, "shape": {"shape"}, "areas": {"areas"}}
# Which options outfits.json gives by the name of a character, and where its colours are.
SKIN, HAIR = "skin", "hair_colour"
# The server and the page refuse more, see decision 0011 of the server.
MOST_VALUES, MOST_BYTES = 1024, 16 * 1024

Finding = dict[str, Any]
Lines = Mapping[str, Mapping[str, Any]]
Shapes = Mapping[str, Mapping[str, Any]]


def _twice(names: Iterable[Any]) -> list[Any]:
    return sorted(name for name, count in Counter(names).items() if count > 1)


def _body_option(choices: Mapping[str, Any]) -> Mapping[str, Any]:
    (option,) = (one for one in choices["options"] if one["kind"] == "body")
    return option


def _check_tones(choices: Mapping[str, Any]) -> Iterator[Finding]:
    """Check that a number means the same colour in the hair and in its highlights."""

    lists = [option["values"] for option in choices["options"] if option["name"] in HAIR_COLOURS]
    for values in lists[1:]:
        if values != lists[0]:
            yield {"code": "highlights-with-other-colours"}


def _check_names(choices: Mapping[str, Any]) -> Iterator[Finding]:
    """Check that every number and name is there once, and that each value has what it needs."""

    lists = [("options", choices["options"]), ("peoples", choices["peoples"])]
    lists += [(option["name"], option["values"]) for option in choices["options"]]
    for where, rows in lists:
        for key in ("number", "name", "race", "shape"):
            for value in _twice(row[key] for row in rows if key in row):
                yield {"code": "there-twice", "in": where, key: value}
    for option in choices["options"]:
        here = {"option": option["name"]}
        if option.keys() - {"number", "name", "kind", "values"} != OPTION_HOLDS[option["kind"]]:
            yield {"code": "option-of-another-kind", **here}
        elif not option["values"] and not option.get("free_colours"):
            yield {"code": "option-without-values", **here}
        for area in _twice(option.get("areas", ())):
            yield {"code": "there-twice", "in": option["name"], "area": area}
        for value in option["values"]:
            if value.keys() - {"number", "name"} != HOLDS[option["kind"]]:
                yield {"code": "value-of-another-kind", "option": option["name"], "value": value["name"]}
    if sum(option["kind"] == "body" for option in choices["options"]) != 1:
        yield {"code": "not-one-option-for-the-body"}
    options = {option["number"]: option for option in choices["options"]}
    for option in choices["options"]:
        here = {"option": option["name"]}
        if "coloured_by" in option and options.get(option["coloured_by"], {}).get("kind") != "colour":
            yield {"code": "coloured-by-no-colour", **here}
        if "on" not in option:
            continue
        shapes = options.get(option["on"], {})
        if shapes.get("kind") != "shape":
            yield {"code": "areas-of-no-shape", **here}
            continue
        for value in option["values"]:
            areas = value.get("areas", ())
            if _twice(areas) or max(areas, default=0) > len(shapes.get("areas", ())):
                yield {"code": "unknown-areas", **here, "value": value["name"]}
    animations = [row["animation"] for people in choices["peoples"] for row in people["animations"]]
    for animation in _twice(animations):
        yield {"code": "there-twice", "in": "peoples", "animation": animation}


def _is_drawn(shape: str, areas: int, own: Optional[str], pieces: Shapes) -> bool:
    """Say whether a body has the shape instead of its own, and the one for under a hat."""

    low = f"{shape}_low"
    if any(name not in pieces or len(pieces[name]["areas"]) != areas for name in (shape, low)):
        return False
    piece = pieces[shape]
    return piece.get("instead") == low and (own is None or piece["place"] == pieces[own]["place"])


def _is_shown(option: Mapping[str, Any], people: Mapping[str, Any], options: Mapping[int, Mapping[str, Any]]) -> bool:
    """Say whether somebody of the people can see a difference when this option is chosen."""

    offered = {row["option"] for row in people["offers"]}
    if option["kind"] == "areas":
        return {option["on"], option["coloured_by"]} <= offered
    if option["kind"] != "colour":
        return True
    has = {mine["option"] for row in people["bodies"] for mine in row["own"]}
    return any(
        other["kind"] == "body" or number in offered or number in has
        for number, other in options.items()
        if other.get("coloured_by") == option["number"]
    )


def _check_people(
    people: Mapping[str, Any], options: Mapping[int, Mapping[str, Any]], body: int, figures: Mapping[str, Shapes]
) -> Iterator[Finding]:
    """Check the bodies of a people, and that all it is offered can be drawn on each of them."""

    where = {"people": people["name"]}
    known = {value["number"] for value in options[body]["values"]}
    bodies = [row["body"] for row in people["bodies"]]
    if _twice(bodies) or not set(bodies) <= known:
        yield {"code": "bad-bodies", **where, "bodies": bodies}
    for row in people["animations"]:
        if row["body"] not in bodies:
            yield {"code": "animation-without-body", **where, "animation": row["animation"]}
    own: dict[tuple[int, int], str] = {}
    for row in people["bodies"]:
        if row["figure"] not in figures:
            yield {"code": "no-such-figure", **where, "figure": row["figure"]}
            return
        for mine in row["own"]:
            kind = options.get(mine["option"], {}).get("kind")
            if kind != "shape" or mine["shape"] not in figures[row["figure"]]:
                yield {"code": "own-shape-is-not-drawn", **where, "shape": mine["shape"]}
                return
            own[row["body"], mine["option"]] = mine["shape"]
    offers = {row["option"]: row["values"] for row in people["offers"]}
    if len(offers) != len(people["offers"]):
        yield {"code": "option-offered-twice", **where}
    if not offers:
        return
    # Whoever has chosen another body needs all that this people can choose on it, too.
    if set(bodies) != known or set(offers.get(body, ())) != known:
        yield {"code": "offers-without-all-bodies", **where}
    for number, values in offers.items():
        if number not in options:
            yield {"code": "unknown-option", **where, "option": number}
            continue
        option = options[number]
        named = {value["number"]: value for value in option["values"]}
        here = {**where, "option": option["name"]}
        if not values and not option.get("free_colours"):
            yield {"code": "nothing-offered", **here}
        if not _is_shown(option, people, options):
            yield {"code": "offered-but-nothing-shows-it", **here}
        if _twice(values):
            yield {"code": "value-offered-twice", **here, "values": _twice(values)}
        # Whoever is bald needs a way back to some hair.
        if NONE in values and (option["kind"] not in ("shape", "areas") or len(values) == 1):
            yield {"code": "none-does-not-fit", **here}
        # What is left out of a request stays, so only 0 takes highlights away again.
        if option["kind"] == "areas" and NONE not in values:
            yield {"code": "none-is-missing", **here}
        for value in values:
            if value == NONE:
                continue
            if value not in named:
                yield {"code": "unknown-value", **here, "value": value}
            elif option["kind"] == "shape":
                for row in people["bodies"]:
                    shape = named[value]["shape"]
                    areas = len(option["areas"])
                    if not _is_drawn(shape, areas, own.get((row["body"], number)), figures[row["figure"]]):
                        yield {"code": "offered-without-picture", **here, "shape": shape, "figure": row["figure"]}


def _check_limits(choices: Mapping[str, Any]) -> Iterator[Finding]:
    """Check that the server can send all offers. No number needs more than 4 bytes."""

    whole = 0
    for people in choices["peoples"]:
        count = sum(len(row["values"]) for row in people["offers"])
        if count > MOST_VALUES:
            yield {"code": "too-many-offers", "people": people["name"], "values": count}
        whole += 16 + 16 * len(people["offers"]) + 4 * count
    if whole > MOST_BYTES:
        yield {"code": "too-many-offers", "bytes": whole}


def _check_outfits(choices: Mapping[str, Any], outfits: Mapping[str, Any]) -> Iterator[Finding]:
    """Check that everybody can go back to the colours that a name gives."""

    given = {
        SKIN: {row["name"]: row["colour"] for row in outfits["skins"]},
        HAIR: outfits["hair"],
    }
    options = {option["name"]: option for option in choices["options"]}
    for name, colours in given.items():
        option = options.get(name, {"number": NONE, "values": []})
        values = {value["name"]: value for value in option["values"]}
        for colour, code in colours.items():
            if values.get(colour, {}).get("colour") != code:
                yield {"code": "colour-of-outfits-differs", "option": name, "colour": colour}
                continue
            for people in choices["peoples"]:
                # Other bodies get their colours by name from somewhere else.
                if not all(row["figure"] in outfits["outfits"] for row in people["bodies"]):
                    continue
                offers = {row["option"]: row["values"] for row in people["offers"]}
                if offers and values[colour]["number"] not in offers.get(option["number"], ()):
                    yield {"code": "colour-of-outfits-not-offered", "people": people["name"], "option": name, "colour": colour}


def _check_animations(choices: Mapping[str, Any], known: Collection[str]) -> Iterator[Finding]:
    for people in choices["peoples"]:
        for row in people["animations"]:
            if row["animation"] not in known:
                yield {"code": "unknown-animation", "people": people["name"], "animation": row["animation"]}


def _check_players(choices: Mapping[str, Any], players: Mapping[str, Mapping[str, str]]) -> Iterator[Finding]:
    """Check that every look of a new character has a people, and the body of its gender."""

    peoples = {people["race"]: people for people in choices["peoples"]}
    names = {value["number"]: value["name"] for value in _body_option(choices)["values"]}
    for look, fields in players.items():
        people = peoples.get(fields.get("race", ""))
        if people is None:
            yield {"code": "look-without-people", "look": look}
        elif people["bodies"]:
            bodies = {row["animation"]: names.get(row["body"]) for row in people["animations"]}
            if bodies.get(fields.get("animation", "")) != ("man" if fields.get("is_male") == "1" else "woman"):
                yield {"code": "look-with-another-body", "look": look}


def lines_now(choices: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Return what the kept file would hold if it was new."""

    def meaning(value: Mapping[str, Any]) -> Any:
        # A colour is missing here, because its tone may change.
        more = [value[key] for key in ("shape", "areas") if key in value]
        return [value["name"], *more] if more else value["name"]

    return {
        "peoples": {str(people["number"]): [people["name"], people["race"]] for people in choices["peoples"]},
        "options": {
            str(option["number"]): [
                option["name"],
                option["kind"],
                *({key: option[key]} for key in ("coloured_by", "on", "areas") if key in option),
            ]
            for option in choices["options"]
        },
        "values": {
            f"{option['number']}.{value['number']}": meaning(value)
            for option in choices["options"]
            for value in option["values"]
        },
    }


def compare(kept: Lines, now: Lines) -> Iterator[Finding]:
    """Yield what would change the look of a character, and what is not kept yet."""

    for kind in KINDS:
        for number, meaning in kept[kind].items():
            if number not in now[kind]:
                yield {"code": "number-is-gone", "in": kind, "number": number, "kept": meaning}
            elif now[kind][number] != meaning:
                yield {"code": "number-means-something-else", "in": kind, "number": number, "kept": meaning, "now": now[kind][number]}
        for number in now[kind].keys() - kept[kind].keys():
            yield {"code": "not-kept", "in": kind, "number": number, "now": now[kind][number]}


def _read_kept(root: Path) -> Lines:
    kept = load_json(root / KEPT)
    good = isinstance(kept, dict) and kept.keys() == {"version", *KINDS} and kept["version"] == VERSION
    if not good or not all(isinstance(kept[kind], dict) for kind in KINDS):
        raise ValueError(f"{KEPT} has an unknown form")
    return kept


def _read_choices(root: Path) -> Mapping[str, Any]:
    choices = load_json(root / CHOICES)
    validate_instance(choices, load_json(root / SCHEMA))
    return choices


def read_shapes(root: Path) -> dict[str, dict[str, Any]]:
    """Return the pieces of each figure that all of its files have for its body."""

    found: dict[str, dict[str, Any]] = {}
    for path in sorted((root / FIGURES).glob("*/*.figure.json")):
        figure, name = load_json(path), path.parent.name
        build = figure["bodies"][name]["build"]
        pieces = {piece: shape for piece, shape in figure["shapes"].items() if build in shape["art"]}
        known = found.setdefault(name, pieces)
        found[name] = {piece: shape for piece, shape in known.items() if piece in pieces}
    return found


def not_offered(choices: Mapping[str, Any], figures: Mapping[str, Shapes]) -> list[dict[str, str]]:
    """List the shapes that all bodies of a people have, but that it is not offered."""

    found = []
    for people in choices["peoples"]:
        offers = {row["option"]: row["values"] for row in people["offers"]}
        for option in choices["options"]:
            for value in option["values"] if offers and option["kind"] == "shape" else ():
                if value["number"] not in offers.get(option["number"], ()) and all(
                    value["shape"] in figures[row["figure"]] for row in people["bodies"]
                ):
                    found.append({"people": people["name"], "shape": value["shape"]})
    return found


def check(
    choices: Mapping[str, Any],
    figures: Mapping[str, Shapes],
    outfits: Mapping[str, Any],
    players: Mapping[str, Mapping[str, str]],
) -> list[Finding]:
    """Return everything that is wrong with the list itself."""

    found = [*_check_names(choices)]
    if found:
        return found  # The other checks go by numbers and names.
    options = {option["number"]: option for option in choices["options"]}
    for people in choices["peoples"]:
        found += _check_people(people, options, _body_option(choices)["number"], figures)
    return [
        *found,
        *_check_limits(choices),
        *_check_tones(choices),
        *_check_outfits(choices, outfits),
        *_check_players(choices, players),
    ]


def validate(root: Path) -> dict[str, Any]:
    diagnostics: list[Finding] = []
    waiting: list[dict[str, str]] = []
    scan = {"values": 0, "peoples": 0, "offers": 0}
    try:
        choices, figures = _read_choices(root), read_shapes(root)
        players = player_looks(Values(load_prototypes(root)))
        diagnostics += check(choices, figures, load_json(root / OUTFITS), players)
        diagnostics += _check_animations(choices, load_animations(root))
        diagnostics += compare(_read_kept(root), lines_now(choices))
        if not diagnostics:
            waiting = not_offered(choices, figures)
        scan = {
            "values": sum(len(option["values"]) for option in choices["options"]),
            "peoples": len(choices["peoples"]),
            "offers": sum(bool(people["offers"]) for people in choices["peoples"]),
        }
    except (ContractError, ConversionError, OSError, KeyError, TypeError, ValueError) as error:
        diagnostics.append({"code": "bad-file", "message": f"{type(error).__name__}: {error}"})
    return {"ok": not diagnostics, "diagnostics": diagnostics, "drawn_but_not_offered": waiting, "scan": scan}


def add(root: Path) -> int:
    """Add the numbers that are missing, and return how many. Old ones stay as they are."""

    choices = _read_choices(root)
    twice = [*_check_names(choices)]
    # Without the file nobody knows what was released, so it is never made anew.
    kept, now = _read_kept(root), lines_now(choices)
    wrong = twice + [one for one in compare(kept, now) if one["code"] != "not-kept"]
    if wrong:
        raise ValueError(f"nothing was added, because old numbers or names do not fit: {wrong}")
    count = sum(len(now[kind].keys() - kept[kind].keys()) for kind in KINDS)
    if count:
        (root / KEPT).write_text(_text(now), encoding="utf-8", newline="\n")
    return count


def _text(lines: Lines) -> str:
    """Write one line for each number, so that a change of an old one is easy to see."""

    parts = [f'  "version": {VERSION}']
    for kind in KINDS:
        numbers = sorted(lines[kind], key=lambda number: [int(part) for part in number.split(".")])
        rows = [f"    {json.dumps(number)}: {json.dumps(lines[kind][number])}" for number in numbers]
        parts.append(f'  "{kind}": {{\n' + ",\n".join(rows) + "\n  }")
    return "{\n" + ",\n".join(parts) + "\n}\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true", help="fail on findings")
    parser.add_argument("--add", action="store_true", help="add what is new, and change nothing old")
    arguments = parser.parse_args(argv)
    root = arguments.root.resolve()
    if arguments.add:
        try:
            print(f"{add(root)} numbers are new in {KEPT}")
        except (ContractError, OSError, ValueError) as error:
            print(error, file=sys.stderr)
            return 1
        return 0
    report = validate(root)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if arguments.check and not report["ok"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
