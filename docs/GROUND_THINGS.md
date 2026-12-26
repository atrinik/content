# Plants, leaves and stones on the ground

`materials/things/` has small pictures of what grows and lies on the ground, and
`materials/thing-kinds.json` says which old floor gets what. No client draws them yet.
[`GROUND_MATERIALS.md`](GROUND_MATERIALS.md) explains the ground below them.

## The table

`floors` in `materials/thing-kinds.json` has the whole names of old pictures of floors, such
as `grass_thick1.101`. Each says

- `set`: the name of a set in `sets`. Without it nothing grows there: two pictures are of a
  bare field.
- `kind` and `turn`: the ground below, as in `materials/ground-kinds.json`. Without `kind` the
  floor stands in that table, and its ground is said there. No floor has a ground in both.

The old picture of a floor with a `kind` shows its plants too, if it has any. So a client that
draws nothing from this table keeps the old picture there, and one that does draws the ground
and the set. All fields belong together, also the bare ones: change them all or none.

A set says

- `mix`: which kinds of things, with their weights against each other. All pictures of a
  kind are equally likely.
- `way`: how they stand on a tile
  - `spread`: `count` things anywhere on the tile
  - `rows`: `count` plants on the ridges of the field. With `turn` `x` each tile has three
    ridges from west to east, at 0, 1/3 and 2/3 of the tile from its north edge; with `y` they run
    from north to south, at the same distances from its west edge. Six plants are two on each ridge,
    evenly spaced; two plants stand on two different ridges.
  - `chance`: one thing anywhere on the tile, but only on a `share` of all tiles
- `fewer`: another set that looks nearly the same with fewer things to draw. A client may use it
  instead. Its `way` is the same. `tall-grass` and `tall-grass-wide` both show six tufts on a tile.

Choose by the place of the tile on the map, so that a tile looks the same each time.

The table is for floors only, that is, for objects on layer 1. The edges of grass that lie over
other ground, such as `grass_thick_m1.101`, are on layer 2 and get nothing. A client ignores
fields that it does not know. A change of what a field means raises `version`.

The form of the table is `schemas/thing-kinds-v1/thing-kinds.schema.json`.

## The pictures

All 72 pictures of the 14 kinds are in one sheet, `ground-things.png`, with its relief in
`ground-things-relief.png`. Both are there at half size too. `ground-things.json`, in the form of
`schemas/thing-kinds-v1/things.schema.json`, says where each picture is:

- `sheets` names the files and their sizes. `detail` is 2: two pixels of the full size are one
  pixel of the world.
- `kinds` has the `variants` of each kind. A variant has `full` and `half`, each with
  `[x, y, width, height, foot x, foot y]`. The foot is the point that stands on the ground,
  counted from the top left corner of the picture's own rectangle.
- `lies` says that a thing lies flat. Draw it right after the ground, below everybody's
  feet. Sort all others by their foot, like a tree or a person.

`tufts-2` and `tufts-3` have two and three tufts side by side in one picture. No set uses
`tufts-3`.

- The half size has places of its own. Do not halve the numbers of the full size.
- Use the half size when the world is shown at 1 or smaller. Do not make mipmaps of the
  sheet: the pictures are only 2 clear pixels apart and would mix. With smooth sampling, stay
  within half a pixel of the rectangle.
- The colour is not multiplied by alpha.
- Never mirror a picture: its light comes from the left and from the viewer's side.
- A soft shadow at the foot is part of the picture.

In the relief, red is the slope to the right and green the slope up, both level at 128. Blue is
the shine, and 0 is none. Read the numbers as they are, not as sRGB. Their strength is final,
because a part of the light is already in the colours. Things that stand have the relief as the
viewer sees it; those that lie have the relief of a floor, like ground. The relief has no alpha, so
take that from the colour. It has no height either, unlike the relief of ground.

## Credit and release

The pictures were drawn by code, without a photograph or a model. `materials/things/COPYING` says
how to credit them. They are part of `atrinik-content-<version>-materials.tar.gz`.

`python3 tools/validate_wall_kinds.py --check`, part of `tools/validate.py`, fails if

- the table names a floor that is not in the art, or a set, a thing or a ground that is not there
- a floor has its ground in both tables or in neither, or has rows without a `turn`
- a set has no `count` or `share`, has the wrong one of them, or is not used by any floor
- the `fewer` of a set is the set itself or has another `way`
- a picture lies outside its sheet, or its foot outside the picture
- a sheet is missing or has another size, a colour sheet has no alpha, or a hash in
  `materials.provenance.json` does not fit
