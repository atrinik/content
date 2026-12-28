"""Check the 3D models of things and the table that says which pictures they stand for.

`tools/check_models.py` came with the models and checks everything inside `models3d/`. It
knows nothing of the rest of this repository, so this adds what the table says about `arch/`:
a renamed picture or archetype would only show in the game. docs/MODELS.md explains the files.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Collection, Iterable, Iterator, Mapping, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.validate_wall_kinds import load_animations
from tools.world_conversion.source import Prototype, load_prototypes


FOLDER = Path("models3d")
TOOL = Path(__file__).with_name("check_models.py")
COLUMNS = (
    "picture", "archetypes", "model", "dye", "turn", "east", "south", "up", "pose", "line", "use", "note",
)
NUMBER = re.compile(r"-?\d+(\.\d+)?")
FILES = {"COPYING", "CREDITS.md", "SHA256SUMS", "creatures.json", "models", "models.tsv", "pictures"}


def check_files(folder: Path) -> list[dict[str, Any]]:
    """Return what the tool of the models finds, and what does not belong into the folder."""

    names = {path.name for path in folder.glob("*")}
    found = [{"code": "missing-file", "file": name} for name in sorted(FILES - names)]
    found += [{"code": "unknown-file", "file": name} for name in sorted(names - FILES)]
    run = subprocess.run(
        [sys.executable, "-I", str(TOOL), str(folder)], capture_output=True, encoding="utf-8", check=False
    )
    faults = [line[4:] for line in run.stdout.splitlines() if line.startswith("NO: ")]
    if run.returncode and not faults:
        faults = [run.stderr.strip()[-500:] or f"the tool ended with {run.returncode}"]
    return found + [{"code": "bad-models", "message": fault} for fault in faults]


def read_table(folder: Path) -> list[dict[str, str]]:
    with (folder / "models.tsv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE))


def check_values(lines: Iterable[Mapping[str, str]]) -> Iterator[dict[str, Any]]:
    """Check the columns that the tool of the models does not look at."""

    for number, line in enumerate(lines, 2):
        if tuple(line) != COLUMNS or None in line.values():
            yield {"code": "other-columns", "line": number}
            continue
        nothing = line["model"] == "-"
        fits = {
            "archetypes": bool(line["archetypes"].strip()),
            "line": line["line"] in (("-",) if nothing else ("yes", "no")),
            "use": line["use"] in ("both", "one of", "-"),
        }
        for column in ("east", "south", "up"):
            fits[column] = bool(NUMBER.fullmatch(line[column])) or (nothing and line[column] == "-")
        for column, fit in fits.items():
            if not fit:
                yield {"code": "bad-value", "column": column, "line": number, "value": line[column]}


def check_names(
    lines: Iterable[Mapping[str, str]],
    pictures: Collection[str],
    prototypes: Mapping[str, Prototype],
    animations: Mapping[str, tuple[int, list[str]]],
) -> Iterator[dict[str, Any]]:
    """Check that `arch/` has every picture of the table, and archetypes that show it."""

    for number, line in enumerate(lines, 2):
        where = {"line": number, "picture": line["picture"]}
        if line["picture"] not in pictures:
            yield {"code": "unknown-picture", **where}
        for name in line["archetypes"].split():
            if name not in prototypes:
                yield {"code": "unknown-archetype", "archetype": name, **where}
                continue
            fields = prototypes[name].fields
            shown = animations.get(fields.get("animation", ""), (1, []))[1]
            if line["picture"] != fields.get("face") and line["picture"] not in shown:
                yield {"code": "archetype-without-the-picture", "archetype": name, **where}


def validate(root: Path) -> dict[str, Any]:
    folder = root / FOLDER
    diagnostics = check_files(folder)
    lines: list[dict[str, str]] = []
    if not diagnostics:
        lines = read_table(folder)
        diagnostics += check_values(lines)
    if not diagnostics:
        pictures = {path.stem for path in (root / "arch").rglob("*.png")}
        diagnostics += check_names(lines, pictures, load_prototypes(root), load_animations(root))
    return {
        "ok": not diagnostics,
        "diagnostics": diagnostics,
        "scan": {
            "models": len(list((folder / "models").glob("*.twmodel"))),
            "pictures": len({line.get("picture") for line in lines}),
        },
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
