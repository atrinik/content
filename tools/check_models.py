#!/usr/bin/env python3
"""Check the game's 3D models. Needs only Python 3.9 or newer, no packages and no network.

    python3 check_models.py FOLDER           check; ends with 0 only if everything is right
    python3 check_models.py FOLDER --write   write SHA256SUMS anew after the models were made again, then check

FOLDER holds models/, pictures/, CREDITS.md, models.tsv and SHA256SUMS. Checked is:
  1. the files: exactly those of SHA256SUMS, unchanged; no links
  2. each model: the layout and numbers of the format tilewright.model/1, and that its pictures are there
  3. each model names licence, author and source, and CREDITS.md says the same
  4. each picture is a PNG and holds nothing but the picture
  5. each line of models.tsv: the model exists, the dye has something to colour, turn and pose exist
"""
import csv
import hashlib
import re
import struct
import sys
from pathlib import Path

LICENCE, AUTHOR = "CC-BY-4.0", "Seraphina Studios"
PACKS = "|".join((
    "Fantasy Props MegaKit", "Medieval Village MegaKit", "Stylized Nature MegaKit",
    "Easy Enemy Pack", "Animated Monster Pack", "Ultimate Animated Animals",
))
# Models of other authors that are not in the public domain. Each has to be named with its address.
OTHERS = r"Living Snowman by Asgart \(CC BY 4\.0\), https://www\.fab\.com/listings/d7a25487-9c9c-4000-a730-ec15e3d725d3, changed"
# Creatures with the shape or the movements of a free person.
PEOPLE, MOVEMENTS = "Universal Base Characters", "Universal Animation Library"
SOURCE = re.compile(
    rf"(?:(?P<pack>{PACKS}) by Quaternius \(CC0\): (?P<parts>\w+(?: \+ \w+)*)|(?P<other>{OTHERS})"
    rf"|{PEOPLE} and {MOVEMENTS} by Quaternius \(CC0\), reshaped; (?P<ours>clothes(?: and (?:weapon|wings))?) own work"
    rf"|own work(?:; the bones and the movements (?P<moved>\w+(?:, \w+)* and \w+) after the {MOVEMENTS} by Quaternius \(CC0\))?)"
    r"(?P<wood>; wood from the photograph Planks 037 A by ambientCG \(CC0\), \S+)?"
    r"(?P<rock>; rock from the photograph Rock Face 03 by [^;]+ \(CC0\), \S+)?"
)
NAME = re.compile(rb"([a-z0-9_][a-z0-9_.-]{0,39})\0*")
PNG_PARTS = {"IHDR", "PLTE", "tRNS", "sRGB", "gAMA", "cHRM", "pHYs", "IDAT", "IEND"}
KEEPS_FACING = 4  # leaves keep their light when seen from behind


def padded(length):
    return (length + 3) // 4 * 4


def read_model(data):
    """Return what the other checks need, or raise ValueError."""
    if len(data) < 64 or data[:4] != b"TWMD":
        raise ValueError("not a model")
    version, kind, grid, length, points, corners, poses = struct.unpack_from("<HBBIIIH", data, 4)
    levels, surfaces, bones, movements, named = data[22:27]
    credit_lengths = data[27:30]
    if version != 1 or kind not in (0, 1) or not 8 <= grid <= 12:
        raise ValueError("unknown version, kind or grid")
    if not (1 <= levels <= 3 and 1 <= surfaces <= 16 and points and corners):
        raise ValueError("a count that is not allowed")
    if bool(kind) != bool(bones and movements and poses) or 0 in credit_lengths:
        raise ValueError("bones, movements or credits do not fit the kind")

    at = 64
    credits = []
    for size in credit_lengths:
        credits.append(data[at:at + size].decode("utf-8"))
        at += size
    at = padded(at) + 48 * bones
    movement_at = at
    at += 48 * (movements + named)
    surface_at = at
    at += 52 * surfaces
    level_at = at
    at += 4 * levels * (1 + surfaces) + 16 * poses * bones
    point_at = at
    at += (16 + 8 * bool(bones)) * points
    corner_at = at
    if not length == len(data) == at + padded(2 * corners):
        raise ValueError("wrong length")

    moves = {}
    for i in range(movements):
        name = NAME.fullmatch(data[movement_at + 48 * i:][:40])
        if not name:
            raise ValueError("a broken name of a movement")
        moves[name[1].decode()] = struct.unpack_from("<H", data, movement_at + 48 * i + 42)[0]
    if sum(moves.values()) != poses:
        raise ValueError("the poses of the movements do not add up")

    pictures, areas, keeps = set(), set(), 0
    for i in range(surfaces):
        record = data[surface_at + 52 * i:][:52]
        if any(record[:40]):
            name = NAME.fullmatch(record[:40])
            if not name:
                raise ValueError("a broken name of a picture")
            pictures.add(name[1].decode())
        if record[46] > 4 or record[47] > 5 or record[48] > 7 or not record[49] or 0 in record[43:46]:
            raise ValueError("a broken surface")
        areas.add(record[46])
        keeps += bool(record[48] & KEEPS_FACING)

    owner = [data[point_at + 16 * i + 11] for i in range(points)]
    index = struct.unpack_from(f"<{corners}H", data, corner_at)
    first_point = first_corner = 0
    for i in range(levels):
        count, *each = struct.unpack_from(f"<{1 + surfaces}I", data, level_at + 4 * i * (1 + surfaces))
        for surface, n in enumerate(each):
            part = index[first_corner:first_corner + n]
            if n % 3 or len(part) != n:
                raise ValueError("a broken level")
            if any(not first_point <= p < min(first_point + count, points) or owner[p] != surface for p in part):
                raise ValueError("a corner of another level or surface")
            first_corner += n
        first_point += count
    if (first_point, first_corner) != (points, corners):
        raise ValueError("the levels do not add up")
    return {"credits": credits, "pictures": pictures, "areas": areas - {0}, "moves": moves, "poses": poses, "keeps": keeps}


