# World conversion

Atrinik's maps move once from Classic's files to a
[Tilewright](https://github.com/seraphinastudios/tilewright-world) world, which
the new server and the web client will use. This is step 1 of the
[server roadmap](https://github.com/atrinik/classic/issues/684).

`tools/world_conversion` does the conversion. Until the switch it can run at any
time, and work on today's maps goes on as before: the authored files stay the
source, and converted output is never committed. After the switch the converter
is removed, and nothing converts back.

## Run it

```sh
python3 -m tools.world_conversion --output build/world
```

This writes `build/world/world`, the world, and `build/world/report.json`, the
counts, everything to check by hand, and every setting that was left out. It then reads the world back and compares
it with the authored files: every object with its fields and elevation, every
definition, map setting, zone and map position, and where every portal leads. For
the fields it turns the new names and units back into Classic's. For the talks it has
the same conversations in Classic's own scripts and in the definitions, and buys what
merchants, smiths and temples offer. Any difference is
an error.

With `--tilewright PATH`, the Tilewright tool also checks the world and compiles it
into a pack. The `World conversion` CI job does this for every pull request, with
the Tilewright release pinned in `.github/workflows/check.yml`.

## Where things go

| Classic | Tilewright |
|---|---|
| Maps joined by `tile_path_*` or by their numbers | One plane. The largest is `overworld`; the others are named after their folder or first map |
| Up and down neighbours | Layers of the plane |
| Region, name, music, difficulty, weather and rules | Zones |
| The first object on a tile, if it is plain ground | The terrain grid |
| The height of a tile's highest floor | The height grid. Objects are stored relative to it and keep the elevation they have in Classic |
| Every other object, with what it holds | Objects in their old order |
| Archetypes and artifacts | Definitions. `base` names the archetype an artifact changes, `artifact` when random items become it, `carries` what it holds, `part_of` the head of a large creature |
| `arch/materials` | Definitions of the type `material` |
| Treasure lists | Definitions of the type `treasure_list` |
| Factions | Definitions of the type `faction` |
| Interface files | Definitions of the types `dialogue` and `quest`. See [Dialogue and quests](WORLD_DIALOGUE.md) |
| Goods and services: in walk-in shops, in the events of merchants, and in Python | Definitions of the type `trade`. See [Trade and services](WORLD_TRADE.md) |
| Tables in Classic's program: levels, colors, values of spells | A definition of the type `level_table`, and the group `spell` of each spell. See [Groups, bags, levels and spells](WORLD_RULES.md) |
| `figures/looks.json`: what others see of worn items | A definition of the type `item_looks`. See [What others see](WORLD_LOOKS.md) |
| `figures/choices.json`: what players can choose for their look | A definition of the type `look_choices`. See [What others see](WORLD_LOOKS.md#what-players-can-choose) |
| Nothing: the pots of dye, what they are made from, scrolls that call the weather, and the dyer, tailor, fisherman and barber of Brynknot are new | Definitions, and objects at the end of their chunks. See [Dyes](WORLD_DYES.md), [Weather](WORLD_WEATHER.md) and [the barber](WORLD_LOOKS.md#the-barber-of-brynknot) |
| Nothing: calendar, climates, weather areas, and what snow does on each ground are new | Definitions, fields of definitions, and `weather_area` of zones. See [Weather](WORLD_WEATHER.md) |
| Nothing: kinds of water are new | Definitions with another picture. See [Kinds of water](WORLD_WATER.md) |
| Nothing: who is a child or a teen, five new teens and what teens say are new | The field `age_group` of definitions, definitions, dialogues, and objects in their chunks. See [Children and teens](WORLD_AGES.md) |
| Nothing: 37 thelra and most guards look different from each other | `animation` and `image` of those who are spawned, and of women `is_female` and `is_male`. See [People with looks of their own](WORLD_LOOKS.md#people-with-looks-of-their-own) |
| Simple scripts, now those of the Deserted Island | Definitions of the type `trigger`. See [Triggers](WORLD_TRIGGERS.md) |
| Fields | Fields with clear names and plain units |
| Exits | Portals to an exact tile |
| Where each old map lies, and all its settings | `classic-maps.json`, because scripts, quests and map resets go by map |

Positions follow map numbers, so `world_5_66` always starts at tile 120, 1584.

## Names and units

[World fields](WORLD_FIELDS.md) lists every field. In short:

- A field is named after what it does. Classic uses `hp` for a creature's health, a
  waypoint's x and a trap's number of uses; now these are `health`, `waypoint.x` and
  `trap.uses`. The names follow Classic's code, not its documentation.
- What every object can have stands on its own. What only one kind has is in a group,
  such as `monster` or `door`.
- An object holds only what differs from its definition, and an artifact only what
  differs from its base. This goes for each field inside a group as well.
- Damage of 27 tenths is 2.7, a time is in seconds, a speed in actions per second, a
  weight in kilograms, and a list of bits is a list of words. Each change is exact.
- What Classic says by leaving something out is written down where it is not simply
  no, 0 or nothing. An ability without a spell number casts Classic's spell 0, so it
  gets `spell_firestorm`.
- If an object is of another kind than its definition, what it inherits under
  another name is repeated under the right one. Fields that only the old kind has stay
  in the definition and mean nothing for the object, so go by `kind`, not by which
  groups are there.

A setting that nothing in Classic reads is left out. `left_out` in the report lists
each of them with its value, the reason and every place it was in.

`tools/world_conversion/fields.json` holds the names. To change one, edit that file and
write the list again with
`python3 -m tools.world_conversion.names > docs/WORLD_FIELDS.md`.

## Talks and quests

`maps/interfaces` becomes one `dialogue` for each of its speakers and one `quest` for each quest.
In Classic the states of a talk inherit from each other; here everything is written
out. [Dialogue and quests](WORLD_DIALOGUE.md) describes the data, with every condition
and effect, what a player must not learn, and how it is checked. `talks` in the report
lists what waits for a later step and what is broken. To read one talk with its quest:

```sh
python3 -m tools.world_conversion.show build/world melanye
```

A few texts and places differ from Classic on purpose, such as where the boat from the
Deserted Island goes. `changed_on_purpose` in the report lists them.

## Scripts

Scripts that only say "when this happens, do that" become definitions of the type
`trigger`. [Triggers](WORLD_TRIGGERS.md) describes them. `scripts` in the report lists all
others with their places and what they wait for.

## Trade and services

Every character who sells, buys or does something for money has a `trade` with all their
offers. The walk-in shops are taken apart: their goods belong to a character nearby.
[Trade and services](WORLD_TRADE.md) describes the data. `trade` in the report lists what to
look at. A few prices differ from Classic on purpose, and `trade_changed_on_purpose` in the
report lists them.

## Groups, bags, levels and spells

Every item is in a group of the new inventory, and some containers are bags that make a group
lighter. Levels and spells have the values that Classic keeps in its program.
[Groups, bags, levels and spells](WORLD_RULES.md) describes them. `items` in the report shows
every item in its group, and what is in none.

## What others see of worn items

One table says for the picture of an item which parts of a figure show it, and in which
colours. [What others see](WORLD_LOOKS.md) describes it. `looks` in the report shows what each
item that can be worn looks like, or why it shows nothing.

## Dyes

What takes dye, the pots, how they are made and who makes them are new in this world.
[Dyes](WORLD_DYES.md) describes them, and a small world to try them in.

## Treasure lists

A treasure list says what a monster, chest or shop gets. It works in one of two
ways, and its entries lead to an item or to another list:

- Normally it tries every entry, each with its own chance. `then` holds what comes
  on top if the entry was given, `otherwise` what is tried in its place if not.
- With `picks_one` it picks one entry, by `weight`.

In Classic, the artifact style and chance of an entry also go for the entries that
follow it in a list that tries all. Here every entry says so itself. A style or
chance also goes for everything in the list that the entry leads to, unless
something in there sets its own.

Name and quality work the other way round in Classic, and the new server has to
decide whether to keep it. The first entry on the way that is tried and leads to
another list decides them for everything below it, **even if it sets none**. So the
80 to 95% quality in `small_things` and `mob_guard_common` never counts today, because
only entries without a quality lead there: what guards carry has the plain quality of
its material.

## Factions

Reputation with a faction is passed up to its `parents`, the first of which is the
main one. Settings of the link to a parent are in the parent's entry. Members and
creatures of the factions in `enemies` attack each other, and members think less of a
player who is a friend of one. Unlike Classic's
files, every faction writes down its numbers, also where they are the usual ones.

## The loop

The Desert Plane passages form an endless loop, so they cannot lie side by side.
Beyond each end of the loop the converter adds a row of portals to the other end.
Where the other end is a wall, or nothing, it adds none.

## What stops it

The converter refuses what it does not know instead of guessing: a field or value
without a meaning for its kind of object, an unknown map setting, artifact setting or
archetype, an unknown or unclear part of a treasure list, faction, talk or quest, a spell without values, an item that can be worn and has no look, a trader with a special dye or a scroll that calls the weather, an offer
that somebody else pays more for, a neighbour that is missing, overlaps or
does not link back, an object outside its map, another loop, two floors in one
place, or a field given twice in a map. Where an archetype repeats a field, the
last value counts, as in Classic. Comments in archetype and artifact files are
not kept.

Exits it cannot place do not stop it. They become objects without a portal and are
listed in the report, for example stairs with nothing above or below them, exits
run by a script, and the two entrances to random dungeons. Those two stay closed
until the new server can make dungeons.

An exit whose target is solid is listed as `exit: leads into something solid`. In
Classic it puts people beside the target, on whichever side is free. The new server
does not look for another place, so the exit would do nothing there: lead it to the
right tile. Solid means no floor, or a wall, closed door, closed gate, terrain that
needs a special ability, or a barrier for whoever lacks an item.

Not converted: `maps/celestial-fixtures` and `maps/python` (test data) and
`maps/styles` (patterns for random dungeons).

## Stages

1. **Maps and exits.** This tool.
2. **Objects.** Clear names for every field, random treasure and factions. This tool
   does it now. No Classic field name is left at the switch.
3. **A look.** Brynknot in the Tilewright editor, with its pictures, walked through
   by the owner.
4. **Dialogue and quests.** The interface files become definitions. This tool does it
   now, with trade and services.
5. **Scripts.** Every Python script gets an owner: data, server code or dropped on
   purpose. This also settles which places are private to one player.
6. **The switch.** The owner accepts the world, this repository changes over, and
   Classic stays on its last content release.

The converter follows Classic's own rules for joining maps and following exits. It
lives in this repository, and none of its code goes into the MIT-licensed ones.
