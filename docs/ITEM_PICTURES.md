# New pictures of items

`materials/items/` has pictures of items that Classic does not have. So far these are the pots
of [dye](WORLD_DYES.md), one for each of the 22 dyes. No client draws them yet.

In the converted world, the `image` of an item is the name of its picture. If the name is in
`pictures` of `materials/items/items.json`, the picture is here. All other names, such as
`sack.101`, are those of the old pictures in `arch/`. The new ones are not in there, so that
the files for Classic servers and clients stay as they are.

## The files

`dye_pot_woad` has two files: `dye_pot_woad.png`, and `dye_pot_woad-half.png` for half the size.
The same picture is meant for the ground, the bag and lists.

`items.json` has the form of `schemas/item-pictures-v1/items.schema.json`:

- `detail` is 2: two pixels of the full size are one pixel of the world. An old picture of an
  item has one for one.
- `pictures` has `full` and `half` for each name, both as `[width, height, foot x, foot y]`. The
  foot is the point that stands on the ground, counted from the top left corner. The half size
  has numbers of its own. Do not halve those of the full size.
- `undyed` names what the pots were coloured from: `dye_pot.png` in grey and `dye_pot-guide.png`,
  whose red says which area a pixel belongs to: 1 for the dye, 0 for the pot. Both have a half size
  too. No item shows them. `material` and `level` say how the colour lies on it, as in a
  [figure file](FIGURES.md).

On the ground, use the half size when the world is shown at 1 or smaller. The colour is not
multiplied by alpha. Never mirror a picture: its light comes from the left and from the viewer's
side. The dark line around a pot is part of the picture.

A new dye needs a pot here, in both sizes.

## Credit and release

The pictures were drawn from a model of our own, which is not in this repository.
`materials/items/COPYING` says how to credit them. They are part of
`atrinik-content-<version>-materials.tar.gz`.

`python3 tools/validate_wall_kinds.py --check`, part of `tools/validate.py`, fails if a file is
missing, left over or of another size, if a picture has no alpha or its foot is outside, or if a hash
in `materials.provenance.json` does not fit. `python3 tools/validate_dyes.py --check` fails if a dye
has no pot here.
