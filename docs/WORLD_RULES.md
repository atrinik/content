# Groups, bags, levels and spells in the converted world

Classic keeps some of its rules in its program: which level needs how much experience, how
dangerous a creature is to somebody, and what a spell costs and does. The new game also
needs to know in which group an item is, and which containers are bags. This page says how
that data works, for the server that uses it. [World conversion](WORLD_CONVERSION.md)
explains the converter, and [decision
0007](https://github.com/atrinik/server/blob/main/decisions/0007-play-one-area.md) of the
server why it is done.

`tools/world_conversion/rules.json` holds all of it and is kept by hand. The levels and
spells were compared with what a local Classic server really does, for every level.

## Groups

`group` says in which part of the inventory an item is: `weapons`, `clothing`, `jewellery`,
`magic`, `potions`, `food`, `valuables`, `books`, `tools`, `materials` or `keys`. It follows
from the kind, so a magical sword is a weapon.

- Only what a player can see and pick up gets a group. An object of such a definition that is
  fixed in place, or hidden, still inherits the group. It means nothing there.
- Money, skills and spells have no group, as they are no items in the new game. An object that
  is money can inherit a group from its definition. The kind counts.
- **A quest item counts in `keys`**, whatever its `group`, and weighs nothing, for as long
  as it has `is_quest_item`. A reward that one keeps loses that and goes to its own group.
- `materials` also holds the rest, such as a teddy, and the bags themselves.

`items` in the report lists every item by its group, objects that are in another group than
their definition, and what can be picked up without being in one, with the reason. A new kind
of thing that nobody has given a group shows up there as `nobody has decided this yet`.

## Bags

| Field | Meaning |
|---|---|
| `bag.weight_percent` | What the carried items of its group still weigh |
| `bag.only_for` | The only group it is for. Missing: any |

| Bag | Contents weigh | For |
|---|---:|---|
| Bag, sack | 95% | any group |
| Rucksack | 90% | any group |
| Quivers | 80% | weapons |
| Pouch | 80% | valuables |
| Redhelm's pouch | 68% | valuables |
| Bags of holding | 85 to 30% | any group |

The bags of holding have their numbers from Classic. The owner chose those of the others, which
change nothing in Classic. Redhelm's pouch has 85% there, which comes on top of the 80%.
`container.weight_factor` is still Classic's number; the new game goes by `bag`.

Key rings and wrapped gifts are containers that one can carry, but no bags.

## Levels

The definition `levels`, of the type `level_table`, has `highest_level` and a row in `levels`
for each level from 1 to 115.

| Field | Meaning |
|---|---|
| `experience` | What a character needs in all to have this level |
| `green`, `blue`, `yellow`, `orange`, `red`, `purple` | The lowest level of a creature that has this color for a character of this level |

A creature below `green` is grey: no danger, and no experience for it. Example: for level 10
the row is 7, 9, 10, 11, 12, 14. A creature of level 8 is green, one of level 13 red.

**The level of a creature that appears.** `spawn.level_color` names a color. Take the row of
the zone's `difficulty`. The level is random, from the number of that color to one below
the number of the next color. For `purple` it is the number or one more. Before the choice,
both ends are lowered to at most 115, and then raised to at least the `level` of the creature
and at least 1. With `none` it is exactly `level`.

## Spells

The group `spell` of each spell definition. *L* is the level of the caster in the skill for
spells, or the level of the wand, rod, scroll or potion. Growth by levels rounds down.

| Field | Meaning |
|---|---|
| `mana`, `mana_growth_levels` | It costs `mana` × (1 + L / `mana_growth_levels`), rounded down at the end. Without the second, always `mana` |
| `cast_seconds` | Time until the next action, if it is cast with mana. Wands and rods have a `casts.use_delay_seconds` of their own |
| `aim` | `nothing`: the caster, or what is around. `line`: a direction. `player`: the caster or a player. `enemy`: a target |
| `tiles`, `tiles_growth_levels` | How far it reaches: `tiles` + L / `tiles_growth_levels`, at least 1 |
| `blast_tiles` | It bursts where it hits, so many tiles around |
| `damage` | Up to `damage` × (0.75 + 0.25 × L), times a random factor from 0.8 to 1. This is for **each hit**, and cones and bursts hit several times. See below |
| `heals_least`, `heals_most`, `heals_per_level` | Heals a random amount from `heals_least` to `heals_most` + `heals_per_level` × L. So the least stays the same, and only the most grows. Greater healing adds two random amounts, so the middle comes up more often |
| `only_party` | Heals the members of the party on the same map |
| `cures` | Which bad things end |
| `strength`, `strength_most` | Adds so much strength. Cast again while it lasts, it adds more, up to the second |
| `protects_from`, `protection_percent`, `protection_most_percent` | Protection that grows like `damage`, up to the third |
| `lasts_seconds`, `lasts_growth_seconds`, `lasts_growth_levels` | It lasts `lasts_seconds` + `lasts_growth_seconds` × (L / `lasts_growth_levels`) |
| `casts`, `casts_times` | It is several of another spell, one after the other, each with that spell's values |
| `disease_strength`, `disease_growth_levels` | Makes the disease in `effect` stronger. See below |
| `rule` | What it does cannot be said in values: `identify`, `probe` (tells about a creature), `create_food`, `recall` (to the safe place), `recharge` (a wand), `consecrate` (an altar) or `transform_wealth` (small coins into large ones) |
| `nutrition` | How much food it makes in all; grows like `damage` |
| `delay_seconds`, `delay_divisor`, `delay_growth_levels` | It works after `delay_seconds` / (`delay_divisor` + L / `delay_growth_levels`) seconds |
| `effect` | The definition of what flies, burns or is seen. Its kind says how it moves: `spell_bullet` hits the first thing, `lightning` is a bolt, `spell_cone` spreads out, and `disease` infects. Anything else is only a picture |
| `path` | The path that `attuned_spell_paths` and the like speak of |
| `sound` | The sound when it is cast |
| `found_in` | Which random items can hold it: `wand`, `rod`, `balm` or `dust`. A spell book can if the spell has a `price`. Scrolls and potions are definitions of their own, with `casts.spell` |
| `wand_charges_least`, `wand_charges_most` | Uses of a new wand |
| `works_in_safe_places` | It can be cast where harm is forbidden |
| `is_unfinished` | It does nothing in Classic, and costs nothing: confuse, summon golem, town portal, poison fog and create bomb |

**What a teacher asks.** `price` is what the spell is worth, also inside a book. A trader who
teaches it has a price of its own in the offer, which can be lower for beginners. An offer
can also be free for low levels, with `free_up_to_player_level`. The page about
[trades](WORLD_TRADE.md#other-prices-than-in-classic) lists both.

**Cones and bursts.** They spread out by one tile with each action, and a tile stays hit for
some actions. At a distance of *d* tiles that makes (`tiles` − *d*) / 2 + 1 hits, rounded down,
if somebody stands still. For a burst take `blast_tiles`. So firestorm hits 3, 3, 2, 2 and 1
times from near to far, and holy word 4, 3, 3, 2, 2 and 1 times. Where a burst starts, only
the meteor or asteroid itself hits.

**Diseases.** The disease gets the level of the caster. Take *D*, a random number like
`damage` that starts from `disease_strength`, and *S* = L / `disease_growth_levels`. What the
disease has as 0 stays 0.

| Field of the disease | Change |
|---|---|
| `disease.damage`, `disease.mana_loss` | D further from 0 |
| `disease.worsening_percent` | + D |
| `disease.speed_percent` | − 2 × D, but at least 1 |
| `disease.infection_chance_in_127` | + S / 2 |
| `disease.infection_range`, if above 0 | + S / 4 |
| `disease.survives_outside_actions` | + S |
| `experience` | 0, so that nobody can infect a creature to earn from its cure |

**Around the caster.** Rain of healing heals friends beside the caster, but not the caster.
Party heal heals the caster too.

Some values at different levels, from a local Classic server:

| Spell | Value | L 1 | L 8 | L 50 | L 115 |
|---|---|---:|---:|---:|---:|
| Firestorm | mana | 5 | 9 | 32 | 68 |
| Magic bullet | mana | 4 | 7 | 26 | 55 |
| Magic bullet | most damage | 7 | 19 | 92 | 206 |
| Forked lightning | tiles | 4 | 5 | 10 | 18 |
| Protection from fire | seconds | 62.5 | 75 | 137.5 | 237.5 |

Forked lightning can get a tile further with its side branches.

Where the exact cost is a whole number, Classic is sometimes 1 too low, as it calculates with
fractions.

`rules_left_out` in the report lists what Classic does besides, and why it is not here.
