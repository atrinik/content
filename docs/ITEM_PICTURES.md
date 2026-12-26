# New pictures of items

`materials/items/` has pictures of items that Classic does not have. All are for
[dyes](WORLD_DYES.md) so far, and no client draws them yet:

| Pictures | What they show |
|---|---|
| `dye_pot_madder` and so on | A pot of each of the 22 dyes |
| `madder`, `weld`, `woad` | The plants, to pick |
| `bunch_madder`, `bunch_weld`, `bunch_woad` | The same plants, picked |
| `husks`, `charcoal`, `chalk` | What else dyes are made from |
| `kettle` | The kettle of a dyer. Nothing in the world has it yet |

In the converted world, the `image` of an item is the name of its picture. If the name is in
`pictures` of `materials/items/items.json`, the picture is here. All other names, such as
`sack.101`, are those of the old pictures in `arch/`. The new ones are not in there, so that
the files for Classic servers and clients stay as they are.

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

The pictures were drawn from models of our own, which are not in this repository.
`materials/items/COPYING` says how to credit them. They are part of
`atrinik-content-<version>-materials.tar.gz`.

`python3 tools/validate_wall_kinds.py --check`, part of `tools/validate.py`, fails if a file is
missing, left over or of another size, if a picture has no alpha or its foot is outside, if an
`in_bag` does not name a picture without one, or if a hash in `materials.provenance.json` does not fit. `python3 tools/validate_dyes.py --check` fails if a pot
or something it is made from has no picture here.
