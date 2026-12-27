# 3D models of things

`models3d/` has 60 models of furniture, doors, chests, lights, plants and stones, and a table that
says which of today's pictures each one stands for. **Nothing in the game draws them yet.** They
are for the web client. Tilewright's renderer (`tilewright-renderer`) reads all of them from 1.88.0
on; older versions refuse 16.

## Files

| File | What it is |
| --- | --- |
| `models/NAME.twmodel` | The models |
| `pictures/goods.png`, `pictures/plants.png` | The two pictures that they share |
| `models.tsv` | Which model stands for which picture |
| `CREDITS.md` | The sources of every model, and what was changed |
| `COPYING` | The licence, CC BY 4.0, and how to credit them |
| `SHA256SUMS` | Checksums of the models, the pictures and `CREDITS.md` |

Four models have no picture today and are free to use: `table_long`, `bench` (without a back),
`mug` and `banner`.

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
mushrooms work the same way.

- **Beds and the long bench** cover two squares but are one model. The line of the first half, such
  as `bed_1a`, draws it, and the second half, `bed_1b`, draws nothing.
- **Doors** stand on the south or the east edge of their square. An open door is the same model,
  swung about its hinge. The models have no frame.
- **Chests** have the movements `open` and `close`.
- **Wall shelves and torches** hang on the wall behind them, as high as in today's pictures.
  **Climbers** hang on the outer face of the wall in their own square.
- **Corners of fences and grates** are two straight models. The stone post of the grate has none.
- **Torches and candles** have no flame. The light and the flame come from the game.

The blue of `plant_flower9` is a proposal that the owner has not approved yet.

## Release

Each release has the whole folder as `atrinik-content-<version>-models3d.tar.gz`. While nothing in
it changes, the file has the same bytes in every release, unless the release uses another version
of tar or gzip.

## Changing it

The models and the table are made elsewhere and come here finished, together with
`tools/check_models.py`, which checks them. Copy all of them unchanged, and do not edit them here.

`python3 tools/validate_models.py --check` is part of `tools/validate.py`. It runs that tool, and
fails on

- a file that is missing or not known, or a model, a picture or `CREDITS.md` that is changed
- a model that is not whole, or whose picture is missing
- a model with another licence, author or source than `CREDITS.md` says
- a picture that holds more than a picture
- a line of the table whose model does not exist, whose dye, turn or pose does not fit it, or that
  has a place, `line` or `use` that cannot be read
- a picture or an archetype in the table that `arch/` does not have, or an archetype that cannot
  show the picture

So whoever renames one of these pictures or archetypes needs a new table, too. The table itself has
no checksum: the check does not notice a wrong place or a line that is gone. It also does not look
at bones and movements. The renderer refuses a model where these are wrong.
