"""Command line: convert, compare and check the world."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any, Mapping, Optional, Sequence

from . import ConversionError, ages, faces, water, weather, young
from .compare import compare
from .changes import changes
from .names import names
from .newcomers import add
from .play import Outcome
from .rules import rules
from .source import load
from .trade import table
from .world import Builder, World, write


REPORT = "report.json"
REPORT_FORMATS = (  # The current one first.
    "atrinik.world-conversion/14",
    "atrinik.world-conversion/13",
    "atrinik.world-conversion/12",
    "atrinik.world-conversion/11",
    "atrinik.world-conversion/10",
    "atrinik.world-conversion/9",
    "atrinik.world-conversion/8",
    "atrinik.world-conversion/7",
    "atrinik.world-conversion/6",
    "atrinik.world-conversion/5",
    "atrinik.world-conversion/4",
    "atrinik.world-conversion/3",
    "atrinik.world-conversion/2",
    "atrinik.world-conversion/1",
)


def _prepare(output: Path) -> None:
    """Replace an earlier conversion, and refuse to touch anything else."""

    if output.exists() and any(output.iterdir()):
        try:
            report = json.loads((output / REPORT).read_text(encoding="utf-8"))
            known = report["format"] in REPORT_FORMATS
        except (OSError, ValueError, KeyError, TypeError):
            known = False
        if not known:
            raise ConversionError(f"{output} is not empty and not a conversion")
        for name in ("world", "pack"):
            if (output / name).exists():
                shutil.rmtree(output / name)
        (output / REPORT).unlink()
    output.mkdir(parents=True, exist_ok=True)


def _summary(world: World, compared: Optional[Outcome], added: Mapping[str, Any]) -> str:
    def rows_of(title: str, rows: Mapping[str, int]) -> list[str]:
        lines = [f"| {title} | Count |", "|---|---:|"]
        return [*lines, *(f"| {name} | {count:,} |" for name, count in rows.items()), ""]

    findings = Counter(finding.kind for finding in world.findings)
    talks = Counter(finding.kind for finding in world.talk_findings)
    trade = Counter(finding.kind for finding in world.trade_findings)
    scripts: Counter[str] = Counter()
    for script in world.scripts:
        scripts[script.waits_for] += len(script.places)
    told = {
        "talks": compared.talks,
        "replies": compared.replies,
        "situations of triggers": compared.triggers,
        "openings, topics, cases and answers that never came up": len(compared.unused),
        "answers at which Classic's own script stops": len(compared.broken),
    } if compared else {}
    left_out: Counter[str] = Counter()
    for item, places in world.left_out.items():
        left_out[f"{item.kind}: `{item.field}`, {item.why}"] += len(places)
    items = world.items
    groups = {name: len(found) for name, found in items.groups.items()}
    without_group = {
        f"{item['kind']}: {item['why']}": len(item["definitions"]) + len(item["places"])
        for item in items.without_group
    }
    bags = {
        f"{name} ({bag.get('only_for', 'any group')})": bag["weight_percent"]
        for name, bag in items.bags.items()
    }
    shown = [*world.looks["definitions"].values(), *world.looks["others"]]
    looks = Counter("something" if item["look"] else item["why"] for item in shown)
    magic = Counter(item["magic"] for item in shown)
    dyed = Counter(item["kind"] for item in shown if "dye" in item.get("takes", ()))
    kinds = Counter(item["kind"] for item in shown)
    special = {look: len(found) for look, found in world.looks["only_special"].items()}
    sky, waters = added["weather"], added["water"]
    grounds = {name: len(found) for name, found in sky["grounds"].items()}
    areas = {f"{name} ({area['climate']})": area["maps"] for name, area in sky["areas"].items()}
    areas.update(
        {f"{name} (none yet)": item["maps"] for name, item in sky["without_area"].items()}
    )
    return "\n".join(
        [
            "## World conversion",
            "",
            *rows_of("Converted", world.counts),
            *rows_of("Exits", world.exits),
            *rows_of("Items by group", groups),
            *rows_of("Can be picked up, but in no group", without_group),
            *rows_of("Bags: percent that the contents still weigh", bags),
            *rows_of("What others see of worn items", dict(looks.most_common())),
            *rows_of("Magic that others see on them", dict(magic.most_common())),
            *rows_of("Can be dyed, by kind", {f"{k} (of {kinds[k]})": dyed[k] for k in sorted(kinds)}),
            *rows_of("Plants and the like for dyes, which Classic does not have", added.get("plants", {})),
            *rows_of("Maps in each weather area (climate)", areas),
            *rows_of("Rooms without a roof that get no weather: tiles", sky["rooms"]),
            *rows_of("At home in snow only where it is cold", sky["at_home_where_it_is_cold"]),
            *rows_of("Grounds by what snow and water do there", grounds),
            *rows_of("Tiles of water by kind", waters["tiles"]),
            *rows_of("Rivers that end in the sea: tiles", waters["rivers"]),
            *rows_of("Looks that only special items have", special),
            *rows_of("To check by hand", dict(findings.most_common())),
            *rows_of("Talks and quests: what is left", dict(sorted(talks.items()))),
            *rows_of("Shops and services: to check by hand", dict(sorted(trade.items()))),
            *rows_of("Scripts that wait, by who gets them: places", dict(sorted(scripts.items()))),
            *rows_of("Talks compared with Classic", told),
            *rows_of("Left out, as nothing uses it", dict(left_out.most_common())),
        ]
    )


def _write(output: Path, report: dict[str, Any]) -> None:
    (output / REPORT).write_text(
        json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def convert(
    root: Path, output: Path, tilewright: Optional[Path]
) -> tuple[World, Optional[Outcome], Mapping[str, Any]]:
    source = load(root, names().material_words())
    builder = Builder(source)
    world = builder.build()
    added = add(world.documents, builder.looks.dyes, source.maps)
    _prepare(output)
    report: dict[str, Any] = {
        "format": REPORT_FORMATS[0],
        "counts": world.counts,
        "exits": world.exits,
        "findings": [finding._asdict() for finding in world.findings],
        "talks": [finding._asdict() for finding in world.talk_findings],
        "left_out": [
            {**item._asdict(), "places": places}
            for item, places in world.left_out.items()
        ],
        "trade": [finding._asdict() for finding in world.trade_findings],
        "changed_on_purpose": changes(),
        "scripts": [script._asdict() for script in world.scripts],
        "trade_changed_on_purpose": table().changed,
        "trade_left_out": table().left_out,
        "items": world.items._asdict(),
        "looks": world.looks,
        "rules_left_out": rules().left_out,
        "newcomers": added.report,
    }
    _write(output, report)  # It helps to have it if the comparison fails.
    write(world, output / "world")
    compared = compare(
        output / "world",
        source,
        world.findings,
        world.left_out,
        world.talk_findings,
        world.scripts,
    )
    if compared.talks:
        report["talks_compared"] = compared.talks._asdict()
        _write(output, report)
    # Only now, because Classic has nothing to compare these with.
    sky = weather.add({**world.documents, **added.documents})
    report["weather"] = sky.report
    kinds = water.add({**world.documents, **added.documents, **sky.documents})
    report["water"] = kinds.report
    _write(output, report)
    changed = {**added.documents, **sky.documents, **kinds.documents}
    changed.update(young.add({**world.documents, **changed}))
    given = faces.add({**world.documents, **changed})
    report["faces"] = given.report
    _write(output, report)
    changed.update(given.documents)
    changed.update(ages.add({**world.documents, **changed}))
    write(world._replace(documents=changed), output / "world")
    if tilewright:
        (output / "pack").mkdir()
        for command in (
            ["validate", output / "world"],
            ["compile", output / "world", output / "pack"],
        ):
            subprocess.run([tilewright, *command], check=True)
    return world, compared.talks, {**added.report, "weather": sky.report, "water": kinds.report}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m tools.world_conversion")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--tilewright", type=Path, help="Tilewright tool that checks and packs the world"
    )
    parser.add_argument("--summary", type=Path, help="append the summary to this file")
    arguments = parser.parse_args(argv)
    try:
        world, compared, added = convert(
            arguments.root.resolve(strict=True),
            arguments.output.resolve(),
            arguments.tilewright and arguments.tilewright.resolve(strict=True),
        )
    except ConversionError as error:
        print(f"world conversion: {error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(f"world conversion: Tilewright refused it: {error}", file=sys.stderr)
        return 1
    summary = _summary(world, compared, added)
    print(summary)
    if arguments.summary:
        with arguments.summary.open("a", encoding="utf-8") as stream:
            stream.write(summary + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
