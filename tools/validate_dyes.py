"""Check that what dyed items of players hold still means the same.

Pots and what they are made of also need their pictures.

Such an item holds only the number of a colour and the name of a dye.
`figures/dyes_kept.json` has what was once released; docs/WORLD_DYES.md explains it.

    python3 tools/validate_dyes.py --check
    python3 tools/validate_dyes.py --add
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Iterator, Mapping, Optional, Sequence


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.content_contracts.contracts import ContractError, load_json
from tools.validate_looks import WORN, without_number
from tools.world_conversion import ConversionError, newcomers
from tools.world_conversion.dyes import DYES, Dyes, by_hand, image_of, numbers, pot_of, read_figures
from tools.world_conversion.source import Thing, Values, load_prototypes


LOOKS = Path("figures/looks.json")
KEPT = Path("figures/dyes_kept.json")
PICTURES = Path("materials/items/items.json")
VERSION = 1

Finding = dict[str, Any]
Lines = Mapping[str, Mapping[str, Any]]


def lines_now(root: Path, looks: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Return what the file would hold if it was new."""

    pictures = {picture: numbers(parts) for picture, parts in looks["items"].items()}
    prototypes = load_prototypes(root)
    values = Values(prototypes)
    items = {}
    for name in prototypes:
        fields = values.fields(Thing(name, (), None, ()))
        picture = without_number(fields.get("face", ""))
        is_worn = int(fields.get("type", 0)) in WORN and fields.get("no_pick") != "1"
        if is_worn and pictures.get(picture):
            items[name.lower()] = picture
    return {
        "dyes": {name: DYES for name in looks["colours"][DYES]},
        "pictures": {picture: areas for picture, areas in pictures.items() if areas},
        "items": items,
    }


def compare(kept: Lines, now: Lines, looks: Mapping[str, Any]) -> Iterator[Finding]:
    """Yield what would change the meaning of an item, and what is not kept yet."""

    group_of = {name: group for group, named in looks["colours"].items() for name in named}
    for dye, group in kept["dyes"].items():
        if dye not in group_of:
            yield {"code": "dye-is-gone", "dye": dye}
        elif group_of[dye] != group:
            yield {"code": "dye-in-another-group", "dye": dye, "kept": group, "now": group_of[dye]}
    for picture, areas in kept["pictures"].items():
        # A picture can go away: then the items that had it show another one.
        if picture not in looks["items"]:
            continue
        found = numbers(looks["items"][picture])
        if found[: len(areas)] != areas:
            yield {"code": "areas-differ", "picture": picture, "kept": areas, "now": found}
        elif len(found) > len(areas):
            yield {"code": "not-kept", "picture": picture, "now": found}
    for kind in ("dyes", "pictures", "items"):
        for name in sorted(now[kind].keys() - kept[kind].keys()):
            yield {"code": "not-kept", kind: name}


def other_pictures(kept: Lines, now: Lines) -> list[dict[str, str]]:
    """List the items with another picture than before. Their dyes stay by number."""

    return [
        {"item": item, "kept": picture, "now": now["items"].get(item, "")}
        for item, picture in kept["items"].items()
        if now["items"].get(item) != picture
    ]


def _read_kept(root: Path) -> Lines:
    kept = load_json(root / KEPT)
    if kept.keys() != {"version", "dyes", "pictures", "items"} or kept["version"] != VERSION:
        raise ValueError(f"{KEPT} has an unknown form")
    return kept


def validate(root: Path) -> dict[str, Any]:
    diagnostics: list[Finding] = []
    others: list[dict[str, str]] = []
    scan = {"dyes": 0, "pictures": 0, "can_be_dyed": 0}
    try:
        looks = load_json(root / LOOKS)
        takes = Dyes(looks, read_figures(root)).takes
        # In small worlds the converter lets this pass.
        for picture in sorted(by_hand()["takes"].keys() - takes.keys()):
            diagnostics.append({"code": "exception-for-no-picture", "picture": picture})
        drawn = load_json(root / PICTURES)["pictures"]
        shown = {pot_of(dye): image_of(dye) for dye in looks["colours"][DYES]}
        shown.update((name, fields["image"]) for name, fields in by_hand()["ingredients"].items())
        shown["dye_kettle"] = newcomers.by_hand()["kettle"]["image"]
        for item, image in shown.items():
            if image not in drawn:
                diagnostics.append({"code": "item-without-picture", "item": item})
        kept, now = _read_kept(root), lines_now(root, looks)
        diagnostics += compare(kept, now, looks)
        others = other_pictures(kept, now)
        can_be = sum("dye" in takes[picture] for picture in now["items"].values())
        scan = {"dyes": len(now["dyes"]), "pictures": len(now["pictures"]), "can_be_dyed": can_be}
    except (ContractError, ConversionError, OSError, KeyError, TypeError, ValueError) as error:
        diagnostics.append({"code": "bad-file", "message": f"{type(error).__name__}: {error}"})
    return {
        "ok": not diagnostics,
        "diagnostics": diagnostics,
        "items_with_another_picture": others,
        "scan": scan,
    }


def add(root: Path) -> int:
    """Add the lines that are missing, and return how many. Old ones stay as they are."""

    looks = load_json(root / LOOKS)
    now = lines_now(root, looks)
    # Without the file nobody knows what was released, so it is never made anew.
    kept = _read_kept(root)
    wrong = [one for one in compare(kept, now, looks) if one["code"] != "not-kept"]
    if wrong:
        raise ValueError(f"nothing was added, because old lines do not fit: {wrong}")
    count = 0
    result: dict[str, Any] = {"version": VERSION}
    for kind in ("dyes", "pictures", "items"):
        lines = dict(kept[kind])
        for name, value in now[kind].items():
            # An item with another picture keeps its line, and so stays in the report.
            is_longer = kind == "pictures" and value != lines.get(name)
            if name not in lines or is_longer:
                lines[name] = value
                count += 1
        result[kind] = dict(sorted(lines.items()))
    if count:
        (root / KEPT).write_text(_text(result), encoding="utf-8", newline="\n")
    return count


def _text(kept: Mapping[str, Any]) -> str:
    """Write one line for each thing, so that a change of an old one is easy to see."""

    parts = [f'  "version": {kept["version"]}']
    for kind in ("dyes", "pictures", "items"):
        rows = [f"    {json.dumps(key)}: {json.dumps(value)}" for key, value in kept[kind].items()]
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
            print(f"{add(root)} lines are new in {KEPT}")
        except (ContractError, ConversionError, OSError, ValueError) as error:
            print(error, file=sys.stderr)
            return 1
        return 0
    report = validate(root)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if arguments.check and not report["ok"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
