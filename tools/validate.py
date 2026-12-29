#!/usr/bin/env python3
"""Validate authored content boundaries and a clean runtime collection."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.content_core import audit_project
from tools.build_runtime import build as build_runtime
from tools.archetype_plurals import (
    MANIFEST_PATH,
    audit as audit_archetype_plurals,
    load_manifest,
)
from tools.m1_foundations import validate as validate_m1_foundations
from tools.release_line_parity import load_and_validate as validate_release_line_parity
from tools.validate_status_icons import validate as validate_status_icons
from tools.validate_exits import validate as validate_exits
from tools.validate_figures import validate as validate_figures
from tools.validate_models import validate as validate_models
from tools.validate_floors import validate as validate_floors
from tools.validate_bodies import validate as validate_bodies
from tools.validate_choices import validate as validate_choices
from tools.validate_creatures import validate as validate_creatures
from tools.validate_dyes import validate as validate_dyes
from tools.validate_looks import validate as validate_looks
from tools.validate_people import validate as validate_people
from tools.validate_tiling import validate as validate_tiling
from tools.validate_wall_kinds import validate as validate_wall_kinds


ROOT = Path(__file__).parents[1].resolve()


def main() -> int:
    required = (
        ROOT / "arch" / "COPYING",
        ROOT / "figures" / "COPYING",
        ROOT / "maps" / "COPYING",
        ROOT / "materials" / "COPYING",
        ROOT / "materials" / "ground" / "COPYING",
        ROOT / "models3d" / "COPYING",
        ROOT / "tools" / "COPYING",
    )
    for path in required:
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"missing required license file: {path.relative_to(ROOT)}")

    for root_name in ("arch", "contracts", "figures", "maps", "materials", "models3d", "editor", "schemas", "tools"):
        for path in (ROOT / root_name).rglob("*"):
            if path.is_symlink():
                raise ValueError(f"symbolic links are not allowed: {path.relative_to(ROOT)}")

    parity_report = validate_release_line_parity(ROOT)
    print(
        "Release-line parity ledger: {} commits in {} outcomes; {} tree exceptions.".format(
            parity_report["commits"],
            parity_report["outcomes"],
            parity_report["tree_exceptions"],
        ),
        flush=True,
    )

    subprocess.run(
        [
            sys.executable,
            "-m",
            "unittest",
            "tools.tests.test_content_catalog",
            "tools.tests.test_classic_target",
            "tools.tests.test_interface_compiler",
            "tools.tests.test_archetype_plurals",
            "tools.tests.test_content_contracts",
            "tools.tests.test_content_core",
            "tools.tests.test_content_schema",
            "tools.tests.test_syntax_evaluation",
            "tools.tests.test_world_content_audit",
            "tools.tests.test_m1_foundations",
            "tools.tests.test_release_guidance",
            "tools.tests.test_release_line_parity",
            "tools.tests.test_figure_files",
            "tools.tests.test_pr_metadata",
            "tools.tests.test_old_pictures",
            "tools.tests.test_packet_commands",
            "tools.tests.test_python_commands",
            "tools.tests.test_python_scripts",
            "tools.tests.test_status_icons",
            "tools.tests.test_validate_bodies",
            "tools.tests.test_validate_choices",
            "tools.tests.test_validate_creatures",
            "tools.tests.test_validate_dyes",
            "tools.tests.test_validate_exits",
            "tools.tests.test_validate_figures",
            "tools.tests.test_validate_floors",
            "tools.tests.test_validate_looks",
            "tools.tests.test_validate_models",
            "tools.tests.test_validate_people",
            "tools.tests.test_validate_tiling",
            "tools.tests.test_validate_wall_kinds",
            "tools.tests.test_world_conversion",
            "tools.tests.test_world_dialogue",
            "tools.tests.test_world_dyes",
            "tools.tests.test_world_trade",
            "tools.tests.test_world_triggers",
            "tools.tests.test_world_water",
            "tools.tests.test_world_weather",
            "tools.tests.test_world_ages",
            "tools.tests.test_world_young",
            "tools.tests.test_world_faces",
        ],
        cwd=ROOT,
        check=True,
    )
    plural_report = audit_archetype_plurals(
        ROOT, load_manifest(ROOT / MANIFEST_PATH)
    )
    status_icon_report = validate_status_icons(ROOT)
    print(
        "Status icons: {} canonical imports and {} fixed statuses validated.".format(
            status_icon_report["canonical"], status_icon_report["statuses"]
        ),
        flush=True,
    )
    print(
        "Archetype plurals: {} canonical definitions complete; {} multipart or "
        "nested objects excluded.".format(
            plural_report["canonical_archetypes"], plural_report["excluded_objects"]
        ),
        flush=True,
    )
    core_audit = audit_project(ROOT, schema_root=ROOT)
    if core_audit["invalid_files"]:
        raise ValueError(
            "lossless content core rejected authored sources: {}".format(
                json.dumps(core_audit["invalid_files"], sort_keys=True)
            )
        )
    print(
        "Lossless content core: {} archetypes and {} maps are valid "
        "(diagnostics: {}).".format(
            core_audit["archetypes"],
            core_audit["maps"],
            json.dumps(core_audit["diagnostics"], sort_keys=True),
        ),
        flush=True,
    )
    exit_report = validate_exits(ROOT)
    if not exit_report["ok"]:
        raise ValueError(
            "authored exit validation rejected the corpus: {}".format(
                json.dumps(exit_report["diagnostics"], sort_keys=True)
            )
        )
    print(
        "Authored exits: {} findings across {} parsed maps.".format(
            len(exit_report["diagnostics"]),
            exit_report["scan"]["parsed_maps"],
        ),
        flush=True,
    )
    floor_report = validate_floors(ROOT)
    if not floor_report["ok"]:
        raise ValueError(
            "authored floor validation rejected the corpus: {}".format(
                json.dumps(floor_report["diagnostics"], sort_keys=True)
            )
        )
    print(
        "Authored floors: nothing stands below a raised floor in {} maps.".format(
            floor_report["scan"]["maps"]
        ),
        flush=True,
    )
    creatures_report = validate_creatures(ROOT)
    if not creatures_report["ok"]:
        raise ValueError(
            "a list of creatures does not fit the figure files, the 3D models or the art: {}".format(
                json.dumps(creatures_report["diagnostics"], sort_keys=True)
            )
        )
    print(
        "Creatures: {figures} can be drawn as figures, {models} as 3D models.".format(**creatures_report["scan"]),
        flush=True,
    )
    figures_report = validate_figures(ROOT)
    if not figures_report["ok"]:
        raise ValueError(
            "the pictures of people or creatures do not fit their figure files: {}".format(
                json.dumps(figures_report["diagnostics"], sort_keys=True)
            )
        )
    print(
        "Figures: {pictures} pictures of {bodies} bodies fit their figure files.".format(
            **figures_report["scan"]
        ),
        flush=True,
    )
    looks_report = validate_looks(ROOT)
    if not looks_report["ok"]:
        raise ValueError(
            "the looks of items or people do not fit the figure files and the items: {}".format(
                json.dumps(looks_report["diagnostics"], sort_keys=True)
            )
        )
    print(
        "Looks: {items} items that can be worn have a look; {outfits} outfits.".format(
            **looks_report["scan"]
        ),
        flush=True,
    )
    dyes_report = validate_dyes(ROOT)
    if not dyes_report["ok"]:
        raise ValueError(
            "items that somebody has dyed would change, new lines are missing"
            " (python3 tools/validate_dyes.py --add), or an item for dyeing has no picture"
            " (docs/ITEM_PICTURES.md): {}".format(
                json.dumps(dyes_report["diagnostics"], sort_keys=True)
            )
        )
    print(
        "Dyes: {can_be_dyed} items take one of {dyes} dyes; the areas of {pictures} pictures "
        "are as before. {others} items have another picture than before.".format(
            others=len(dyes_report["items_with_another_picture"]), **dyes_report["scan"]
        ),
        flush=True,
    )
    bodies_report = validate_bodies(ROOT)
    if not bodies_report["ok"]:
        raise ValueError(
            "figures/bodies.json does not fit the figure files: {}".format(
                json.dumps(bodies_report["diagnostics"], sort_keys=True)
            )
        )
    print("Bodies: {poses} poses of {bodies} bodies can be drawn.".format(**bodies_report["scan"]), flush=True)
    people_report = validate_people(ROOT)
    if not people_report["ok"]:
        raise ValueError(
            "figures/people.json does not fit the figure files or the colours: {}".format(
                json.dumps(people_report["diagnostics"], sort_keys=True)
            )
        )
    print("People of the world: {people} children and teens and {adults} adults can be drawn.".format(**people_report["scan"]), flush=True)
    choices_report = validate_choices(ROOT)
    if not choices_report["ok"]:
        raise ValueError(
            "what players can choose does not fit the figure files, characters would change, or new"
            " numbers are missing (python3 tools/validate_choices.py --add): {}".format(
                json.dumps(choices_report["diagnostics"], sort_keys=True)
            )
        )
    print(
        "Choices: {values} values for looks keep their numbers; {offers} of {peoples} peoples "
        "can choose.".format(**choices_report["scan"]),
        flush=True,
    )
    models_report = validate_models(ROOT)
    if not models_report["ok"]:
        raise ValueError(
            "the 3D models or their table do not fit: {}".format(
                json.dumps(models_report["diagnostics"], sort_keys=True)
            )
        )
    print(
        "3D models: {models} models are whole, and {pictures} pictures have a line in their table.".format(
            **models_report["scan"]
        ),
        flush=True,
    )
    kinds_report = validate_wall_kinds(ROOT)
    if not kinds_report["ok"]:
        raise ValueError(
            "the tables or files in materials/ do not fit the art and the maps: {}".format(
                json.dumps(kinds_report["diagnostics"], sort_keys=True)
            )
        )
    print(
        "Wall kinds: {families} families name {names} pictures; {shapes} pieces on maps "
        "have a shape and {pictures} stay pictures. {floors} floors have a kind of ground; "
        "{thing_floors} floors get plants, leaves, stones or a bare field.".format(
            **kinds_report["scan"]
        ),
        flush=True,
    )
    tiling_report = validate_tiling(ROOT, fast=True)
    if not tiling_report["ok"]:
        raise ValueError(
            "authored tiling validation rejected the corpus: {}".format(
                json.dumps(
                    {
                        "diagnostics": len(tiling_report["diagnostics"]),
                        "scan": tiling_report["scan"],
                    },
                    sort_keys=True,
                )
            )
        )
    print(
        "Authored tiling: {} filename-redundant horizontal records remain; "
        "{} vertical matches remain deferred.".format(
            tiling_report["scan"]["redundant_horizontal"],
            tiling_report["scan"]["deferred_vertical_matches"],
        ),
        flush=True,
    )
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "world_content_audit.py"),
            "lights",
            "--check",
        ],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.content_schema",
            "check",
            "--root",
            str(ROOT),
        ],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.content_catalog",
            "validate",
            "--root",
            str(ROOT),
        ],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.content_contracts",
            "validate",
            "--root",
            str(ROOT),
        ],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.syntax_evaluation",
            "--root",
            str(ROOT),
        ],
        cwd=ROOT,
        check=True,
    )

    with tempfile.TemporaryDirectory(prefix="atrinik-content-validation-") as temporary:
        output = Path(temporary) / "runtime"
        subprocess.run(
            [sys.executable, str(ROOT / "tools" / "build_runtime.py"), "--output", str(output)],
            check=True,
        )
        manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
        if manifest["schema_version"] != 1 or not manifest["files"]:
            raise ValueError("runtime manifest is incomplete")
        paths = [entry["path"] for entry in manifest["files"]]
        if paths != sorted(paths) or len(paths) != len(set(paths)):
            raise ValueError("runtime manifest paths are not canonical and unique")
        authored_plurals = []
        for path in sorted((ROOT / "arch").rglob("*.arc")):
            with path.open("rb") as source:
                authored_plurals.extend(
                    line.rstrip(b"\r\n")
                    for line in source
                    if line.startswith(b"name_pl ")
                )
        runtime_plurals = [
            line.rstrip(b"\r\n")
            for line in (output / "lib" / "archetypes").read_bytes().splitlines()
            if line.startswith(b"name_pl ")
        ]
        if runtime_plurals != authored_plurals:
            raise ValueError("runtime collection did not preserve authored name_pl lines")

        classic_output = Path(temporary) / "classic-runtime"
        source_commit = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        build_runtime(
            ROOT,
            classic_output,
            source_commit,
            target="classic",
        )
        classic_manifest = json.loads(
            (classic_output / "manifest.json").read_text(encoding="utf-8")
        )
        if (
            classic_manifest["schema_version"] != 2
            or classic_manifest["target"] != "classic"
            or classic_manifest["source"]
            != {
                "repository": "atrinik/content",
                "branch": "main",
                "commit": source_commit,
            }
            or classic_manifest["content_format"] != "classic-ads-v1"
            or classic_manifest["replacement_ready"] is not False
            or classic_manifest["replacement_toolkit_package"] is not False
            or not classic_manifest["license_files"]
        ):
            raise ValueError("classic runtime target metadata is invalid")

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "arch" / "license_check.py"),
            "--directory",
            str(ROOT / "arch"),
            "--text-only",
        ],
        check=True,
    )
    validate_m1_foundations(ROOT, ROOT / "provenance" / "m1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
