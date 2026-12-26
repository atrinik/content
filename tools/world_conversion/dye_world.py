"""Write a small world to try dyes in, which nobody can reach from the real one.

    python3 -m tools.world_conversion.dye_world --output build/dyes --tilewright PATH

It has every real definition, a meadow around the place where the server lets players
start, a dyer, and whatever dyeing needs. `docs/WORLD_DYES.md` says what lies where.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

from .dyes import Dyes, pot_of, refuse_special_pots
from .interfaces import simple_speaker, speaker_id
from .names import names
from .newcomers import dyer_offers
from .small_world import ROOM, fill_room, placed, room, run
from .source import ClassicMap, Source, Thing, load
from .world import CHUNK, Builder, World


# Tile 24,1632 to 47,1655 of the overworld. Players start at 36,1651, which is 12,19 here.
MAP, SIZE, LEFT, TOP = "shattered_islands/world_1_68", 24, 24, 1632
GROUND, KETTLE = "grassd_1", "cauldron"
DYER, SCRIPT = "dyer", "/interfaces/tests/dyer.xml"
WORDS = "Pick what grows here and I make a dye of it. I also have finished ones."
KNOWN = {"identified": "1"}
# Cloth, leather, wood and painted metal, metal alone, and what shows nothing.
CLOTHES = (
    ("cloak", KNOWN),
    ("cloak", {**KNOWN, "nrof": "3"}),  # Dyeing one of them splits the stack.
    ("cloak", {}),  # Not identified.
    ("robe", KNOWN),
    ("leather_armour", KNOWN),
    ("splint_mail", KNOWN),  # Its two pieces share a colour that takes dye.
    ("pants_brown", KNOWN),
    ("high_boots", KNOWN),
    ("hat_blue", KNOWN),
    ("gauntlets_leather", KNOWN),
    ("shield", KNOWN),
    ("bow", KNOWN),
    ("axe_battle", KNOWN),
    ("gauntlets_plate", KNOWN),
    ("ring_generic", KNOWN),
)
EACH = 9  # Places with one of each thing to gather.


def _source(root: Path) -> Source:
    speaker = speaker_id(SCRIPT, None)
    assert speaker
    event = Thing("event_obj", (("sub_type", "6"), ("race", SCRIPT)), None, ())
    own = ("name", "Dyer"), ("level", "10"), ("type", "83")
    dyer = Thing("woman_old", own, None, (event,))
    things = [placed(GROUND, x, y) for y in range(SIZE) for x in range(SIZE)]
    things += [
        placed("spawn_point", 12, 14, dyer),
        placed(KETTLE, 14, 14),
        placed("silvercoin", 13, 18, nrof="50"),
        *(
            placed(name, 5 + index, 21, **fields)
            for index, (name, fields) in enumerate(CLOTHES)
        ),
    ]
    header = {
        "name": "Dyes", "width": str(SIZE), "height": str(SIZE), "difficulty": "1", "region": "brynknot"
    }
    maps = {
        MAP: ClassicMap(MAP, header, None, tuple(things)),
        ROOM: room(GROUND),
    }
    source = load(root, names().material_words(), maps)
    # Nobody of the real world is here, so nobody else talks and there are no quests.
    talk = simple_speaker(speaker, "a test", "Merchant.Seller", words=WORDS)
    return source._replace(speakers={speaker: talk}, quests={})


def build(root: Path) -> World:
    """Return the small world."""

    builder = Builder(_source(root))
    builder.looks.is_whole_world = False
    world = builder.build()
    documents = dict(world.documents)
    dyes = builder.looks.dyes
    documents[f"defs/trade/{DYER}.jsonc"]["fields"]["offers"] = dyer_offers(dyes)
    (talk,) = (item for path, item in documents.items() if path.startswith("defs/dialogue/"))
    talk["fields"]["topics"][0]["steps"].append({"do": "open_trade"})
    # The special pots lie here only so that they can be tried.
    chest = {"proto": "chest", "inventory": [{"proto": pot_of("madder")}]}
    for (x, y), thing in [*_loose(dyes), ((10, 14), chest)]:
        x, y = LEFT + x, TOP + y
        path = f"planes/overworld/layers/0/{x // CHUNK}_{y // CHUNK}.jsonc"
        documents[path]["objects"].append({"at": [x % CHUNK, y % CHUNK], **thing})
    fill_room(documents)
    refuse_special_pots(documents, dyes.special)
    return world._replace(documents=documents)


def _loose(dyes: Dyes) -> Iterator[tuple[tuple[int, int], dict[str, Any]]]:
    for row, name in enumerate(dyes.table["ingredients"]):
        for index in range(EACH):
            yield (index, 1 + 2 * row), {"proto": name}
            yield (SIZE - 1 - index, 1 + 2 * row), {"proto": name}
    for index, dye in enumerate(dyes.special):
        yield (8 + index, 17), {"proto": pot_of(dye)}


if __name__ == "__main__":
    raise SystemExit(run("dye_world", build))
