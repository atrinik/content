# Pictures of furniture, trees, rocks, columns, lamps, ships, stairs and more

`materials/objects/` has new pictures of what stands in the world, and `materials/object-kinds.json`
says which old picture gets which. Most were drawn from the [3D models](MODELS.md), for clients that
draw the world from pictures. Some come from changed copies of the models, so they can look different.
**No client draws them yet.**

## The table

`pictures` has the whole names of 2,069 old pictures, such as `bed_1a.111`. Each says

- `kind`: the new picture, a name in one of the lists in `materials/objects/`, such as `indoors.json`.
  Each name is in only one of them.
- `raised`: another one for a thing that stands higher than the ground, with `z` above 0. Only candles
  have it: the tall candlestick stands on the floor, the short one on a table.
- `doubled`: the one for a thing that the map doubles, with `draw_double` or `draw_double_always` (in a
  converted world `is_drawn_double`). Draw it **once**, in the place of the lower of the two old pictures: it has the
  full height already. Only walls and columns of the palace have it, mostly the same picture as in `kind`.
  The full block `wall_palace_37` has a low one in `kind`, for where the map does not double it. Without
  `doubled`, draw `kind` twice, as the old picture: the drum `stone-drum` becomes a pillar that way. No
  entry has both `raised` and `doubled`. A client that does not know this field must keep the old picture
  of every name that has it, or these walls would stand on top of themselves.
- `lowers`: how many pixels lower the top of the new picture is than that of the old one. Only the
  small tables have it. What stands on such a table comes down by as much.

`shows_nothing` has the whole names of 12 more. They are only the end of a board at the bow of a ship,
and the new bow is complete without them. A client that draws the new bow leaves them out. If it kept
the old picture, a small post would stand in the middle of the bow.

A picture that is not in the table stays as it is. A client ignores fields that it does not know. A
change of what a field means raises `version`. The form is
`schemas/object-kinds-v1/object-kinds.schema.json`.

## Which look a mixed thing gets

`materials/object-mixes.json` gives 117 old pictures of trees, rocks, reeds, ice, puddles, rims of pools,
broken walls and more two to six looks each. The names in `of` are kinds, as in `object-kinds.json`, and no old picture is in both tables. The form is
`schemas/object-mixes-v1/object-mixes.schema.json`. **No client uses it yet.**

Which look stands on a square follows from the square alone, so every client shows the same tree at
the same place, today and tomorrow.

The hash works with whole numbers of 64 bits without a sign; what runs over is cut off:

```text
mix(z) = z ^= z >> 30; z *= 0xbf58476d1ce4e5b9; z ^= z >> 27; z *= 0x94d049bb133111eb; z ^ (z >> 31)
hash   = mix(mix(mix(mix(seed) ^ level) ^ x) ^ y)
```

- `seed` is the entry's seed.
- `level` is the map's level: 0 on the ground, 1 for the one above, -1 for the one below.
- `x` and `y` are the square's place in the world, not in its map. For maps without a place in the
  world, such as the inside of a house, they are the square's place in the map. No client has tried
  this yet.
- Numbers below 0 are taken in two's complement: -1 is `0xffffffffffffffff`.
- A thing made of several pictures counts by the square of its foot.

The look: `r = hash mod (sum of all weights)`. Go through `of` in its order and add up the weights; the
first look at which the running sum is greater than `r` is the one.

So the seed, the order of the list and the weights stay as they are. If one of them changes, trees change
their look. If shares ever have to change, keep the sum at 100: then only some trees change, not nearly all.

In JavaScript:

```js
const u64 = (z) => BigInt.asUintN(64, z)
const mix = (z) => {
  z = u64((z ^ (z >> 30n)) * 0xbf58476d1ce4e5b9n)
  z = u64((z ^ (z >> 27n)) * 0x94d049bb133111ebn)
  return z ^ (z >> 31n)
}
const hash = (seed, level, x, y) =>
  [level, x, y].reduce((value, part) => mix(value ^ u64(BigInt(part))), mix(BigInt(seed)))
```

Values to test with, for seed 7 and the weights 34, 33, 33:

| Level | x | y | Hash | mod 100 | Look |
|---|---|---|---|---|---|
| 0 | 0 | 0 | `ea754efa14d2e45f` | 47 | second |
| 0 | 1 | 0 | `9b8af5ddc9f45b15` | 61 | second |
| 0 | 0 | 1 | `f0b7acdf31b1484f` | 35 | second |
| 0 | -1 | -1 | `52c4423977fa6175` | 69 | third |
| 0 | 24 | 0 | `92150ccf7c6f8f7d` | 29 | first |
| 0 | 1000 | 2000 | `f7abee67f4fd10e2` | 78 | third |
| 1 | 48 | 1656 | `d44165107c591eb4` | 32 | first |
| -1 | 48 | 1656 | `c562e5394dcc901a` | 22 | first |

