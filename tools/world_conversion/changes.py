"""What the new world says otherwise than Classic, on purpose: see `changes.json`."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
from typing import Mapping, Sequence

from . import ConversionError


CHANGES_FILE = Path(__file__).with_name("changes.json")


@lru_cache(maxsize=1)
def changes() -> Sequence[Mapping[str, str]]:
    return json.loads(CHANGES_FILE.read_text(encoding="utf-8"))


def changed(text: bytes, file: str) -> bytes:
    """Return a map or interface file with the changes for the new world."""

    for change in changes():
        if change["file"] == file:
            old, new = (change[key].encode() for key in ("old", "new"))
            # Findings name lines, so they must stay where they are.
            if text.count(old) != 1 or old.count(b"\n") != new.count(b"\n"):
                raise ConversionError(f"{CHANGES_FILE.name}: not once in {file}: {old!r}")
            text = text.replace(old, new)
    return text
