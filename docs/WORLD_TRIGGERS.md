# Triggers in the converted world

Some of Classic's scripts only say: when this happens, and if that is so, do these things. In
the converted world they are data. This page says how that data works, for the server that
plays it. [Dialogue and quests](WORLD_DIALOGUE.md) describes the conditions and effects,
which are the same here, and [World conversion](WORLD_CONVERSION.md) the converter.

The first triggers are those of the Deserted Island, where new players begin. Everything
else that is still a script is listed, see [What is left](#what-is-left).

To read a trigger, or all that belong to a quest:

```sh
python3 -m tools.world_conversion --output build/world
python3 -m tools.world_conversion.show build/world deserted_island
```

## A trigger

A thing that starts a trigger has an event with `event.does`, the name of a definition of
the type `trigger`. `event.script` is gone then.

| Field | Meaning |
|---|---|
| `when` | What starts it, see below |
| `item` | For `use_item`: the item. Every item of this definition does this, also one that a character gives. So the server can go by the definition, and does not need the event inside the item |
| `stays_for_others` | For `pick_up`: taking it leaves it there for everybody else, see below |
| `cases` | **The first one whose `if` holds counts**, and one without `if` always holds. If none holds, nothing happens |
| `cases.steps` | What it does, in this order: `tell`, a line for the message window, or `do`, an effect |
| `cases.prevents` | What usually happens does not: the item is not used in its usual way, or not picked up |

| `when` | Starts when |
|---|---|
| `reach` | A player enters the tile of the thing. Not when they stand there already, and not when they only turn |
| `use_item` | A player uses the item, by itself or on something |
| `pick_up` | A player is about to pick up the thing where it lies in the world. The cases are looked at before anything moves. What the player then has is an ordinary item: the event stays behind, so taking it out of a bag or picking it up again after dropping it starts nothing |

Only players start triggers. As in a talk, **all conditions are looked at first**, with the
world as it was, and then the steps are done.

There is no window. So a `give` shows nothing by itself; the line that follows tells it. An
effect that needs a speaker or a window is not possible in a trigger: the converter refuses
`say_aloud`, `cast`, `open_trade` and the like.

## Only in triggers

| Condition | Holds if |
|---|---|
| `faces` | The player looks in this `direction` after the step. In Classic's directions, west is towards a lower x |
| `used_on` | The item is used on a thing with this `layer` and name (`named`), at most so many `tiles` away, also diagonally, but not on the player's own tile. **Used by itself**, it holds if there is such a thing within that distance |

| Effect | Does |
|---|---|
| `change_item` | Gives the thing that is picked up these `fields`, before the player has it |

A name in `used_on` is that of a thing in the world, `clean water` for example, and must be
the same to the letter. The layers are `sys`, `floor`, `mask`, `item`, `item2`, `wall`,
`living` and `effect`, as in the maps.

## What stays for others

In Classic the mushrooms in the cave come back when the map resets. The new server has no
reset, and a quest must not depend on who was there first. So `stays_for_others` means that
each player finds the things for themselves:

- The server counts for each player and each pile how many they have taken. Taking 3 of 10
  leaves 7 for this player and 10 for everybody else. At 0 the pile is gone for them.
- **It has to come back.** The mushrooms vanish when they are dropped, so somebody can lose
  what they took. If the piles stayed empty for good, the quest could no longer be done. The
  piles must be full again when the player enters the plane again, also after logging in.
  The conditions already refuse whoever has enough.

This is a deliberate difference from Classic, where all share the same piles until the reset.

## What players must not learn

As in [talks](WORLD_DIALOGUE.md#what-players-must-not-learn), only what was reached may be
sent: the text and `color` of a `tell`, the text, `help` and `seconds` of a `hint`, and the
looks and `count` of an item that was given. **Never sent**: the name of a trigger,
`event.does`, `cases` with their conditions, what a trigger would do, and where the places
are that start one by `reach`. Those are invisible in Classic as well.

## Changed on purpose

`tools/world_conversion/changes.json` lists the few texts and places, in interface files and maps, in which the new world
differs from Classic on purpose, with the reason. The Classic files stay as they are. The
converter reads them with these changes, and so does the comparison, so that everything
else is still compared. `changed_on_purpose` in the report repeats the list.

Now it holds two things. The boat from the Deserted Island goes straight to Brynknot,
because Incuna comes later. Until then nobody and no sign on the ship in Brynknot offers the
way back to Incuna. And Teldach in the Wizards' Tower answers two more questions, about the ears of the
thelra and what else they can look like, because only the new world has their [new bodies](FIGURES.md).
He has one himself there, see [Looks of their own](WORLD_LOOKS.md#people-with-looks-of-their-own).

## What is left

`scripts` in `report.json` lists every script that is still in the world, with all its places
and what it waits for. Nothing is dropped silently.

| `waits_for` | Meaning |
|---|---|
| `step 4: data` | It can be a trigger or another definition |
| `step 4: Starlark` | It has a rhythm or a state of its own. See [decision 0008](https://github.com/atrinik/server/blob/main/decisions/0008-starlark-scripts.md) of the server |
| `step 4: a part of the server` | Banks, the post, auctions, houses, guilds and the like |
| `nothing, it can be dropped` | It has no use in the new world |
| `nobody has decided this yet` | New since the list was written |

`tools/world_conversion/triggers.json` holds the triggers and says what each other script
waits for. A name that ends in `/` stands for a folder.

What Classic does not have is in `newcomers.json` instead, and is compared with nothing: so far
the line at the [barber's mirror](WORLD_LOOKS.md#the-barber-of-brynknot).

To turn a script into a trigger, write it in `triggers.json`. The converter checks that every quest, item
and help page exists, and that the trigger fits every place where the script was.

## How it is checked

`tools/world_conversion/play.py` runs each trigger beside Classic's own Python script, with
Classic's own `QuestManager.py`. It goes through every state of the quest parts that the
trigger names, with none, some, enough and too many of the items, all directions, and the
things of `used_on` at every distance that matters, with a wrong name and in a wrong layer.
Both sides must tell, give, take, change, prevent and save the same. If a script calls or
changes anything else, the comparison stops. Only sounds, the journal and statistics are
passed over. Every case must come up at least once.

Empty lines around a text, which Classic uses for spacing, are not compared.
