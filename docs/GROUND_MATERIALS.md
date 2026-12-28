# Pictures of ground

`materials/ground/` has 54 kinds of ground, such as grass, sand and coloured floors, as finished
pictures, and `materials/ground-kinds.json` says which old floor gets which. No client
draws them yet. [`WALL_KINDS.md`](WALL_KINDS.md) explains the materials of walls, rocks and
roofs. `marble`, `planks` and `slate` are names in both folders, for different pictures.

## The table

`floors` in `materials/ground-kinds.json` has the whole names of the old pictures, such
as `floor_grit1.101`. Each says

- `kind`: the name of a kind in `materials/ground/`
- `tint`: red, green and blue that the colour of the picture is multiplied with, and its
  `map_color` too. They are factors for the stored colour, 0 to 255, and can be up to 2;
  what comes out above 255 is 255. Without it the picture stays as it is.
- `turn`: the direction of the lines. `x` is from west to east, as they are drawn, and
  `y` from north to south; see [below](#files). Without it, use the picture as it is.

Draw the old picture for every floor that is not in the table. That is on purpose for
water, lava, burning floors and floors that lie on no map. Fields and the grass with tall blades,
flowers, leaves or stones are in `materials/thing-kinds.json` instead, together with what
grows there; see [`GROUND_THINGS.md`](GROUND_THINGS.md). Only that table uses `field`. `mud`
and `cooled-lava` are not used yet; see [`LAVA_AND_SLABS.md`](LAVA_AND_SLABS.md).

The table is for floors only: objects on layer 1, whatever their type, since the floors
of shops have a type of their own. A few objects on other layers use the same pictures,
some of them moved sideways (`align`); draw those as before. A client ignores fields
that it does not know. A change of what a field means raises `version`.

The form of the table is `schemas/ground-kinds-v1/ground-kinds.schema.json`.

## Coloured and patterned floors

Most of them have a kind of their own for one old picture, such as `ostone1`, `blue1` and `fur2`. Two
groups belong together:

- **Triangles:** `triangles-b` is `triangles` with light and dark changed over. The maps lay both, one
  beside the other.
- **White marble:** `white3a` to `white3d` are a corner that points up, two straight pieces and a corner that
  points down. On the maps they are the steps round a small pool, so never put one for another.

**An ornament that tells players something stands on every tile of the picture**, as on `ostone9`, which marks
plates that click. A pattern may change from tile to tile only where the floor is laid as an area, or a map
that has it on single tiles shows one or the other by chance.

All of these floors end hard and straight along the tile. They need no soft edge to other ground.

## Files

Each kind has a file `<name>.json`, in the form of
`schemas/wall-kinds-v1/material.schema.json`, and four pictures: `<name>.png` with the
colour, `<name>-relief.png`, and both at half size. Read the file names from
`<name>.json`, with their use, size and hash.

Ground is drawn in the slanted view of the game, so a client does not tilt it. A picture
of full size is 8 tiles wide and 8 tiles high (`repeat` divided by `tile`) and then
repeats in both directions without a seam. Its top left pixel is the back corner of a
tile. Start it at tile (0, 0) of the coordinates that all areas share, so that it runs on from one
area to the next and lies the same for everybody. Without such coordinates, start at tile (0, 0) of the
map: most maps are 24 tiles wide and high, so their neighbours fit.

Lines, as in `planks`, `slabs-long`, `setts`, `slate` and `field`, run from west to east.
For lines from north to south, mirror the picture from left to right, and in the relief
also replace red by 256 - red. Red is never 0.

`slabs-long` has no `turn` in the table, although some of the old slabs ran from north to
south. Most maps that have those mix them with slabs from west to east, tile by tile, and
a `turn` for each picture would tear the new pattern apart. On the few maps that have
only slabs from north to south, the direction changes.

## Relief

Red is right, green is up and blue is shine, as for walls. **Alpha is a height, not
opacity.** `height` in `<name>.json` says how to read it: `flat` is the usual height, and
`steps_per_pixel` steps are one pixel of the full-size picture up. That holds for the
relief of half size too, so there they are half a pixel of that picture.

So load the relief without multiplying its colours by alpha, and do not send these files
through a tool that makes PNG files smaller: many change the colours of pixels that they
take for see-through.

## Credit and release

`materials/ground/COPYING` says how to credit the pictures, and `credits.md` lists the
sources. The pictures are part of `atrinik-content-<version>-materials.tar.gz`.

`python3 tools/validate_wall_kinds.py --check`, part of `tools/validate.py`, checks them
like the materials of walls. It also fails if

- the table names a floor that is not in the art or that `kinds.json` names too, or a kind
  that is not there
- `tile`, `height` or the relief of full size is missing
- a picture ends within a tile (`repeat` is not a multiple of `tile`)
- a relief has no alpha
- a file is in the folder that no `<name>.json` names, or one of `COPYING`, `credits.md`
  and `materials.provenance.json` is missing