def credit_row(name, source):
    """The line that CREDITS.md must hold for this model."""
    photographs = [t for t, k in (("Planks 037 A", "wood"), ("Rock Face 03", "rock")) if source[k]]
    parts = (source["parts"] or "-").replace(" + ", ", ")
    pack = source["pack"] or (source["other"] or "own work").split(" by ")[0]
    if source["ours"]:
        # Only the fairy, who has wings beside her clothes, was made from the woman.
        body = "woman" if source["ours"].endswith("wings") else "man"
        pack, parts = f"{PEOPLE}, {MOVEMENTS}", f"The {body}, reshaped; {source['ours']} are ours"
    elif source["moved"]:
        pack, parts = MOVEMENTS, f"Bones, {source['moved']}; the rest is ours"
    return f"| {name} | {pack} | {parts} | {', '.join(photographs) or '-'} |"


def check_png(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    at, parts = 8, set()
    while at + 8 <= len(data):
        size, part = struct.unpack_from(">I4s", data, at)
        parts.add(part.decode("latin1"))
        at += 12 + size
    if at != len(data) or parts - PNG_PARTS:
        raise ValueError(f"more than a picture: {sorted(parts - PNG_PARTS)}")


def check_line(line, models):
    """One line of models.tsv."""
    if None in line or None in line.values():
        return "too many or too few columns"
    if line["model"] == "-":
        return None
    model = models.get(line["model"])
    if model is None:
        return "no such model"
    if line["dye"] != "-":
        if not re.fullmatch(r"\d+ \d+ \d+", line["dye"]) or max(map(int, line["dye"].split())) > 255:
            return "a dye is three numbers from 0 to 255"
        if not model["areas"]:
            return "this model has nothing to dye"
    if line["turn"] not in ("0", "90", "180", "270"):
        return "an unknown turn"
    if line["pose"] != "-" and not (re.fullmatch("[0-9]+", line["pose"]) and int(line["pose"]) < max(model["poses"], 1)):
        return "no such pose"
    return None


def main():
    if not 2 <= len(sys.argv) <= 3 or sys.argv[2:] not in ([], ["--write"]):
        sys.exit(__doc__)
    root, bad = Path(sys.argv[1]), []
    sums = root / "SHA256SUMS"
    links = [p for p in root.rglob("*") if p.is_symlink()]
    files = {p.relative_to(root).as_posix(): p for p in sorted(root.rglob("*")) if p.is_file() and not p.is_symlink()}
    shown = {n: p.read_bytes() for n, p in files.items() if n.startswith(("models/", "pictures/")) or n == "CREDITS.md"}
    have = {n: hashlib.sha256(d).hexdigest() for n, d in shown.items()}
    if sys.argv[2:]:
        sums.write_text("".join(f"{h}  {n}\n" for n, h in sorted(have.items())))
    bad += [f"{p.relative_to(root)}: a link" for p in links]
    want = {n: h for h, n in (line.split("  ", 1) for line in sums.read_text().splitlines())} if sums.is_file() else {}
    bad += [f"{n}: missing" for n in sorted(want.keys() - have.keys())]
    bad += [f"{n}: not in SHA256SUMS" for n in sorted(have.keys() - want.keys())]
    bad += [f"{n}: changed" for n in sorted(want.keys() & have.keys()) if want[n] != have[n]]

    models, credits = {}, shown.get("CREDITS.md", b"").decode("utf-8", "replace").splitlines()
    for n, data in shown.items():
        try:
            if n.startswith("models/") and n.endswith(".twmodel"):
                name = n[7:-8]
                model = models[name] = read_model(data)
                licence, author, text = model["credits"]
                source = SOURCE.fullmatch(text)
                if (licence, author) != (LICENCE, AUTHOR) or not source:
                    raise ValueError("licence, author or source is not as agreed")
                address = source["other"].split(", ")[1] if source["other"] else ""
                if credit_row(name, source) not in credits or not any(address in line for line in credits):
                    raise ValueError("CREDITS.md does not say the same")
                lost = [p for p in sorted(model["pictures"]) if f"pictures/{p}.png" not in shown]
                if lost:
                    raise ValueError(f"its picture is missing: {', '.join(lost)}")
            elif n.startswith("pictures/") and n.endswith(".png"):
                check_png(data)
            elif n != "CREDITS.md":
                raise ValueError("does not belong here")
        except (ValueError, struct.error, IndexError) as error:
            bad.append(f"{n}: {error}")
    if not models:
        bad.append("no models found")

    table = root / "models.tsv"
    lines = list(csv.DictReader(table.open(encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)) if table.is_file() else []
    if not lines:
        bad.append("models.tsv: missing or empty")
    for number, line in enumerate(lines, 2):
        error = check_line(line, models)
        if error:
            bad.append(f"models.tsv, line {number} ({line['picture']}): {error}")

    for line in bad:
        print("NO:", line)
    keeps = [m["keeps"] for m in models.values() if m["keeps"]]
    print(f"{len(models)} models, {len(shown)} files, {sum(map(len, shown.values())):,} bytes, {len(lines)} lines in the table")
    print(f"leaves that keep their light from behind: {sum(keeps)} surfaces in {len(keeps)} models")
    print(f"{len(bad)} faults" if bad else "all checks passed")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
