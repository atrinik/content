"""What the new world says otherwise than Classic, on purpose: see `changes.json`."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path, PurePosixPath
from typing import Mapping, Sequence

from . import ConversionError


CHANGES_FILE = Path(__file__).with_name("changes.json")


@lru_cache(maxsize=1)
def changes() -> Sequence[Mapping[str, str]]:
    found = json.loads(CHANGES_FILE.read_text(encoding="utf-8"))
    for change in found:
        path = PurePosixPath(change["file"])
        if path.parts[0] != "maps" or path.suffix not in ("", ".xml"):
            raise ConversionError(f"{CHANGES_FILE.name}: neither a map nor a talk: {path}")
    return found


def changed(text: bytes, file: str) -> bytes:
    """Return a map or interface file with the changes for the new world."""

    for change in changes():
        if change["file"] == file:
            old, new = (change[key].encode() for key in ("old", "new"))
            if text.count(old) != 1:
                raise ConversionError(f"{CHANGES_FILE.name}: not once in {file}: {old!r}")
            # Findings name lines of talks, so those must stay where they are. Lines of maps are only in errors.
            if file.endswith(".xml") and old.count(b"\n") != new.count(b"\n"):
                raise ConversionError(f"{CHANGES_FILE.name}: other lines in {file}: {old!r}")
            text = text.replace(old, new)
    return text
