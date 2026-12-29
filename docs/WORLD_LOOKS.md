# What others see of worn items in the converted world

Others see what a character wears: the picture, its colours and that it is magical, but
never which item it is. This page says how the converted world holds that, for the server.
[Decision 0007](https://github.com/atrinik/server/blob/main/decisions/0007-play-one-area.md)
of the server, under "What others see", says why. [Figures](FIGURES.md) describes the
pictures.

## In the world

The definition `item_looks`, of the type `item_looks`, holds `figures/looks.json`:

| Field | Meaning |
|---|---|
| `colours` | Each has a `name`, its `group` (`dyes`, `metals` or `stones`) and a `colour` such as `#ae3029`. No two share a name |
| `pictures` | Each has a `picture` and its `parts`: at most two, in their order. A part has a `name` and up to four `colours`, by name, one for each of its areas. `takes` says for each number whether it takes `dye` or `metal`, see [Dyes](WORLD_DYES.md). It is missing if there is nothing to draw |

`picture` is the `image` of an item without the number at its end: `sword.101` is `sword`.
Several items share a picture, so the table goes by picture, and an item has no field of its
own for its look. This is also true of an item made at random, and of one that a player
already has.

- **Take the picture that the owner sees.** For an item that is not identified that is the
  one of its plain kind. An artifact can have a picture of its own, which would tell what
  the item is.
- **Empty `parts`** mean that there is nothing to draw, on purpose, such as for rings. The same
  goes for a picture that is not in the table: arrows, things to throw, rods and wands. If
  such an item is magical, others are still told of its magic, as a part without a name.
- **Nothing else counts.** Two items with the same picture look the same, whatever their name,
  quality, condition, curse, level or strength.
- An item uses at most four different colours in all. Dyes will replace them by number, in
  the order in which they first come.
- **Never rename or remove a dye**: an item keeps the names of its dyes. The check of
  [dyes](WORLD_DYES.md#what-must-not-change-any-more) stops whoever does, or moves an area.

## What players can choose

The definition `look_choices`, of the type `look_choices`, holds `figures/choices.json` with all
its fields but the `description` of a people, which only clients need: see [Pictures of people](FIGURES.md#what-players-can-choose).
[Decision 0011](https://github.com/atrinik/server/blob/main/decisions/0011-look-choices.md) of the
server says what it does with them. It needs only the numbers and `free_colours`; where that is
missing, only the values of the list can be chosen.

`looks` is new in the world. For each look that a new character can have, which is a definition of
the kind `player`, it has the definition as `look` and the number of its `people`. The people
follows from the race. A race without a people stops the converter.

The server reads the definition since version 1.63.0. Older ones ignore it.

### The barber of Brynknot

Rosalind Combe stands with her mirror in the house of
[Hilda Woolcott](WORLD_WEATHER.md#the-tailor-of-brynknot). She offers one service, `change_look`: a
new look for 50 copper, whatever changes, and the first one for nothing. That is two offers with
the condition `has_chosen_look`, so everybody sees one. Whoever cannot choose anything
hears why (`can_choose_look`) and gets no window. By now all peoples can choose. Servers before
v1.63.0 know neither, so **they do not start with this world**.

Whoever steps up to the mirror from the east gets a line about it. That is a
[trigger](WORLD_TRIGGERS.md) on the tile before it. The mirror does nothing else.

The room is small, and no check sees whether a curtain can still be reached. The mirror blocks
its tile; people do not, as everybody walks through each other. The bedroom's curtain, at
-4,1668, can only be reached from -3,1668. So nothing that blocks movement may be on that tile.

The owner chose her name, place and words, and the price. She is in `barber` and `things` of
`tools/world_conversion/newcomers.json`, and her service in `trade.json`. If the price or what
can be chosen changes, check her words; a test holds the price.

## Magic

The world has no field for the magic that others see, because an item can become magical in
the server, by an enchantment made at random. The rule:

1. An item is magical if it has `is_magical`, or an `enchantment` that is not 0, also below 0.
   Otherwise it shows `none`.
2. Take the highest of `attack.fire`, `attack.cold` and `attack.electricity`. If it is above 0,
   the item shows `flames`, `frost` or `sparks`. If two are equal, the first in this order counts.
3. Any other magical item shows `gleam`, whatever else it does or protects from.

## People with looks of their own

Classic draws all its guards alike, and many thelra as humans. `tools/world_conversion/faces.json`, kept
by hand, gives them looks of `figures/people.json`, which the owner has approved. The maps of this
repository don't change.

- **37 thelra** (`own`) have an animation each, such as `thelra_teldach`. The table names their
  map, the square on it, the definition and the name there, which is empty if they have none.
- **Guards** (`groups`), but only those of the definition `guard`, have five faces: `guard` as always, and `guard_2` to `guard_5`. The number of the
  face in the list, counted from 0, is `(x + y) mod 5`, with the square on their old map. So a guard keeps the
  face as long as the place stays, and two guards beside each other in a row look different.
- **`women`** says which faces are those of women. Whoever gets one has `is_female`, and not `is_male`.
- **`men`** are guards with a name whom talks call "he" or who have the name of a man. `instead` says which
  face they get if their place gives that of a woman.
- **`nameless`** are the names that any guard can have. A guard with a name that is in neither list stops
  the conversion, so that nobody becomes a woman by accident.
- A guard whose map gives an animation already keeps it. A thelra in the table gets the look of the table.

`image` is the old picture, the same as in `people.json`, for clients that do not have the new ones.
The conversion stops if somebody in the table is no longer there, is there twice, or has a look that is not in
`people.json`. After moving or renaming one of them on a map, change the table too. `faces` in the
report counts how many people have each look.

## In the report

`looks` in the report lists:

- `definitions`: each item that can be worn or held, with its `kind`, its `picture`, its `look`
  in one line, what each of its colours `takes`, and its `magic`. The look is the one that it
  has once it is identified. If it is empty, `why` gives the reason.
- `others`: the same for things in the maps, talks and shops that show something else than
  their definition, with their places.
- `only_special`: the looks that only special items have, with those items. Special is an
  artifact, or a thing at a place, with a look that no plain item has.

A thing with `becomes_artifact` is listed as it is before it becomes that artifact. The
artifact has a line of its own.

## What only special items look like

Whoever knows the content can tell such an item by its look once it is identified. The owner
decided that this is fine, but it should not happen unnoticed. So the list `only_special` in
`tools/world_conversion/looks.json` names these looks, and the conversion stops if the list is
not exact. If yours is new, either choose a look that a plain item has as well, or add it to
the list.

## Adding items

- **A new picture** of an item that can be worn needs a line in `figures/looks.json`, which may
  be `[]`. Without one, both `tools/validate.py` and the conversion stop. Then run
  `python3 tools/validate_dyes.py --add`, also after adding an item with an old picture.
- **A new kind** of item that can be worn goes into `worn` in
  `tools/world_conversion/looks.json`, or into `without_look` with the reason. A test finds
  one that is missing.
