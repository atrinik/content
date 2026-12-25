# Pictures of ground

`materials/ground/` has 20 kinds of ground, such as grass, sand and paving, as finished
pictures. No client draws them yet: a table that says which old ground gets which kind
comes later. [`WALL_KINDS.md`](WALL_KINDS.md) explains the materials of walls, rocks and
roofs. `marble`, `planks` and `slate` are names in both folders, for different pictures.

## Files

Each kind has a file `<name>.json`, in the form of
`schemas/wall-kinds-v1/material.schema.json`, and four pictures: `<name>.png` with the
colour, `<name>-relief.png`, and both at half size. Read the file names from
`<name>.json`, with their use, size and hash.

Ground is drawn in the slanted view of the game, so a client does not tilt it. A picture
of full size is 8 tiles wide and 8 tiles high (`repeat` divided by `tile`) and then
repeats in both directions without a seam. Its top left pixel is the back corner of a
tile.

Lines, as in `planks`, `slabs-long`, `setts`, `slate` and `field`, run from west to east.
For lines from north to south, mirror the picture from left to right, and in the relief
also replace red by 256 - red. Red is never 0.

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

- `tile`, `height` or the relief of full size is missing
- a picture ends within a tile (`repeat` is not a multiple of `tile`)
- a relief has no alpha
- a file is in the folder that no `<name>.json` names, or one of `COPYING`, `credits.md`
  and `materials.provenance.json` is missing
