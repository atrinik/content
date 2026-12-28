"""What players can choose for the look of a character.

The world gets `figures/choices.json` as one definition, and with it the people of each
look that a new character can have. `docs/WORLD_LOOKS.md` explains it, and
`docs/FIGURES.md` the file.
"""

from __future__ import annotations

from typing import Any, Mapping

from . import ConversionError
from .source import Thing, Values


FILE = "figures/choices.json"
LOOK_CHOICES = "look_choices"
PLAYER = 1


def player_looks(values: Values) -> dict[str, dict[str, str]]:
    """Return the fields of every look that a new character can have, by its name."""

    found = {name: values.fields(Thing(name, (), None, ())) for name in values.prototypes}
    return {name: fields for name, fields in found.items() if fields.get("type") == str(PLAYER)}


def fields_of(choices: Mapping[str, Any], values: Values) -> dict[str, Any]:
    """Return the fields of the definition."""

    peoples = {people["race"]: people["number"] for people in choices["peoples"]}
    looks = []
    for name, fields in sorted(player_looks(values).items()):
        race = fields.get("race", "")
        if race not in peoples:
            raise ConversionError(f"{name}: {FILE} has no people for the race {race!r}")
        looks.append({"look": name.lower(), "people": peoples[race]})
    # Clients read the descriptions in the file itself. The server has no use for them.
    shown = [{key: value for key, value in people.items() if key != "description"} for people in choices["peoples"]]
    return {"options": choices["options"], "peoples": shown, "looks": looks}


def schema() -> dict[str, Any]:
    """Return the field types that go with `fields_of`."""

    def every(kind: Mapping[str, Any]) -> dict[str, Any]:
        return {**kind, "required": True}

    def rows(fields: Mapping[str, Any]) -> dict[str, Any]:
        return every({"type": "list", "items": {"type": "object", "fields": fields}})

    text, number = every({"type": "string"}), every({"type": "integer"})
    numbers = every({"type": "list", "items": {"type": "integer"}})
    named = {"number": number, "name": text}
    return {
        "options": rows(
            {
                **named,
                "kind": text,
                "free_colours": {"type": "boolean"},
                "coloured_by": {"type": "integer"},
                "also_coloured_by": {"type": "list", "items": {"type": "integer"}},
                "follows": {"type": "integer"},
                "usual": {"type": "integer"},
                "layers": {
                    "type": "list",
                    "items": {"type": "object", "fields": {"ending": text, "coloured_by": number}},
                },
                "values": rows(
                    {
                        **named,
                        "colour": {"type": "string"},
                        "shape": {"type": "string"},
                        "areas": {"type": "integer"},
                    }
                ),
            }
        ),
        "peoples": rows(
            {
                **named,
                "race": text,
                "bodies": rows(
                    {"body": number, "figure": text, "own": rows({"option": number, "shape": text})}
                ),
                "animations": rows({"animation": text, "body": number}),
                "offers": rows({"option": number, "values": numbers}),
            }
        ),
        "looks": rows({"look": every({"type": "reference", "target": "proto"}), "people": number}),
    }
