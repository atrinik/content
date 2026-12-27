# Dialogue and quests in the converted world

What people say, and the quests they give, are data in the converted world. This page says
how that data works, for the server that plays it and for the triggers and scripts that will
share its conditions and effects. [World conversion](WORLD_CONVERSION.md) explains the
converter, and [decision
0007](https://github.com/atrinik/server/blob/main/decisions/0007-play-one-area.md) of the
server why it is done.

To read a talk with its quest:

```sh
python3 -m tools.world_conversion --output build/world
python3 -m tools.world_conversion.show build/world melanye
```

## Dialogue

A character that talks has an event with `event.dialogue`, the name of a definition of the
type `dialogue`. The name is the path of the Classic file, with the character's name for a
quest file: `quests.melanye_lost_stick.melanye`. `event.option` can tell apart characters
who share a dialogue.

| Field | Meaning |
|---|---|
| `quest` | The quest this talk belongs to |
| `openings` | When the character says what. **The first one whose `if` holds counts**. Its `talk` names a set of topics. One without a `talk` means that the character says nothing |
| `openings.service` | A service that is not converted yet: `guard_who_stops` or `bounty_eraser` |
| `topics` | All texts, by `talk` and `id`. A conversation starts with the topic `hello` |

The opening is chosen again for every answer, as in Classic. So once a quest has begun, the
next answer can already come from another talk. If that talk has no such topic, nothing is
said and the talk ends.

A window opens only if there is something to read in it: a `say`, a `say_one_of` or a thing
that is shown. Otherwise the effects, such as an attack or a word said aloud, are all that
happens.

A topic:

| Field | Meaning |
|---|---|
| `steps` | What happens, in this order |
| `title`, `shows_player` | Another title for the window, or the player's own picture in it |
| `said_when`, `offer` | The server says this when something happens in the trade window. No answer leads to it. See [Trade](WORLD_TRADE.md) |
| `is_part` | Only other topics use it, by `go_on_with`. No answer may lead to it |
| `typed` | In Classic, typing something that begins with one of these words leads here |
| `is_incomplete` | Something in here is not converted, mostly because Python decides it. See below |

**Work out all steps before doing any.** First choose the cases and follow every
`go_on_with`, then act. If one of the topics reached is `is_incomplete`, the server must
refuse the whole answer: say nothing, change nothing. Another case of the same topic may be
complete and works as usual, so the topic itself has no mark then.

A step has exactly one of these:

| Step | Meaning |
|---|---|
| `say` | A paragraph, perhaps with a `color` |
| `say_one_of` | A paragraph, picked at random |
| `tell` | A line for the message window, after the talk was closed |
| `answer` | Something the player can say. `leads_to` names the topic that follows; without it, the talk ends. `with` names the dialogue of another character nearby who replies |
| `show` | An item to look at, with a `text` |
| `do` | An effect, see below |
| `choose` | Cases, each with `steps`. The first case whose `if` holds counts, and one without `if` always holds. If none holds, nothing happens |
| `service` | Here the service speaks: its `greeting` |
| `go_on_with` | Here come the steps of this other topic of the same talk |

Texts keep Classic's markup, such as `[b]`. The server fills in:

| In a text | Becomes |
|---|---|
| `{player}`, `{speaker}` | A name |
| `{mister_or_miss}`, `{sir_or_lady}` | A way to address the player |
| `{missing}` | How many items or kills the `part` named in this step still needs, as a word |
| `{item}` | The name of what is bought or sold, in topics with `said_when` |

## Quests

A definition of the type `quest` has a `name` and its `parts` in order. The names of quests
and parts are those that Classic saves, so the state of a player carries over.

| Field | Meaning |
|---|---|
| `can_be_repeated`, `repeat_after_seconds` | Whether and when it can begin again after its end |
| `parts.id`, `parts.name`, `parts.text` | The saved name, and what the journal shows |
| `parts.inside` | The part around this one |
| `parts.needs_item` | `count` of an `item`, which has to be `named` so. They are taken when the part ends, unless `is_kept`: then the player keeps them, and they are ordinary items from then on. They lose `is_quest_item` and `vanishes_when_dropped`, and one that binds itself to its owner does so now |
| `parts.needs_kills` | How many creatures that count for it have to be beaten |

A part without needs has all it needs from the start. A quest begins with its first part. It
ends when a part ends and no other is running, and as that part did: completed or failed.
Parts that never began do not matter.

**Beginning again.** Once a quest with `can_be_repeated` has ended and
`repeat_after_seconds` have passed since then, the server forgets the quest with all its
parts as soon as the player talks to someone whose dialogue has this `quest`. It does so
before it looks at the openings, so the talk starts over. Without that step,
`quest_completed` would hold forever. Classic also wants a free quest point: a player has a
few, each such quest costs one, and they come back over time. The definitions do not contain
that limit; whether it stays is for the server to decide.

**Where items count.** Anything the player has counts, wherever it is. In Classic, the needs
of a part look into containers, while `carries` and `take` see only what lies outside of
them.

## Conditions

An `if` is a list, and all of it must hold. `not` turns one around. "Or" is written as
several openings or cases with the same content.

**Every condition of a topic sees the world as it was before the topic did anything.** The
converter refuses a topic for which that would make a difference.

| `check` | Holds if |
|---|---|
| `quest_begun`, `quest_completed`, `quest_failed` | The `quest` is in this state. Begun includes the other two |
| `part_begun`, `part_completed`, `part_failed` | The `part` is in this state. Begun includes the other two |
| `part_has_all` | The player has all the items or kills it needs, **even if the part has not begun** |
| `part_misses` | Exactly `count` items or kills are missing |
| `carries` | The player carries an `item`, or something `named` so, or both in one |
| `knows_spell` | The player knows the `spell` |
| `has_region_map` | The player has the map of the `region` |
| `gender` | The player is `male` or `female` |
| `friend_of` | The `faction` counts the player as a friend |
| `speaker_fights_player`, `speaker_fights` | The character fights this player, or anyone |
| `speaker_fights_a` | The character fights someone of this `race` |
| `event_option` | The event that started the talk has this `event.option` |
| `has_offers` | The trade of the character has something for this player now |
| `speaker_uses_bow` | The character can use a bow |
| `can_choose_look` | There is something in the [list of looks](WORLD_LOOKS.md#what-players-can-choose) for the player's people. Classic has nothing like it |
| `has_chosen_look` | The player has chosen a look, when the character was made or later. Classic has nothing like it |

## Effects

| `do` | What it does |
|---|---|
| `start_part` | Begins the part. Nothing happens if it has begun before |
| `complete_part`, `fail_part` | Ends the part and takes its items. Nothing happens if it is not running |
| `give` | `count` of an `item`, with `fields` and contents (`holds`) of its own if it differs from its definition. The window shows it, with `text` or its name, unless it was closed |
| `take` | `count` of an `item`, perhaps `named`. If the player has none, **the topic must do nothing at all** |
| `teach` | The `spell` |
| `give_region_map` | The map of the `region` |
| `send_to` | Moves the player to `plane`, `layer`, `x`, `y`. With `sets_safe_place` they also return there after death |
| `cast` | The character casts the `spell` on the player |
| `attack_player` | The character attacks the player |
| `use_beacon` | Uses what holds the `beacon` of this name, for example a lever |
| `say_aloud` | The character says the `text` for all to hear |
| `say_aloud_one_of` | The same with one of the `texts`, picked at random |
| `hint` | Shows the `text` with a link to the page `help` for some `seconds` |
| `tell_weather` | The character speaks of the weather where they are, with the texts in `forecast`. First what there is: `now_rain`, `now_snow`, `now_storm` or `now_fog`. Then what comes within three game hours: `rain`, `snow`, `storm` or `fog`, or whether what there is ends by then (`ends`, `stays`). If there is none of it, `nothing`. The server chooses. Classic has nothing like it |
| `open_trade` | Opens the trade window of the character, beside the talk. See [Trade](WORLD_TRADE.md) |
| `close` | Closes the window. What follows still happens |

[Triggers](WORLD_TRIGGERS.md) and scripts use the same names for the same things. A name never changes its
meaning; something different gets a new name. `tools/world_conversion/dialogue.py` holds
both lists.

## What players must not learn

The definitions contain things that a player must not learn: answers that are hidden from
them and why, quests they have not begun, and what an answer will do. The rule goes by
field, so that the server does not have to judge a text:

- **May be sent**, once the server has worked through the topic: the text of `say`,
  `say_one_of`, `say_aloud_one_of` and `tell_weather` (only those picked), `tell`, `show`, `give`, `teach`,
  `say_aloud` and `hint` steps that were reached, their `color`, the looks and `count` of the item, the
  `help` and `seconds` of a hint, the text of `answer` steps that were reached, `title` and
  `shows_player`.
- **May be sent for parts that have begun**: the quest's `name`, and the `name`, `text` and
  needs of the part.
- **Never sent**: everything else. That is `if`, `typed`, `is_incomplete`, the names of
  talks and topics (also `leads_to`), openings and cases that did not count, and quests and
  parts that have not begun. Answers go out under a number, and the server accepts only a
  number that it has just offered.

A quest item in the world is found only by those who need it. Where one lies, the `quest`
object around it names the quest and part.

This keeps honest players from being spoiled, and stops others from skipping ahead. It is
not a secret: this repository is public.

## What is left

`talks` in `report.json` lists what is not converted or needs a look, with file, line, place
and reason:

| Kind | Meaning |
|---|---|
| `waits for step 4: a typed word` | Reached only by typing a word, not by an answer. The text is in the data |
| `waits for step 4: Python code` | Python decides something. The topic is `is_incomplete` |
| `waits for step 4: a service` | What guards say who stop a player for a bounty, and those who end it for money |
| `left out: the trade window asks it` | What a merchant says before a purchase, such as how many the player wants |
| `waits for a trigger: only a script can give it` | A part needs an item that no map, treasure list, talk or trigger gives |
| `waits for step 4: an apartment` | The program of Classic gives the player an apartment here |
| `broken: ...` | Something that is named does not exist: an item to give, a place, a topic and so on. If an effect cannot be written, the topic is `is_incomplete` |
| `left out: nothing uses it` | A key of Classic's client that a hint names |
| `a quest item from a talk can be lost` | A talk gives it only once, it is needed, it can be dropped, and no other talk gives or sells another |
| `silent` | The character says nothing at all in this state |
| `nobody can hear it` | No opening uses this state, or no character has this talk |

What the converter does not know at all stops it, as with everything else. So does a
condition or a quest that names a part or an item that does not exist, because it would then
mean something else.

## How it is checked

After every conversion, `tools/world_conversion/play.py` talks to everyone twice: once in
the scripts that Classic makes of the same files, with Classic's own `Interface.py` and
`QuestManager.py`, and once by the definitions as described here. It does so in thousands of
situations, with quests half done or to be repeated, items present or missing and answers in
different orders. Both sides must say, offer, give, take and save the same. It goes on until
every opening, topic and case has come up and every answer was clicked, or for 1,200
situations. What never came up is listed under `talks_compared` in the report, with the
answers at which Classic's own script stops with an error. It also makes sure that no text
is missing, that no topic is `is_incomplete` without a reason in the list, and that a reply
keeps to the server's 16 answers and 4 KiB of text.

Whoever trades is played once for each character, and sells everything once. [Trade and
services](WORLD_TRADE.md#how-it-is-checked) says more.

Three things cannot be compared this way: the two services that are left, topics that are
`is_incomplete`, and items inside containers.
