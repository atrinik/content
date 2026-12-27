# Dyes in the converted world

Players will gather plants, make dyes from them and colour what they wear. [Decision
0009](https://github.com/atrinik/server/blob/main/decisions/0009-dyes.md) of the server
says how. This page describes what the content has for it: what takes dye, the pots, how
they are made, the dyer of Brynknot, where special pots are hidden, and the checks. There is also
[a small world](#a-world-to-try-it-in) to try everything in.

`tools/world_conversion/dyes.json` is kept by hand.

## The dyes

`figures/looks.json` has the colour of every dye, in the group `dyes`. `dyes.json` says what
kind each one is:

- 14 are `ordinary`, with what a dyer makes a pot from.
- 8 are `special`. Nobody makes or sells them. They come from
  [strong creatures, a few chests and a quest](#where-special-pots-are).

`figures/outfits.json` only has the ordinary ones, because the plain clothes that go with a
name use no others.

## What takes dye

The colours of a look have numbers, in the order in which they first come: in
`["axe", "madder", "silver", "copper"]` madder is 1. Areas with equal colours share a number.
One pot dyes one number. In the definition `item_looks` each picture has `takes`, with a word
for each number, 1 first:

| Word | When |
|---|---|
| `metal` | One of its areas is metal on the body of the man or the woman, and its colour is in the group `metals` or `stones`. For metal finishes, which come later |
| `dye` | Otherwise. This includes painted metal, such as the field of a shield |

`takes` in `dyes.json` changes single numbers. It is for what looks like metal although its
colour is that of a dye: a golden crown in the colour of weld, or the blue head of a pickaxe.
An entry that changes nothing stops the conversion.

`looks` in the report of the conversion has `takes` for each item. The summary counts by kind
how many items can be dyed.

## Pots and what they are made from

These are definitions of the type `proto` that Classic does not have:

| Definition | What it is |
|---|---|
| `dye_madder` and so on, one for each dye | A pot. `dyes_with` names its dye. It is worth 20 copper, one of a special dye 200 |
| `madder_flower`, `weld_flower`, `woad_flower`, `walnut_husk`, `charcoal_lump`, `chalk_piece` | What pots are made from. Worth nothing |

All are in the group `materials` and always identified, because [barter](WORLD_TRADE.md#barter)
takes nothing else. They all have [pictures of their own](ITEM_PICTURES.md), such as
`dye_pot_madder`. The plants have one more for the bag.

A dyer has two offers for each ordinary dye: `dye_madder`, the finished pot for 20 copper, and
`make.dye_madder`, for money and plants. Mixing two dyes gives two pots, which the field
`gives` of the offer says. The service `wash` takes all dyes out of one item, for nothing.
**A server older than 1.51.0 does not know `gives` and hands over one pot for two**, and it
refuses to wash. This world needs a newer one.

The `text` of each pot says its colour in plain words, because many players do not know madder
or woad. `texts` in `dyes.json` has them.

## The dyer of Brynknot

Tamsin Reed stands between the square and the pond, with a kettle and a table. She offers
everything above. What dyes are made from lies in 40 places each, as ordinary loose items that
are back an hour after somebody took them:

| What | Where |
|---|---|
| `madder_flower` | On the meadow by the southern shore |
| `weld_flower` | Along the road north of the wall |
| `woad_flower` | At the pond, and on the southwestern shore |
| `walnut_husk` | Under the trees in the west of the town |
| `charcoal_lump` | Around the burnt trees in the northeast |
| `chalk_piece` | At the foot of the rocks around the town |

Classic has none of this. It is in `tools/world_conversion/newcomers.json`, in the form of the
converted world, and is added after the comparison with Classic. **Her words name these places,**
so whoever moves plants has to change them, too. The conversion stops if one of the places is
taken twice, has no ground to walk on, has something in the way, or is under a roof or an upper
floor. Only what has `is_inside`, like the [tailor](WORLD_WEATHER.md#the-tailor-of-brynknot), has to
be under one. It does not check that there is a way to it. The report counts the plants on their own;
its other numbers are only about what comes from Classic.

## Where special pots are

`special_dyes` in `newcomers.json` says all of this. It is added after the comparison with
Classic, too.

| Where | How often |
|---|---|
| What creatures from level 12 on leave | 1 in 500 has a pot |
| Four chests and a locker that strong creatures guard | 1 in 20, each time it is filled anew |
| Melanye's thanks for her walking stick | Always, a pot of saffron dye beside the ten silver coins |

- **Creatures.** Each treasure list whose name begins with `mob_` gets one more entry, which
  leads to the list `special_dyes`. That one picks one of the eight pots, all alike, and gives
  nothing below level 12. The slimes deep in Brynknot's sewers reach level 11, and beginners
  should not hunt for pots there. A list that another `mob_` list leads to gets no entry, as
  that would be a second chance. Four giant slugs have a list of armour that traders use as
  well, so they never have one.
- **Chests.** One each in the Old Outpost (treasure of level 21), the orc barracks of the
  Underground City (31), the Vielumin Ruins (45), the Temple of Zechna (75) and the vault of
  the drow king (90), which needs a key. They were empty before. Now each always has a few
  copper coins and Classic's treasure for chests, `chest_items`, as well.
  **A chest must never be empty:** the server fills it anew an hour after somebody last took
  something out or put something in, and out of an empty one nobody can take anything. The
  coins are there because `chest_items` alone gives nothing about once in 120 times.
- **The quest.** The `give` has `vanishes_when_dropped`, so nobody can hand the pot on, and a
  text that says so. Other pots of saffron dye are not like that.

How long it takes to find one, measured with the treasure code of the server 1.54.0 in the
converted world:

| Level of the player | Only creatures | A refilled chest every four hours | A refilled chest every hour |
|---|---|---|---|
| 12 | 12.0 hours | 10.5 | 7.9 |
| 15 | 11.5 hours | 10.5 | 7.3 |
| 20 | 10.4 hours | 9.5 | 7.2 |
| 30 | 11.7 hours | 10.6 | 7.3 |
| 40 | 10.5 hours | 10.2 | 7.1 |
| 50 | 10.9 hours | 9.7 | 7.1 |

Each number is the average of 1,500 simulated hunts, by somebody alone with ordinary gear, who
only fights what costs less than 60% of their health and rests afterwards. That comes to 40 to
47 creatures an hour. **It assumes a minute between two fights**, for looking around and
walking, which nobody has measured with real players. The easiest chest has stone giants of
level 20 around it, so below that only the first column counts. About one hunt in twelve has a
pot within the first hour, and up to one in twelve takes more than 30.

## What the conversion checks

- **Nobody can make money by it.** What an offer comes to is compared with what the best buyer
  pays, over as many steps as making it takes. See [Prices](WORLD_TRADE.md#prices). The offers
  of a dyer count, too.
- **Scrolls that call the weather** are hidden in the same creatures and chests, with the same
  checks. See [their page](WORLD_WEATHER.md#scrolls-that-call-the-weather).
- **No trader has a special pot**, neither as an offer nor through a treasure list, one inside
  another, or something in a bag. Special pots belong in lists of their own.
- **Nothing else names a special pot or one of these lists.** So no other talk hands one over,
  no item turns into one, no artifact is made from one, and none lies in the world. Whoever
  adds another way to a pot also adds it to `refuse_other_ways` in
  `tools/world_conversion/special_dyes.py`.
- **The chests and the end of the quest are where the table says.**

## What must not change any more

An item that a player has dyed holds only the number of a colour and the name of a dye.
`figures/dyes_kept.json` therefore holds what was once released. `tools/validate.py` compares:

| What | Rule |
|---|---|
| `dyes` | None may go, or get into another group. Its colour may change, for everybody. Its [pot](ITEM_PICTURES.md) then needs new pictures |
| `pictures`: the numbers of the areas of each look, such as 1, 2, 1 | They stay. A look can get other colours, if the same areas share one. A new area can come after all others |
| `items`: the picture of each item that can be worn and has a look | An item can get another picture. It is then listed as `items_with_another_picture`, because its dyes stay with their numbers. Look whether they still fit |

What a number takes may change: an item that is dyed there stays so.

The file has the numbers, not what the areas are. If another piece, or another order of the
areas in a figure file, has the same numbers, the check cannot tell. Look at dyed items then.

After a new dye, look or item, run:

```sh
python3 tools/validate_dyes.py --add
```

It adds what is missing and never changes or removes an old line. **Do not edit the file by
hand, or delete it,** to get past the check: items of players would change without anybody noticing.

## A world to try it in

```sh
python3 -m tools.world_conversion.dye_world --output build/dyes --tilewright PATH
```

This writes `build/dyes/world` and packs it into `build/dyes/pack`. It has all real definitions,
and a meadow around the place where the server lets new players start, with:

- the dyer beside a kettle, north of the start, with all offers and washing;
- a chest with a pot of madder dye in it, west of the dyer;
- twelve rows of what dyes are made from, further north;
- one pot of each special dye and some money, between the dyer and the start;
- clothes, a shield and weapons south of the start: some can be dyed, some only in part, and
  metal gauntlets and a ring not at all. Among them are a stack of three cloaks and one that
  is not identified.

It also has a room that nobody can get to, with a roof, a secret door and the like. The server
refuses a world that has nothing of what it hides from players.

This dyer, the words and the places are only for trying. It is not part of a release.
