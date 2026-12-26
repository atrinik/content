# Dyes in the converted world

Players will gather plants, make dyes from them and colour what they wear. [Decision
0009](https://github.com/atrinik/server/blob/main/decisions/0009-dyes.md) of the server
says how. This page describes what the content has for it: what takes dye, the pots, how
they are made, and the checks. Nothing of it lies in the real world yet, and nobody there
sells it. [A small world](#a-world-to-try-it-in) has everything.

`tools/world_conversion/dyes.json` is kept by hand.

## The dyes

`figures/looks.json` has the colour of every dye, in the group `dyes`. `dyes.json` says what
kind each one is:

- 14 are `ordinary`, with what a dyer makes a pot from.
- 8 are `special`. Nobody makes or sells them. They will come from chests, strong creatures
  and quests.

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
**A server that does not know `gives` hands over one pot for two**, so such offers must not get
into the real world before the server that knows it is released.

## What the conversion checks

- **Nobody can make money by it.** What an offer comes to is compared with what the best buyer
  pays, over as many steps as making it takes. See [Prices](WORLD_TRADE.md#prices). The offers
  of a dyer count although nobody in the world has them yet.
- **No trader has a special pot**, neither as an offer nor through a treasure list, one inside
  another, or something in a bag. Special pots belong in lists of their own. The check does
  not know what a talk hands over, what an item turns into, or what an artifact carries.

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

The dyer, the words and the places are only for trying. It is not part of a release.
