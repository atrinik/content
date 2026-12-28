# Pictures of furniture, doors, plants, trees and rocks

`materials/objects/` has new pictures of what stands in the world, and `materials/object-kinds.json`
says which old picture gets which. They were drawn from the [3D models](MODELS.md), for clients that
draw the world from pictures. Some come from changed copies of the models, so they can look different.
**No client draws them yet.**

## The table

`pictures` has the whole names of 217 old pictures, such as `bed_1a.111`. Each says

- `kind`: the new picture, a name in `indoors.json` or `outdoors.json`. No name is in both.
- `raised`: another one for a thing that stands higher than the ground, with `z` above 0. Only candles
  have it: the tall candlestick stands on the floor, the short one on a table.
- `lowers`: how many pixels lower the top of the new picture is than that of the old one. Only the
  small tables have it. What stands on such a table comes down by as much.

A picture that is not in the table stays as it is. A client ignores fields that it does not know. A
change of what a field means raises `version`. The form is
`schemas/object-kinds-v1/object-kinds.schema.json`.

## The pictures

170 pictures of 164 kinds are in two sheets: `indoors.png` with furniture, chests, doors, torches and
candles, and `outdoors.png` with trees, bushes, plants, mushrooms, rocks, fences and grates. Both have a
relief and a half size. The lists have the same form as the one for
[plants on the ground](GROUND_THINGS.md#the-pictures), `schemas/thing-kinds-v1/things.schema.json`,
and all rules there hold here too, such as never to mirror a picture.

- **The foot stands on the middle of the thing's square**, at the height of the ground plus the `z` of
  the thing. This also holds for what hangs on a wall or stands at the edge of its square: the picture
  has it in the right place already. An old picture ends 12 pixels below that middle.
- **A kind with several `variants`**, the large rock and the climbers: choose by the place on the map, so
  that a square looks the same each time.
- **A soft shadow at the foot is part of the picture.** The long shadow of the sun, which the old trees
  have painted in, is not.

## What belongs together

- **Beds and long benches** take two squares, and each half is a picture of its own. The second one ends
  in `-part-2`.
- **Chests and doors:** change the closed and the open picture together or neither. In the name of a
  door is first the edge where its leaf stands, then where it looks.
- **Burning wall torches** have three moments. The old names `.111` to `.114` show the first, second,
  third and second, and so do `.171` to `.174`, so the animation keeps its speed. The flame is in the
  picture, and its light comes from the game.
- **Small tables are 8 pixels lower than the old ones.** In the maps, more than 100 things on such
  tables have a `z` that fits the old height, so with the new tables they would float. A client that
  draws the tables has to draw these things lower, by `lowers`, whatever their `sub_layer`. What hangs
  on a wall in the same square stays where it is. None of these tables is in the area where new
  characters begin. The maps stay as they are, because Classic uses them too.

## Credit and release

`materials/objects/COPYING` says how to credit the pictures, and `credits.md` there names the sources of
each kind. They are part of `atrinik-content-<version>-materials.tar.gz`.

`python3 tools/validate_wall_kinds.py --check`, part of `tools/validate.py`, fails if

- the table names an old picture that is not in the art, or a kind that is not there
- a kind is in both lists, or no old picture gets it
- a picture lies outside its sheet, or its foot outside the picture
- a sheet is missing or has another size, a colour sheet has no alpha, or a hash in
  `materials.provenance.json` does not fit
