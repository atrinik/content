#!/usr/bin/env python3
"""Check what figures/bodies.json says about each body against the figure files."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterator, Mapping, Optional, Sequence


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.content_contracts.contracts import ContractError, load_json, validate_instance
from tools.figure_files import folders_of_people, is_playable, read_figure


FIGURES = Path("figures")
BODIES = FIGURES / "bodies.json"
SCHEMA = Path("schemas/figure-bodies-v1/bodies.schema.json")
SIZES = (".sit.figure.json", ".sit.half.figure.json")
POSE = re.compile("[1-9][0-9]*")
# A piece at one of these places dresses the whole body if it takes the underclothes of the hips away.
WHOLE = {"shirt", "under_low"}
LOWER = "lower"

Finding = dict[str, Any]
# How many pictures each action has.
Counts = Mapping[str, int]


def _check_way(pose: str, way: Sequence[Any], counts: Counts) -> Iterator[Finding]:
    for stretch in way:
        kinds = [type(part) for part in stretch]
        if kinds != [str, int, int]:
            yield {"code": "bad-stretch", "stretch": stretch}
            continue
        action, start, end = stretch
        if action not in counts:
            yield {"code": "unknown-action", "action": action}
        elif not 0 <= start < end <= counts[action]:
            yield {"code": "pictures-outside-the-action", "stretch": stretch, "pictures": counts[action]}
        elif stretch is way[-1] and not (action.endswith(f"_{pose}") and end == counts[action]):
            yield {"code": "ends-in-another-pose", "stretch": stretch}


def _check_sits(sits: Mapping[str, Any], counts: Counts, half: bool = False) -> Iterator[Finding]:
    """Check that each pose can be reached, left and drawn with the actions of one figure file."""

    ways, leads = sits["ways"], sits["next"]
    wrong = sorted(key for key in {*ways, *leads} if not POSE.fullmatch(key))
    if wrong:
        yield {"code": "bad-pose", "poses": wrong}
        return
    for where, poses in (("first", sits["first"]), *leads.items()):
        if len(set(poses)) != len(poses):
            yield {"code": "pose-there-twice", "in": where}
    poses = {int(pose) for pose in ways}
    named = {*map(int, leads), *sits["first"], *(pose for after in leads.values() for pose in after)}
    if named != poses or len(leads) != len(ways):
        yield {"code": "poses-differ", "with_a_way": sorted(poses), "named": sorted(named)}
        return
    reached, waiting = set(), list(sits["first"])
    while waiting:
        pose = waiting.pop()
        if pose not in reached:
            reached.add(pose)
            waiting += leads[str(pose)]
    if reached != poses:
        yield {"code": "never-reached", "poses": sorted(poses - reached)}
    for pose, way in ways.items():
        if f"rest_{pose}" not in counts:
            yield {"code": "unknown-action", "action": f"rest_{pose}"}
        for found in _check_way(pose, way, counts):
            yield {**found, "pose": int(pose)}
    for action, pictures in sits.get("barefoot", {}).items():
        if action not in counts:
            yield {"code": "unknown-action", "action": action}
        # A loop can stand still in the half size: one picture, which needs one number.
        elif len(pictures) != counts[action] and not (half and counts[action] == len(set(pictures)) == 1):
            yield {"code": "barefoot-for-other-pictures", "action": action, "pictures": counts[action]}
    for pose, after in leads.items():
        for other in after:
            # A change can also be shown backwards.
            if not {f"turn_{pose}_{other}", f"turn_{other}_{pose}"} & counts.keys():
                yield {"code": "change-without-pictures", "from": int(pose), "to": other}


def check(bodies: Mapping[str, Any], figures: Mapping[str, Mapping[str, Counts]]) -> list[Finding]:
    """Compare the bodies with the actions in their figure files, by the name of the file."""

    found = [{"code": "body-without-entry", "body": body} for body in sorted(figures.keys() - bodies.keys())]
    found += [{"code": "entry-without-body", "body": body} for body in sorted(bodies.keys() - figures.keys())]
    for body in sorted(bodies.keys() & figures.keys()):
        about = bodies[body]
        if about["sits"]["lower"] >= about["head"]:
            found.append({"code": "head-below-the-feet", "body": body})
        for file, counts in figures[body].items():
            found += [{**one, "file": file, "body": body} for one in _check_sits(about["sits"], counts, ".half." in file)]
    return found


def check_clothes(about: Mapping[str, Any], figure: Mapping[str, Any]) -> Iterator[Finding]:
    """Check what is said about the clothes of one body, against its figure file for standing.

    A client puts plain clothes on wherever somebody wears nothing. It must not do that where one
    piece dresses the whole body, and it must do it everywhere else, or somebody lacks clothes.
    """

    if not is_playable(figure) and ("pieces" in about or "barefoot" in about["sits"]):
        yield {"code": "clothes-of-the-young"}
    shapes = figure["shapes"]
    stand_ins = {shape["instead"] for shape in shapes.values() if "instead" in shape}
    whole = {
        name
        for name, shape in shapes.items()
        if shape["place"] in WHOLE and LOWER in shape.get("takes", ()) and name not in stand_ins
    }
    for name in sorted(whole ^ about.get("pieces", {}).keys()):
        yield {"code": "whole-is-missing" if name in whole else "not-whole", "piece": name}


def _read_counts(root: Path) -> dict[str, dict[str, Counts]]:
    folders = folders_of_people(root / FIGURES)
    return {
        folder.name: {
            folder.name + end: {
                name: len(action["millis"]) for name, action in load_json(folder / (folder.name + end))["actions"].items()
            }
            for end in SIZES
        }
        for folder in folders
    }


def validate(root: Path) -> dict[str, Any]:
    diagnostics: list[Finding] = []
    scan = {"bodies": 0, "poses": 0}
    try:
        about = load_json(root / BODIES)
        validate_instance(about, load_json(root / SCHEMA))
        bodies = about["bodies"]
        diagnostics += check(bodies, _read_counts(root))
        for folder in folders_of_people(root / FIGURES):
            if folder.name in bodies:
                figure, _ = read_figure(folder / f"{folder.name}.figure.json")
                diagnostics += [
                    {**one, "body": folder.name} for one in check_clothes(bodies[folder.name], figure)
                ]
        scan = {"bodies": len(bodies), "poses": sum(len(body["sits"]["ways"]) for body in bodies.values())}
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
