"""Print the talks, quests, trades and triggers of a converted world for a person to read.

    python3 -m tools.world_conversion.show build/world-conversion melanye
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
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
        is_clear = name in ("quest", "part", "item", "spell", "gender")
        found.append(str(value) if is_clear else f"{name} {value}")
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
        if "said_when" in topic:
            only = f", only for {topic['offer']}" if "offer" in topic else ""
            notes.append(f"said when: {topic['said_when']}{only}")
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


def trigger(name: str, item: Fields) -> Iterator[str]:
    what = f" {item['item']}" if "item" in item else ""
    stays = ", and it stays for others" if item.get("stays_for_others") else ""
    yield f"Trigger {name}"
    yield f"  When a player does this: {item['when']}{what}{stays}"
    for number, case in enumerate(item["cases"], 1):
        when = f"if {_conditions(case)}" if "if" in case else "in any other case"
        instead = ", instead of what usually happens" if case.get("prevents") else ""
        yield f"  {number}. {when}{instead}:"
        yield from _steps(case["steps"], "      ")


def _is_about(item: Fields, quests: set[str]) -> bool:
    steps = [one for case in item["cases"] for one in (*case.get("if", ()), *case["steps"])]
    return any(one.get("quest") in quests for one in steps)


def _stock(item: Fields) -> str:
    if "stock" in item:
        return f", {item['stock']} in stock"
    if "stock_least" in item:
        return f", {item['stock_least']} to {item['stock_most']} in stock"
    return ", only what was made" if item.get("is_what_was_made") else ""


def _definition(root: Path, name: str) -> Fields:
    path = root / f"world/defs/proto/{name}.jsonc"
    own = json.loads(path.read_text(encoding="utf-8"))["fields"]
    return {**_definition(root, own["base"]), **own} if "base" in own else own


def _offer(root: Path, offer: Fields) -> Iterator[str]:
    service = offer.get("service")
    if service:
        name = service["name"]
    else:
        item = offer.get("item", offer.get("spell"))
        own = {**_definition(root, item), **offer.get("fields", {})}
        name = f"{own.get('name', offer['id'])} {own.get('title', '')}".rstrip()
        level = f", level {own['level']}" if "level" in own else ""
        name = f"{name}{level}" + (" (a spell)" if "spell" in offer else "")
    price = f"{offer['price']:,} copper" if offer["price"] else "nothing"
    if "price_per_player_level" in offer:
        price += f" and {offer['price_per_player_level']} for each level of the player"
    if "free_up_to_player_level" in offer:
        price += f", free up to level {offer['free_up_to_player_level']}"
    costs = "".join(f" and {one['count']} {one['item']}" for one in offer.get("costs", ()))
    when = f", if {_conditions(offer)}" if "if" in offer else ""
    yield f"    [{offer['id']}] {name}: {price}{costs}{_stock(offer)}{when}"
    if service and "text" in service:
        yield f"        “{service['text']}”"


def trade(root: Path, name: str, item: Fields) -> Iterator[str]:
    yield f"Trade {name}"
    if "offers" in item:
        yield "  Offers:"
        for offer in item["offers"]:
            yield from _offer(root, offer)
    if "random_offers" in item:
        yield "  Random goods, for the price of what comes out:"
        for one in item["random_offers"]:
            plain = ", never special ones" if one.get("has_no_artifacts") else ""
            yield (
                f"    [{one['id']}] {one['times']} times from the list {one['list']},"
                f" level {one['level']}{plain}{_stock(one)}"
            )
    if "refills_every_seconds" in item:
        yield f"  New goods every {item['refills_every_seconds']} seconds"
    if "buys" in item:
        groups = ", ".join(item["buys"]["groups"])
        yield f"  Buys at {item['buys']['percent']} % of the value: {groups}"
    for one in item.get("buys_items", ()):
        yield f"  Buys {one['item']} for {one['price']:,} copper"


def _talks_of(root: Path, trades: Sequence[str]) -> set[str]:
    """Return the talks of those who have these trades."""

    if not trades:
        return set()
    event = re.compile(r'"event": \{[^{}]*"trade": "(?:%s)"[^{}]*\}' % "|".join(trades))
    found = set()
    for path in (root / "world/planes").glob("*/layers/*/*.jsonc"):
        for match in event.finditer(path.read_text(encoding="utf-8")):
            found.add(json.loads(match[0].partition(": ")[2])["dialogue"])
    return found


def find(root: Path, wanted: str) -> list[str]:
    """Return what has this word in its name, and what belongs to it."""

    talks, quests, trades = (_load(root, kind) for kind in ("dialogue", "quest", "trade"))
    word = wanted.lower().replace(" ", "_")
    traders = [name for name in trades if word in name]
    of_traders = _talks_of(root, traders)
    shown = [name for name in talks if word in name or name in of_traders]
    about = {talks[name]["quest"] for name in shown if "quest" in talks[name]}
    about |= {name for name in quests if word in name}
    lines: list[str] = []
    for name in traders:
        lines += [*trade(root, name, trades[name]), ""]
    for name in sorted(about):
        lines += [*quest(name, quests[name]), ""]
    for name in shown:
        lines += [*talk(name, talks[name]), ""]
    for name, item in _load(root, "trigger").items():
        if word in name or _is_about(item, about):
            lines += [*trigger(name, item), ""]
    return lines


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m tools.world_conversion.show")
    parser.add_argument("conversion", type=Path, help="the output of a conversion")
    parser.add_argument("name", help="a part of the name of a character, quest or trigger")
    arguments = parser.parse_args(argv)
    lines = find(arguments.conversion, arguments.name)
    if not lines:
        print(f"no talk, quest, trade or trigger with {arguments.name}", file=sys.stderr)
        return 1
    print("\n".join(lines).rstrip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
