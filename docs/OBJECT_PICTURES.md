# Pictures of furniture, plants, rocks, lamps, ships, stairs and more

`materials/objects/` has new pictures of what stands in the world, and `materials/object-kinds.json`
says which old picture gets which. Most were drawn from the [3D models](MODELS.md), for clients that
draw the world from pictures. Some come from changed copies of the models, so they can look different.
**No client draws them yet.**

## The table

`pictures` has the whole names of 396 old pictures, such as `bed_1a.111`. Each says

- `kind`: the new picture, a name in `indoors.json`, `outdoors.json`, `ship-and-more.json` or
  `stairs-and-bridges.json`. Each name is in only one.
- `raised`: another one for a thing that stands higher than the ground, with `z` above 0. Only candles
  have it: the tall candlestick stands on the floor, the short one on a table.
- `lowers`: how many pixels lower the top of the new picture is than that of the old one. Only the
  small tables have it. What stands on such a table comes down by as much.

`shows_nothing` has the whole names of 12 more. They are only the end of a board at the bow of a ship,
and the new bow is complete without them. A client that draws the new bow leaves them out. If it kept
the old picture, a small post would stand in the middle of the bow.

A picture that is not in the table stays as it is. A client ignores fields that it does not know. A
change of what a field means raises `version`. The form is
`schemas/object-kinds-v1/object-kinds.schema.json`.

## The pictures

335 pictures of 327 kinds are in four sheets: `indoors.png` with furniture, chests, doors, torches and
candles, `outdoors.png` with trees, bushes, plants, mushrooms, rocks, fences and grates,
`ship-and-more.png` with parts of ships, lamps, bones, branches and flowers, and
`stairs-and-bridges.png` with stairs, ladders, shafts and bridges. All have a relief and a half size. The
lists have the same form as the one for [plants on the ground](GROUND_THINGS.md#the-pictures), `schemas/thing-kinds-v1/things.schema.json`,
and all rules there hold here too, such as never to mirror a picture.

- **The foot stands on the middle of the thing's square**, at the height of the ground plus the `z` of
  the thing. This also holds for what hangs on a wall or stands at the edge of its square: the picture
  has it in the right place already. An old picture ends 12 pixels below that middle.
- **A kind with several `variants`**, the large rock, the climbers and the twigs on walls: choose by the
  place on the map, so that a square looks the same each time.
- **`lies` is true for 24 kinds:** holes, stairs that go down, shafts without a ladder, and bridge planks
  without a rail. People walk over them, so draw them right after the ground, below everybody's feet.
  For what stands, such as a ladder or a rail, it is false, and also for the shaft whose
  lid is pushed aside.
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
  on a wall in the same square stays where it is. None of these things is in the area where new
  characters begin. The maps stay as they are, because Classic uses them too.
- **Ships are not complete yet.** Rails, bow, furled sails, bollards and ropes are new. Hull, deck,
  masts, short sails, steering wheels and rigging keep their old pictures. They fit in shape and place,
  but the new wood is a calmer brown, and `tackelage_*_low` still has a piece of the old rail in it.
- **A rope to the land** takes three squares: the bollard with the rope (`bollard_tied_*_1`), the rope,
  and the open rail.
- **Stairs that go up** have two halves on two squares: `stairs_stone_up` is the lower one, and
  `stairs_stone_up2` the upper one. In the name of a kind is the side where its low end is.
- **Holes are complete.** What lies below the ground is drawn into the picture, and nothing reaches out of
  the square. So no hole has to be cut into the ground.
- **The planks of `bridge_wood_EW.101` and `bridge_wood_NS.101`** are a floor, not things: see
  [Ground](GROUND_MATERIALS.md). The boards of the bridges here have the same direction and nearly the same
  colour, but they do not run on from one to the other.
- **Lamps:** the bright glass is in the picture, and its light comes from the game. The iron lamps on walls
  also have a picture for not burning.

## Credit and release

`materials/objects/COPYING` says how to credit the pictures, and `credits.md` there names the sources of
each kind. They are part of `atrinik-content-<version>-materials.tar.gz`.

`python3 tools/validate_wall_kinds.py --check`, part of `tools/validate.py`, fails if

- the table names an old picture that is not in the art, or a kind that is not there
- a kind is in more than one list, or no old picture gets it
- a name in `shows_nothing` is not in the art, or gets a picture as well
- a picture lies outside its sheet, or its foot outside the picture
- a sheet is missing or has another size, a colour sheet has no alpha, or a hash in
  `materials.provenance.json` does not fit
