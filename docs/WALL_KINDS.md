# What old walls, rocks and roofs are made of

`materials/kinds.json` says for each old picture of a wall, rock or roof which shape and
material a client draws instead. Its form is `schemas/wall-kinds-v1/kinds.schema.json`.
Ground is not part of it; [`GROUND_MATERIALS.md`](GROUND_MATERIALS.md) explains its table and pictures.

## Finding a piece

1. Split the picture's name at its last dot: `wall_marble1.d.131-03` has the name
   `wall_marble1.d` and the ending `131-03`.
2. Find the family that lists the name under `pictures`, or under `except`. Names are
   whole, without wildcards, and each stands in one place only.
3. The fields of an exception replace those of its family. All others stay.
4. Look up the first three digits of the ending in the table that `sides` names.
   Blocks and rocks have no `sides`; for them the number says nothing.
5. Two more digits, as in `131-03`, are a dye from the family's `colours`, in place of
   `dye`. An ending like `131-c-01-03` has two of them: use only the first. `00` means
   the material without any dye, so `131-c-00-05` is not dyed.

A client draws the old picture if the name, the number or the two digits of a dye are not
in the table, if it cannot draw the shape or does not know the value of `opening`, `top`,
`edges`, `high`, `without` or `fall`, or if the material is `planned`, which means that it is not to be
drawn yet, whether it has files or not. It ignores fields that it does not know. A change of what a field means raises
`version`; a new shape or a new value does not.

Objects that are turned, scaled, see-through or moved sideways (`align`) also stay
pictures. That depends on the object on the map, so the table does not say it. The height
of an object above the ground (`z`) is no such move: `height`, `bottom` and `eave` start there.

## Shapes

South and east are the two front edges of a tile: front left (higher y) and front right
(higher x). Back, right, front and left are its corners as the viewer sees them.

| Shape | Form | `sides` says |
|---|---|---|
| `wall` | Stands inside its tile along edges, `thickness` tiles deep | the edges; none is a post in the front corner |
| `upper-wall` | As `wall`, but it begins at `bottom` instead of at its foot | the edges, as for `wall` |
| `block` | Fills its tile | |
| `cut` | A block cut straight through, from one corner beside the missing one to the other, so that half the tile is left | the missing corner |
| `round` | A block whose missing corner is a quarter circle with a radius of one tile, around the opposite corner | the rounded corner |
| `rock` | Fills its tile; its form follows from the tiles around it | |
| `slope` | Low rock between high and low corners | the high corners |
| `roof` | Lies at `height` and falls to `eave` at its outer edge, see below | which way it falls |
| `picture` | Stays a picture, for the reason in `why` | |

- **`height`** is in art pixels. A `wall`, `block`, `cut`, `round` or `rock` that the
  server sends as doubled is one storey high instead, which is 50. Upper walls, slopes and
  roofs are never doubled.
- **`bottom`** is where an `upper-wall` begins, in art pixels above its foot. It still ends
  at `height`: with 48 and 66 it is 18 high. No other shape may have it, not even a
  `picture` that gets it from its family.
- **`opening`** is a hole in a wall: `window` (glass in a wooden frame), `framed` (glass
  in a stone frame), `grille` (bars) or `open`.
- **`top`** is what stands on a wall: `battlements`. They are part of `height`.

### How a roof falls

The maps lay all of a roof at one height, so a piece falls only where the roof ends. The
table gives the corners that are always high. Another corner is at `eave`, but at `height`
where the roof goes on:

- right: if there is roof on the tile to the east
- left: if there is roof on the tile to the south
- front: if the roof goes on across both the south and the east edge. It does if there is
  roof on that tile, other than `east`, `hip` or `east-end` to the south, and other than
  `south`, `hip` or `south-end` to the east. With roof on the tile in front (one south and
  one east) any roof on these two tiles will do. An `east` may also have no roof to the
  south, and a `south` none to the east. A `valley` needs roof on the tile in front, too.

Roof here means a piece with the same `height`, whatever its material, whose foot is at
most 8 art pixels higher or lower. If a tile has several, the one with the nearest foot
counts. A strip is not roof, so if that one is a strip, the tile has none. On a tile
without such a piece, other things that belong to a roof, such as a chimney, count as roof.
A piece with four high corners is flat.

| `fall` | Always high | Form at the edge of a roof |
|---|---|---|
| `south` | back, right | Falls to the front left edge |
| `east` | back, left | Falls to the front right edge |
| `hip` | back | Outer corner: falls south and east, with a ridge from back to front |
| `valley` | back, right, left | Inner corner: falls south and east towards the front corner |
| `south-end` | back, right, front | Falls to the left corner only, where another part of the roof goes on |
| `east-end` | back, left, front | Falls to the right corner only, in the same way |
| `west-strip` | | Covers the top of the wall on the west side of a building |
| `north-strip` | | Covers the top of the wall on its north side |
| `corner-strip` | | Covers the corner between these two |

A strip is named after the side of the building. Its own tile is outside, so it lies on
the edge towards the roof: a `west-strip` along the east edge of its tile, a
`north-strip` along the south edge, a `corner-strip` in the front corner. It is about a
third of a tile deep and continues the roof on the tile beside it. The old pictures draw
strips with different depths, and those of `roof_wood` as triangles; the table does not
keep that.

## Trust the table, not the numbers

Do not trust the numbers of the pictures. `111` is the south side of most walls, but the
east side of marble and fortress walls, except for one marble window.

## Materials and dyes

`cap` is what lies on top of a wall or block: another material, its `own` or `none`.
`worn` is a second material to mix in. `hip` is the width in picture pixels and the
brightness of the caps along the hips of a roof.

A material that is not `planned`, or that waits for a client like
[`lava` and `hedge`](LAVA_AND_SLABS.md), has a file `materials/<name>.json`, whose form is
`schemas/wall-kinds-v1/material.schema.json`: its pictures with their use, size and hash,
when they repeat, and its colour on the map. `repeat` and `margin` count pixels of the
full-size picture; a picture is `repeat` and `margin` together in both directions, times
its `scale`. Without `margin` it is 0. There is always one `color` picture of full size.

Each release has the whole folder as `atrinik-content-<version>-materials.tar.gz`. While
nothing in it changes, the file has the same bytes in every release, unless the release
uses another version of tar or gzip. `materials/COPYING` says how to credit the pictures.

A dye multiplies the colour of a material, and the material's colour on the map too. A
`cap` of another material keeps its own colour.

## Changing it

`python3 tools/validate_wall_kinds.py --check` is part of `tools/validate.py`. It fails on

- a picture that a map (but not the patterns in `maps/styles`) uses from the folders of walls, rocks and roofs (`FOLDERS` in the
  tool) and that the table does not name
- a picture that is named twice, or that is not in the art
- a number or dye of a piece in use that its family does not have
- a name of a material, dye or `sides` that does not exist or is never used
- a field that a shape needs and lacks, or `sides` that belong to another shape
- an `eave` above the `height`, or a `bottom` that is not below it
- a material without files that is not `planned`, and files that
  are missing, changed, of another size, badly described or of no material
- a hash in `materials/materials.provenance.json` that does not fit its file; it has those of
  the pictures, their descriptions and `credits.md`