## The pictures

2,264 pictures of 2,256 kinds are in 66 sheets:

| Sheet | What is in it |
|---|---|
| `indoors` | Furniture, chests, doors, torches and candles |
| `tables-and-seats`, `cupboards-and-desks`, `bookcases`, `beds-and-hearths` | More furniture: tables, chairs, couches, cupboards, desks, lockers, shelves, beds, hearths and kettles |
| `walls-and-kitchen`, `lights`, `ground-and-lava`, `pools-and-water-plants` | Counters, kitchen things and drains; fire bowls and torches; blood, ash, rubbish and lava; ponds and water plants |
| `carpets`, `carpet-ends` | Carpets and mats |
| `flags`, `wall-pictures`, `chains-fireplaces-floor` | What hangs on walls; dirt and signs on the floor; the wall of ponds |
| `wood-straw-barrels` | Straw, sacks, wood, barrels, crates, buckets, small chests, brooms and spider webs |
| `pots-and-tubs` | Jars, baskets, tubs, bowls, basins and cauldrons |
| `plants-and-shells` | Plants in pots, daffodils, thorns, bushes, pumpkins, shells and grey mushrooms |
| `fences`, `gates`, `doorways`, `signs`, `sign-posts` | Wooden fences, tall iron grates, gates, door frames, curtains and signs |
| `yard-and-camp`, `mine-and-lava`, `stone-and-iron` | Wells, tents, camp fires; mines and rails; forges, cells, levers and lids of sewers |
| `statues`, `busts`, `guns`, `wheel-sphere-arch` | Statues and busts, cannons, water wheels and arches |
| `portals`, `sparks`, `force-fields`, `water-fog` | Portals, exits, sparks, lightning and force fields; waterfalls and fog |
| `pool-edges`, `abyss-lava-edges`, `slabs-knots-rings-windows` | Rims of pools, edges of the abyss and of lava, slabs, patterns on floors, iron rings and windows |
| `large-stones-houses-statue`, `pillars-and-steps`, `bottles-and-dishes`, `graves-bones-lights` | Things that almost no map uses |
| `wooden-doors` | Shut wooden doors and the same doors open |
| `outdoors` | Trees, bushes, plants, mushrooms, rocks and fences |
| `firs`, `firs-and-snowy-trees` | Firs and spruces; autumn and blue firs, firs and trees under snow |
| `trees-leafy`, `trees-small-bare-old` | Trees with leaves; small, bare, dead and very old trees, stumps |
| `willow-and-burnt-trees` | Willows by the water, burnt trees and stumps, some under snow |
| `reeds` | Reeds: whole squares, sides, corners and thin places |
| `mushrooms-and-desert-plants` | Giant mushrooms, palms, cacti and rosettes |
| `columns-and-altars`, `fountain` | Columns, ruins, altars, shrines, ice and dripstone; fountains and their water |
| `boulders-and-crags` | Boulders, rocks, blue cave crags and rocks in snow |
| `puddles` | Puddles that a map has laid down. They stay in dry weather. The ground shows through them |
| `marks-and-eyes` | Arrows, wheels and a snowflake in the floor, stones that shoot, and eyes in the dark. On most maps the arrows and stones are hidden parts of traps, and hidden they stay. The old `.101` of these three have no direction; on purpose they show the picture of `.111` |
| `traps` | A saw, a needle, a bear trap, falling rocks, the faint sign of a flame on the floor, and its flames. See [below](#traps-stay-hard-to-see) |
| `broken-walls` | Broken walls between the whole walls of ruins. They stand, and a client draws them as pictures, as `materials/kinds.json` says |
| `broken-dark-walls` | The same between the whole dark walls |
| `palace-walls` | Walls, columns, corners, a low block and stained glass of the palace, in warm stone. They stand in the middle of their squares, not on the edges, so a client draws them as pictures too |
| `telescope-bird-angel` | A telescope, statues of a red bird, and the statue of an angel in white marble |
| `crystals-graves-bones` | Crystals, rubble in caves, graves, bowls of fire, bones and hanging skeletons |
| `fallen-creatures` | What is left of people, animals, goblins, golems and insects after a fight |
| `corrected-again` | A barrel, a keg, reeds, two anvils, a stone table and a coffin |
| `ship-and-more` | Rails, bows and ropes of ships, lamps, bones, branches and flowers |
| `ship-hull-and-masts` | Hull, deck, masts, sails, rigging, rudders and wheels of ships, and carts |
| `stairs-and-bridges` | Stairs, ladders, shafts and bridges |
| `ladders-down` | Ladders in shafts, turned |

More sheets will come, so read every list in the folder but `materials.provenance.json`. All have a relief and a half size. The lists have the same form as the one for [plants on the ground](GROUND_THINGS.md#the-pictures), `schemas/thing-kinds-v1/things.schema.json`,
and all rules there hold here too, such as never to mirror a picture.

- **The foot stands on the middle of the thing's square**, at the height of the ground plus the `z` of
  the thing. This also holds for what hangs on a wall or stands at the edge of its square: the picture
  has it in the right place already. An old picture ends 12 pixels below that middle.
- **A kind with several `variants`**, the large rock, the climbers and the twigs on walls: choose by the
  place on the map, so that a square looks the same each time.
- **`lies` is true for 422 kinds:** holes, shafts, stairs that go down, hull and deck of ships, carpets, stains, puddles, marks in the floor, the sign of a trap, rails,
  the edges of pools, lava and the abyss, loose bones, fallen creatures, small ruins, and all planks of bridges, also those with a ladder, a rail or a post. People walk on them, so draw them right after the ground. Drawn
  as standing things, they would cut off the feet of somebody who comes in from the north or west.
- **A soft shadow at the foot is part of the picture.** The long shadow of the sun, which the old trees
  have painted in, is not.

## Traps stay hard to see

**Before a trap goes off, nobody may see it more easily than with its old picture.** That holds for every later change too:
another picture, relief, light, outline, glow, a mark under the mouse, or a name on the map. A client draws a trap
only when the server sends it. It never shows what a map file says about a hidden one.

- `rune_fire.101` is a faint sign, and `fire.101` the flames when it has gone off. Those may be easy to see.
- The effect `firebreath` also starts with `fire.101`. Draw it as an effect, or these flames show there.

## What belongs together

- **Beds, couches, long benches, the hammock and the statue of the hero** take two squares, and each half is a picture
  of its own. The second one of most ends in `-part-2`.
- **Chests and doors:** change the closed and the open picture together or neither. In the name of a
  door is first the edge where its leaf stands, then where it looks.
- **Counters** and their flap (`door_bar1`) have the same wood, and **tall grates** (`grate1…`) the same thin bars.
- **Carpets are 1.6 % larger than their square,** so that no floor shows between two of them. Edges that lie flat end
  exactly at the border of theirs. So neither move nor trim them.
- **Light without a body:** portals, exits, sparks, lightning, force fields and fog are half see-through, and their
  relief is flat.
- **Not every movement goes round.** Gates, levers and the portcullis go one way and back, and `burnout` and `fire_trail`
  run once and stop.
- **The statue of the angel** goes by pictures of a creature, `angel_warrior.211` and `.251`. If the creature gets
  a look of its own some day, the statue has to keep this one.
- **The low wall of ponds,** `flagwall_short_brick1`, is in `materials/kinds.json` too, as `low-stone-edge`. A client that
  draws it as a wall keeps doing so, and takes the picture only where it could not.
- **Burning wall torches** have three moments. The old names `.111` to `.114` show the first, second,
  third and second, and so do `.171` to `.174`, so the animation keeps its speed. The flame is in the
  picture, and its light comes from the game.
- **Small tables are 8 pixels lower than the old ones.** In the maps, more than 100 things on such
  tables have a `z` that fits the old height, so with the new tables they would float. A client that
  draws the tables has to draw these things lower, by `lowers`, whatever their `sub_layer`. What hangs
  on a wall in the same square stays where it is. None of these things is in the area where new
  characters begin. The maps stay as they are, because Classic uses them too.
- **Ships are complete, so change them as a whole.** Hull and deck, the kinds that begin with `hull-`, are one
  model cut along the squares: the planks run on from one square to the next, and new pieces do not fit
  beside old ones. The wood of rails, masts and rigging goes with it.
- **Things on several squares** are one picture: the large cart, the large ice pillars, fountains, large rocks, some trees, wide
  beds, hearths, tents, cannons, water wheels, crossed hammers and the high waterfall, for example.
  Draw it from the one square that has the thing in the map; it is then in the middle of all its squares.
- **What moves has a picture for each moment**, so change all of them together. The water of the fountain has ten,
  `fountain_stream.101` to `.109` and `.10A`. The fire of a grave has two, `grave_fire_on.101` and `.102`. The trees `tree_a_03`, `_04`, `_07` and `_08`
  have four that look the same, the crystal `crystal_rune` has six, and they stand still.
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

- one of the two tables names an old picture that is not in the art, or a kind that is not there
- a kind is in more than one list, or no old picture gets it
- a name in `shows_nothing` is not in the art, or gets a picture as well
- an old picture is in both tables, a mix has the same look twice, or its weights are not
  100 together
- some looks of a mix lie and others stand
- an entry has both `raised` and `doubled`
- a picture lies outside its sheet, or its foot outside the picture
- a sheet is missing or has another size, a colour sheet has no alpha, or a hash in
  `materials.provenance.json` does not fit

A test also holds the looks of each mix in their order, so that no tree changes by accident.
