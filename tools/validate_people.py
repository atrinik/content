#!/usr/bin/env python3
"""Check figures/people.json, which says what each child and teen of the world looks like.

Nobody can choose these looks, and no item shows on them. docs/FIGURES.md explains the file.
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
from tools.figure_files import is_playable, read_figure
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
    scan = {"people": 0}
    try:
        table = load_json(root / PEOPLE)
        validate_instance(table, load_json(root / SCHEMA))
        folder = root / FIGURES
        figures = {
            path.name: {end: read_figure(path / (path.name + end))[0] for end in SIZES}
            for path in sorted(folder.iterdir())
            if path.is_dir()
        }
        diagnostics += check(
            table["people"], figures, load_json(folder / "outfits.json"), load_json(folder / "choices.json")
        )
        pictures = {path.stem for path in (root / "arch").rglob("*.png")}
        diagnostics += check_images(table["people"], load_animations(root), pictures)
        scan["people"] = len(table["people"])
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
