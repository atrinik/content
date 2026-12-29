# 3D models of things

`models3d/` has 164 models of furniture, doors, chests, lights, plants, stones, bones, parts of
ships and creatures, and tables that say which of today's pictures each one stands for. **Nothing in the game
draws them yet.** They are for the web client. Tilewright's renderer (`tilewright-renderer`) reads
all of them from 1.88.0 on; older versions refuse 22.

316 of the pictures in the table also have a new picture, drawn from these models or changed copies of them, in
[`materials/objects/`](OBJECT_PICTURES.md). It is for clients that draw the world from pictures.

## Files

| File | What it is |
| --- | --- |
| `models/NAME.twmodel` | The models |
| `pictures/goods.png`, `pictures/plants.png`, `pictures/more.png`, `pictures/beasts.png` | The four pictures that they share. The last one is for creatures |
| `models.tsv` | Which model stands for which picture |
| `creatures.json` | Which model stands for which [creature](#creatures) |
| `CREDITS.md` | The sources of every model, and what was changed |
| `COPYING` | The licence, CC BY 4.0, and how to credit them |
| `SHA256SUMS` | Checksums of the models, the pictures and `CREDITS.md` |

Seven models have no picture today and are free to use: `table_long`, `bench` (without a back),
`mug`, `banner`, `lamp_post_panes`, `lamp_hanging_panes` and `lamp_wall_round`.

## The table

`models.tsv` has a line for each picture name and direction, with tabs between the columns. A
thing whose direction chooses its picture follows the line of that picture. A picture that is not
in the table has no model yet and stays as it is.

| Column | Meaning |
| --- | --- |
| `picture` | Today's picture, such as `bench2.111` |
| `archetypes` | The archetypes that can show it, by their own picture or by their animation |
| `model` | The name of the model, or `-`: draw nothing, because another line does it |
| `dye` | Red, green and blue (0 to 255) for dye area 1. `-`: no dye, the model has its own colour |
| `turn` | Which way its front looks, in degrees clockwise: 0 north, 90 east, 180 south, 270 west |
| `east`, `south`, `up` | Where the foot of the model stands, counted from the middle of the thing's square on the floor. 1 is one side of a square |
| `pose` | Only for chests: 0 is shut, 6 is open |
| `line` | Whether it gets the thin dark outline. Grass, flowers, small mushrooms and climbers get none |
| `use` | `both`: draw all lines of this picture. `one of`: choose one of them. `-`: it has only this one |
| `note` | What else to know |

**Never leave out the dye.** Some pictures differ only by it: `bench2` and `bench3` are both
`bench_padded`, the red one without a dye and the brown one with `84 50 28`. Beds, flowers and
mushrooms work the same way. The low flower cushions are one model in three colours: red without a
dye (`plant_flower14`), cream (`plant_flower11`) and blue (`plant_flower13`).

- **Beds and the long bench** cover two squares but are one model. The line of the first half, such
  as `bed_1a`, draws it, and the second half, `bed_1b`, draws nothing.
- **Doors** stand on the south or the east edge of their square. An open door is the same model,
  swung about its hinge. The models have no frame.
- **Chests** have the movements `open` and `close`.
- **Wall shelves and torches** hang on the wall behind them, as high as in today's pictures.
  **Climbers** hang on the outer face of the wall in their own square.
- **Corners of fences and grates** are two straight models. The stone post of the grate has none.
- **Torches and candles** have no flame. The light and the flame come from the game.
- **Lamps** have bright glass, but no light of their own: the light, its colour and the glow come
  from the game. The glass is also bright where the lamp does not burn, as in `lamp_wall.110`.
- **Rails of ships** stand on the edges of their square and look away from the ship. A corner is
  three lines, two rails and a post.
- **The bow** has a piece for each side and a tip: `ship_bow_side_2` for starboard, `ship_bow_side`
  for the other side. The pictures that show only the end of a board beside them have the model `-`.
- **Furled sails** hang high above their square, where the yard is today. A height that the map
  gives them (`z`) comes on top.
- **Ropes** of a tied ship are three pictures: the bollard, the rope with its high end at the ship,
  and the rail with an opening. The part of the rope that lies over that rail is not there.

## Creatures

`creatures.json` says which creature is drawn as which model, by the name of its animation: 97
creatures and 73 models so far. Its form is `schemas/model-creatures-v1/creatures.schema.json`.

| Field | What it says |
| --- | --- |
| `model` | The name of the model |
| `dyes` | Red, green and blue for each dye area: for the rat fur and eyes. Empty: no dye, the model has its own colours |

- **Movements:** `idle`, `walk`, `strike` for an attack, `hurt`, and `fall` for a death. The rat, the
  skeletons, the wolf, the dog, the deer, the horse, the ghoul, all orcs, the
  hobgoblin, the ogre, the ettin, the giants, the minotaur, the cyclops, the demon in armour, the kobolds,
  the goblin, the gnoll and the imp also have `run`.
  How far a round of walking or running goes is in the model itself.
- **Two points** of each creature move with it: `head`, and `hit`, where a hit shows.
- [Figures](FIGURES.md#creatures) have a list of their own. Its colours differ on purpose, because the
  light is already in those pictures, while a model gets its light when it is drawn.

## Release

Each release has the whole folder as `atrinik-content-<version>-models3d.tar.gz`. While nothing in
it changes, the file has the same bytes in every release, unless the release uses another version
of tar or gzip.

## Changing it

The models and the table are made elsewhere and come here finished. Copy them unchanged, and do not edit
them here. `tools/check_models.py` checks them. Its first version came with them; now it is changed here,
for example when models are made from a new pack.

`python3 tools/validate_models.py --check` is part of `tools/validate.py`. It runs that tool, and
fails on

- a file that is missing or not known, or a model, a picture or `CREDITS.md` that is changed
- a model that is not whole, or whose picture is missing
- a model with another licence, author or source than `CREDITS.md` says. A source that is not CC0 1.0 has
  to be named there with its address
- a picture that holds more than a picture
- a line of the table whose model does not exist, whose dye, turn or pose does not fit it, or that
  has a place, `line` or `use` that cannot be read
- a picture or an archetype in the table that `arch/` does not have, or an archetype that cannot
  show the picture

`python3 tools/validate_creatures.py --check` is part of it too, and checks `creatures.json`: see
[Pictures of people and creatures](FIGURES.md#changing-it).

So whoever renames one of these pictures or archetypes needs a new table, too. The table itself has
no checksum: the check does not notice a wrong place or a line that is gone. It also does not look
at bones and movements. The renderer refuses a model where these are wrong.
