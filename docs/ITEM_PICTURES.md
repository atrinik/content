# New pictures of items

`materials/items/` has four groups of pictures:

- **Items that Classic does not have.** All are for [dyes](WORLD_DYES.md) so far.
- **New icons for old items,** such as swords, rings, potions, books, food and tools. No client draws these yet.
- **Icons for spells, prayers, conditions and skills,** which no client draws yet either.
- **Things in flight,** such as arrows and thrown axes. No client draws these yet.

## For dyes

| Pictures | What they show |
|---|---|
| `dye_pot_madder` and so on | A pot of each of the 22 dyes |
| `madder`, `weld`, `woad` | The plants, to pick |
| `bunch_madder`, `bunch_weld`, `bunch_woad` | The same plants, picked |
| `husks`, `charcoal`, `chalk` | What else dyes are made from |
| `kettle` | The kettle of a dyer |

In the converted world, the `image` of an item is the name of its picture. If the name is in
`pictures` of `materials/items/items.json`, the picture is here. All other names, such as
`sack.101`, are those of the old pictures in `arch/`. The new ones are not in there, so that
the files for Classic servers and clients stay as they are.

## New icons for old items

An old item keeps the name of its old picture in the world, such as `axe.101`, since the maps are for
Classic as well. `materials/item-kinds.json` says which new picture stands for it:

```json
"axe.101": "axe"
```

The new name is one in `pictures` of `items.json`. Its form is
`schemas/item-kinds-v1/item-kinds.schema.json`. A client that sees an old name

1. looks it up in this table, and keeps the old picture if it is not there,
2. shows that picture on the ground, unless the name is in `only_in_bags`,
3. shows the one of its `in_bag` in bags, trade windows and lists, or the same one without `in_bag`.

- **An icon is 64 x 64**, and 32 x 32 at half the size. The thing is in the middle, so put the middle of
  the picture on the middle of the slot.
- **`in_bag` keeps things on the ground as large as they were.** An icon that would lie there too large
  has a smaller picture beside it: `crown` for the ground, and `crown_bag` for the bag.
- **A few old names stand for a picture that is only for the bag:** nine scrolls, such as
  `scroll_fire.101`. They are the `inventory_picture` of an item, which has another picture on the ground, mostly
  `scroll.101`.
- **Icons show what people wear.** Shape and colours come from `figures/looks.json`. If a look changes
  there, its icon has to be drawn anew. No check notices that.
- **`only_in_bags` names icons that must not stand on a map.** `pillar_blue10.101` and `tree_branch1.101`
  are the pictures of two items for quests, and also of a pillar and of twigs on the ground, which look
  different. There they get the one of `materials/object-kinds.json`. 17 more are building materials on a grey tile, and
  two are the stone throne: on maps, these names are walls, floors and furniture. `broom.111` and `broom.171` lean on
  walls, to the left or right, and the icon lies slanted.
- **`materials/object-kinds.json` goes first for what is on a map.** Some names are in both tables,
  such as `barrel2.101`, `tree_branch1.101`, the brooms and most building materials: that table has the thing that is there, and
  this one the icon for bags and lists. Three building materials are elsewhere: `floor_wood3a.101` and
  `floor_wood3b.101` in `materials/ground-kinds.json`, and the wall `wall_wood.d.181` in `materials/kinds.json`.
- **Nothing moves or sparkles.** All eight pictures of the animation of `god_hammer` lead to the same icon,
  and so do those of the crystal ball, the wand, the lit torch and others. The light around a torch
  comes from the game.
- **`kettle.101` is a teapot,** so its icon is `teapot`. The picture `kettle` is the one of a dyer.
- **The pick axe and the mattock** are pickaxes here, and people hold one in the hand.

What is not in the table has no new picture yet: spells that fly or burn in the world, a few items that show a thing of the world, and pictures that no item uses.

## Icons for spells, prayers, conditions and skills

75 more names in `item-kinds.json` are not of items: 20 spells, 21 prayers, 17 conditions and 17 skills, such as
`icon_firestorm.101` or `poisoning.101`. A client looks them up in the same way.

- **The tile is in the picture,** with corners that one can see through: blue for spells, green for prayers,
  dark red for conditions and brown for skills. Don't put it on another tile.
- **They are only for windows and lists.** Nothing on a map has them, so their foot means nothing.
- **`atheletes_foot`** is spelled like that in the game.
- **Players never see** `icon_default.101`, `force.101` and `power.101`, so these have no new icon.

## Things in flight

88 names in `item-kinds.json` are of arrows, bolts, daggers, hammers, stones, axes and stars that fly, such as
`arrow.131`. A client looks them up in the same way.

- **The number says where it flies** on the screen: `.111` up right, `.121` right, `.131` down right, `.141` down,
  `.151` down left, `.161` left, `.171` up left, `.181` up. Four stones, the axe and three stars have one picture for all.
- **One that flies up or down is shorter,** because it is seen as the world is seen. That is meant.
- **Its foot is its middle.** The client adds the height at which it flies.
- **Draw a shot only when the server sends one,** never earlier and never from the place of a hidden trap on the map.

## The files

`dye_pot_woad` has two files: `dye_pot_woad.png`, and `dye_pot_woad-half.png` for half the size.

`items.json` has the form of `schemas/item-pictures-v1/items.schema.json`:

- `detail` is 2: two pixels of the full size are one pixel of the world. An old picture of an
  item has one for one.
- `pictures` has `full` and `half` for each name, both as `[width, height, foot x, foot y]`. The
  foot is the point that stands on the ground, counted from the top left corner. The half size
  has numbers of its own. Do not halve those of the full size.
- `in_bag` is the name of another picture, for bags, trade windows and all other lists: a plant
  stands on the ground, and a bunch of it lies in the bag. The server only says `madder`, so the
  client has to look this up. Without `in_bag`, the same picture is meant for all places.
- `undyed` names what the pots were coloured from: `dye_pot.png`, in which the dye is grey, and
  `dye_pot-guide.png`. Its red is 1 where the dye is and 0 everywhere else; its green is the
  depth, as in the guides of [figures](FIGURES.md). Both have a half size too. No item shows them.
  `level` is the grey that becomes the colour of the dye itself, and `material` says how dark and
  light the rest gets, as in a figure file.

On the ground, use the half size when the world is shown at 1 or smaller. The colour is not
multiplied by alpha. Never mirror a picture: its light comes from the left and from the viewer's
side. A dark line around the thing is part of the picture. A soft shadow is not.

The kettle stands on one tile, with its foot in the middle. Its picture is about half as wide as
the tile; do not stretch it.

A new dye needs a pot here, in both sizes. So does a dye whose colour changes in
`figures/looks.json`: no check notices that its pot still has the old one. Something
new to make dyes from needs a picture too.

## Credit and release

The pictures were drawn from models that are not in this repository. Some of these come from CC0 1.0
packs, and two CC0 1.0 photographs give some of them wood or rock; `materials/items/credits.md` names all. `materials/items/COPYING` says how to credit the pictures. They are part of
`atrinik-content-<version>-materials.tar.gz`.

`python3 tools/validate_wall_kinds.py --check`, part of `tools/validate.py`, fails if a file is
missing, left over or of another size, if a picture has no alpha or its foot is outside, if an
`in_bag` does not name a picture without one, if a hash in
`materials.provenance.json` does not fit, or if `item-kinds.json` has an old or a new name that does
not exist, or one in `only_in_bags` that has no icon. `python3 tools/validate_dyes.py --check` fails if a pot
or something it is made from has no picture here.
