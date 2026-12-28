#!/usr/bin/env python3
"""Check the lists that say which creature is drawn as which figure and as which 3D model.

They are figures/creatures.json and models3d/creatures.json. docs/FIGURES.md and docs/MODELS.md
explain them.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Any, Collection, Iterator, Mapping, Optional, Sequence


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.check_models import read_model
from tools.content_contracts.contracts import ContractError, load_json, validate_instance
from tools.figure_files import read_figure
from tools.validate_wall_kinds import load_animations


FIGURES = Path("figures")
MODELS = Path("models3d")
LIST = "creatures.json"
FIGURE_SCHEMA = Path("schemas/figure-creatures-v1/creatures.schema.json")
MODEL_SCHEMA = Path("schemas/model-creatures-v1/creatures.schema.json")
SIZES = (".figure.json", ".half.figure.json")
# Every creature can stand, walk, attack, be hit and die. A client has something else for the rest.
ACTIONS = frozenset({"idle", "walk", "strike", "hurt", "fall"})

Finding = dict[str, Any]


def _figure_areas(name: str, figure: Mapping[str, Any]) -> Optional[int]:
    """Return how many colours a figure takes, or nothing without a body of its own name."""

    body = figure["bodies"].get(name)
    return None if body is None else len(body["areas"])


def check_figures(files: Mapping[str, Mapping[str, Any]]) -> Iterator[Finding]:
    """Check that each figure has one body without pieces, and pictures for all that happens to a creature."""

    for name, sizes in sorted(files.items()):
        for end, figure in sizes.items():
            where = {"figure": name, "file": name + end}
            if set(figure["bodies"]) != {name}:
                yield {"code": "other-body", **where}
            if figure["shapes"]:
                yield {"code": "pieces-of-a-creature", "pieces": sorted(figure["shapes"]), **where}
            if missing := ACTIONS - set(figure["actions"]):
                yield {"code": "missing-actions", "actions": sorted(missing), **where}


def check_models(files: Mapping[str, Mapping[str, Any]]) -> Iterator[Finding]:
    for name, model in sorted(files.items()):
        if missing := ACTIONS - set(model["moves"]):
            yield {"code": "missing-actions", "actions": sorted(missing), "model": name}


def check_creatures(
    creatures: Mapping[str, Mapping[str, Any]],
    kind: str,
    colours: str,
    areas: Mapping[str, Optional[int]],
    animations: Collection[str],
    people: Collection[str],
) -> Iterator[Finding]:
    """Compare the creatures of a list with what they are drawn as, and with the art.

    A model has colours of its own for its dye areas, so it needs no dye. But where one creature has some,
    the others with the same model are told apart only by theirs.
    """

    dyed = {look[kind] for look in creatures.values() if look[colours]}
    for name, look in creatures.items():
        where = {"creature": name, kind: look[kind]}
        if name not in animations:
            yield {"code": "unknown-animation", **where}
        if name in people:
            yield {"code": "in-the-lists-of-people-as-well", **where}
        if look[kind] not in areas:
            yield {"code": f"unknown-{kind}", **where}
        elif kind == "model" and look[kind] not in dyed:
            continue
        elif areas[look[kind]] not in (None, len(look[colours])):
            yield {"code": "number-of-colours", "areas": areas[look[kind]], **where}
    for unused in sorted(set(areas) - {look[kind] for look in creatures.values()}):
        yield {"code": "unused", kind: unused}


def _people(figures: Path) -> set[str]:
    choices = load_json(figures / "choices.json")["peoples"]
    adults = {look["animation"] for people in choices for look in people["animations"]}
    world = load_json(figures / "people.json")
    return adults | world["people"].keys() | world.get("adults", {}).keys()


def validate(root: Path) -> dict[str, Any]:
    diagnostics: list[Finding] = []
    scan = {"figures": 0, "models": 0}
    file = FIGURES / LIST
    try:
        animations, people = load_animations(root), _people(root / FIGURES)
        table = load_json(root / file)
        validate_instance(table, load_json(root / FIGURE_SCHEMA))
        files = {
            name: {end: read_figure(root / FIGURES / name / (name + end))[0] for end in SIZES}
            for name in table["figures"]
        }
        areas = {name: _figure_areas(name, sizes[SIZES[0]]) for name, sizes in files.items()}
        found = [*check_figures(files)]
        found += check_creatures(table["creatures"], "figure", "colours", areas, animations, people)
        diagnostics += [{"file": str(file), **one} for one in found]
        scan["figures"] = len(table["creatures"])

        file = MODELS / LIST
        table = load_json(root / file)
        validate_instance(table, load_json(root / MODEL_SCHEMA))
        models = {
            name: read_model((root / MODELS / "models" / f"{name}.twmodel").read_bytes())
            for name in {look["model"] for look in table["creatures"].values()}
        }
        areas = {name: len(model["areas"]) for name, model in models.items()}
        found = [*check_models(models)]
        found += check_creatures(table["creatures"], "model", "dyes", areas, animations, people)
        diagnostics += [{"file": str(file), **one} for one in found]
        scan["models"] = len(table["creatures"])
    except (ContractError, OSError, KeyError, TypeError, ValueError, AttributeError, struct.error) as error:
        diagnostics.append({"code": "bad-file", "file": str(file), "message": f"{type(error).__name__}: {error}"})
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
