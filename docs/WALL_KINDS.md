# What old walls, rocks and roofs are made of

`materials/kinds.json` says for each old picture of a wall, rock or roof which shape and
material a client draws instead. Its form is `schemas/wall-kinds-v1/kinds.schema.json`.
Ground is not part of it.

## Finding a piece

1. Split the picture's name at its last dot: `wall_marble1.d.131-03` has the name
   `wall_marble1.d` and the ending `131-03`.
2. Find the family that lists the name under `pictures`, or under `except`. Names are
   whole, without wildcards, and each stands in one place only.
3. The fields of an exception replace those of its family. All others stay.
4. Look up the first three digits of the ending in the table that `sides` names.
   Blocks and rocks have no `sides`; for them the number says nothing.
5. Two more digits, as in `131-03`, are a dye from the family's `colours`. An ending like
   `131-c-01-03` has two of them: use the first. `00` is no dye. Such a dye replaces `dye`.

A client draws the old picture if the name or the number is not in the table, if it
cannot draw the shape, or if the material is `planned`, which means that it has no files
yet. It ignores fields that it does not know. A change of what a field means raises
`version`.

Turned, moved, scaled and see-through objects also stay pictures. That depends on the
object on the map, so the table does not say it.

## Shapes

South and east are the two front edges of a tile: front left (higher y) and front right
(higher x). Back, right, front and left are its corners as the viewer sees them.

| Shape | Form | `sides` says |
|---|---|---|
| `wall` | Stands inside its tile along edges, `thickness` tiles deep | the edges; none is a post in the front corner |
| `block` | Fills its tile | |
| `cut` | A block cut straight through, from one corner beside the missing one to the other, so that half the tile is left | the missing corner |
| `round` | A block whose missing corner is a quarter circle with a radius of one tile, around the opposite corner | the rounded corner |
| `rock` | Fills its tile; its form follows from the tiles around it | |
| `slope` | Low rock between high and low corners | the high corners |
| `roof` | Falls from `height` to `eave`; a strip covers the top of the wall behind a roof | which way it falls |
| `picture` | Stays a picture, for the reason in `why` | |

- **`height`** is in art pixels. A `wall`, `block`, `cut`, `round` or `rock` that the
  server sends as doubled is one storey high instead, which is 50. Slopes and roofs are
  never doubled.
- **`opening`** is a hole in a wall: `window` (glass in a wooden frame), `framed` (glass
  in a stone frame), `grille` (bars) or `open`.
- **`top`** is what stands on a wall: `battlements`. They are part of `height`.

Do not trust the numbers of the pictures. `111` is the south side of most walls, but the
east side of marble and fortress walls, except for one marble window.

## Materials and dyes

`cap` is what lies on top of a wall or block: another material, its `own` or `none`.
`worn` is a second material to mix in. `hip` is the width in picture pixels and the
brightness of the caps along the hips of a roof.

A material that is not `planned` has a file `materials/<name>.json` with its pictures,
their hashes and its colour on the map.

A dye multiplies the colour of a material, and the material's colour on the map too.

## Changing it

`python3 tools/validate_wall_kinds.py --check` is part of `tools/validate.py`. It fails on

- a picture that a map uses from the folders of walls, rocks and roofs (`FOLDERS` in the
  tool) and that the table does not name
- a picture that is named twice, or that is not in the art
- a number or dye of a piece in use that its family does not have
- a name of a material, dye or `sides` that does not exist or is never used
- a field that a shape needs and lacks, or `sides` that belong to another shape
- a material without files that is not `planned`, a planned one with files, and files that
  are missing, changed or of no material
