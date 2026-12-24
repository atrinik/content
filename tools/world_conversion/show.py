"""Print the talks and quests of a converted world for a person to read.

    python3 -m tools.world_conversion.show build/world-conversion melanye
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Iterator, Mapping, Optional, Sequence

from .dialogue import CHECKS, EFFECTS


Fields = Mapping[str, Any]


def _load(root: Path, kind: str) -> dict[str, Fields]:
    found = {}
    for path in sorted((root / "world/defs" / kind).glob("*.jsonc")):
        item = json.loads(path.read_text(encoding="utf-8"))
        found[item["id"]] = item["fields"]
    return found


def _words(item: Fields, names: Sequence[str]) -> str:
    """Write the settings of a condition or effect, without the quest it repeats."""

    found = []
    for name in names:
        value = item.get(name)
        if name == "quest" and "part" in item or value is None or name == "text":
            continue
        if isinstance(value, (dict, list)):
            value = json.dumps(value, ensure_ascii=False)
        elif isinstance(value, str) and " " in value:
            value = f'"{value}"'
        found.append(str(value) if name in ("quest", "part", "item", "spell") else f"{name} {value}")
    return " ".join(found)


def _conditions(item: Fields) -> str:
    return " and ".join(
        ("not " if one.get("not") else "")
        + f"{one['check']} {_words(one, CHECKS[one['check']])}".strip()
        for one in item["if"]
    )


def _steps(steps: Sequence[Fields], indent: str) -> Iterator[str]:
    for step in steps:
        color = f" ({step['color']})" if "color" in step else ""
        text = f" “{step['text']}”" if "text" in step else ""
        if "say" in step:
            yield f"{indent}“{step['say']}”{color}"
        elif "say_one_of" in step:
            yield f"{indent}one of:"
            yield from (f"{indent}  “{one}”" for one in step["say_one_of"])
        elif "tell" in step:
            yield f"{indent}in the message window: “{step['tell']}”{color}"
        elif "answer" in step:
            where = step.get("leads_to", "the talk ends")
            other = f" of {step['with']}" if "with" in step else ""
            yield f"{indent}> {step['answer']}  -> {where}{other}"
        elif "show" in step:
            yield f"{indent}shows {step['show']}{text}"
        elif "service" in step:
            yield f"{indent}the {step['service']} of the service"
        elif "go_on_with" in step:
            yield f"{indent}goes on with {step['go_on_with']}"
        elif "choose" in step:
            for number, case in enumerate(step["choose"]):
                when = f"if {_conditions(case)}" if "if" in case else ""
                yield f"{indent}{'otherwise ' if number else ''}{when}".rstrip() + ":"
                yield from _steps(case["steps"], indent + "  ")
        else:
            words = _words(step, EFFECTS[step["do"]])
            yield f"{indent}* {step['do']} {words}".rstrip() + text


def talk(name: str, item: Fields) -> Iterator[str]:
    yield f"Talk {name}"
    if "quest" in item:
        yield f"  for the quest {item['quest']}"
    yield "  The first of these that holds:"
    for number, opening in enumerate(item["openings"], 1):
        when = _conditions(opening) if "if" in opening else "in any other case"
        what = opening.get("talk", "(says nothing)")
        service = f", with the service {opening['service']}" if "service" in opening else ""
        yield f"  {number}. {what}{service}: {when}"
    before = None
    for topic in item["topics"]:
        if topic["talk"] != before:
            before = topic["talk"]
            yield f"\n  == {before} =="
        notes = []
        if "typed" in topic:
            notes.append("for typed words: " + ", ".join(topic["typed"]))
        if topic.get("is_part"):
            notes.append("part of other topics")
        if topic.get("is_incomplete"):
            notes.append("INCOMPLETE, the server must not play it")
        if "title" in topic:
            notes.append(f"titled “{topic['title']}”")
        yield f"  [{topic['id']}]" + "".join(f" ({note})" for note in notes)
        yield from _steps(topic["steps"], "      ")


def quest(name: str, item: Fields) -> Iterator[str]:
    yield f"Quest {name}: {item['name']}"
    if item.get("can_be_repeated"):
        yield f"  again after {item['repeat_after_seconds']} seconds"
    for part in item["parts"]:
        inside = f" (inside {part['inside']})" if "inside" in part else ""
        yield f"  Part {part['id']}: {part['name']}{inside}"
        yield f"      “{part['text']}”"
        needs = part.get("needs_item")
        if needs:
            named = f" named “{needs['named']}”" if "named" in needs else ""
            kept = ", which the player keeps" if needs.get("is_kept") else ""
            yield f"      needs {needs['count']} {needs['item']}{named}{kept}"
        if "needs_kills" in part:
            yield f"      needs {part['needs_kills']} kills"


def find(root: Path, wanted: str) -> list[str]:
    """Return the talks and quests with this word in their name, and what belongs to them."""

    talks, quests = _load(root, "dialogue"), _load(root, "quest")
    word = wanted.lower().replace(" ", "_")
    shown = [name for name in talks if word in name]
    about = {talks[name]["quest"] for name in shown if "quest" in talks[name]}
    about |= {name for name in quests if word in name}
    lines: list[str] = []
    for name in sorted(about):
        lines += [*quest(name, quests[name]), ""]
    for name in shown:
        lines += [*talk(name, talks[name]), ""]
    return lines


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m tools.world_conversion.show")
    parser.add_argument("conversion", type=Path, help="the output of a conversion")
    parser.add_argument("name", help="a part of the name of a speaker or quest")
    arguments = parser.parse_args(argv)
    lines = find(arguments.conversion, arguments.name)
    if not lines:
        print(f"no talk or quest with {arguments.name}", file=sys.stderr)
        return 1
    print("\n".join(lines).rstrip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
