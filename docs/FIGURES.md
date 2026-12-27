# Pictures of people

`figures/` has the finished pictures of a man and a woman, with hair, plain clothes,
armour and weapons. `looks.json` says which pieces show an item, and `outfits.json` which
skin, hair and clothes a player has. The web client draws them. `choices.json` says what players
can choose instead.

## Files

Each body has a folder with four figure files: `<body>.figure.json` and
`<body>.half.figure.json`, and the same two for [sitting](#sitting) with `.sit` after the name
of the body. A figure file says how the pieces go together: the actions and
their timing, where each piece is worn, which parts of it can be dyed, and where each
frame lies in the pictures. Its form is `tilewright.figure/1`, which the renderer
describes in its own `docs/FIGURES.md`.

It names its pictures, which lie beside it. Take the names from there. Each sheet has two:

- `color`: the piece as it is drawn. Gear is grey where it can be dyed. Bodies, hair and
  plain clothes have colours of their own, which a dye replaces.
- `guide`: numbers, not colours. Red is the area of a dye, green is the depth, which
  says what covers what. Read it without any colour correction, or dyes and depths shift.

`pixels` is how many pixels of the picture make one of the game: 2 in the whole size, so it is drawn at
half its size, and 1 in the half size, for a view from far away. Both have the same
actions and pieces. Only a loop may show nothing but its first frame in the half size, for as
long as the whole loop takes, because nobody sees somebody breathe from so far away.

Three pieces are only in one of the bodies: the man has `forearms` and `hands`, the woman
has `gloves`.

Some pieces are stand-ins that the `instead` of another piece names. Most show the same
pictures at another depth: `cloak_over` is a cloak that lies over a robe. `hair_low` has
pictures of its own, hair that fits under a helmet. The renderer chooses stand-ins by
itself, so a list of what somebody wears never names them.

## Walking and running

The figure files say how long each frame of an action lasts, but not how far somebody
gets. The feet stand still on the ground if one round of the action covers this way:

| Action | Tiles in one round |
| --- | --- |
| `walk` | 0.8 |
| `run` | 3.4 |

So choose the frame by the way somebody has come, not by the time. At the same part of a
round the same foot is in front in both actions. Keep that part when changing from one to
the other.

## Sitting

`<body>.sit.figure.json` and `<body>.sit.half.figure.json` have the actions of sitting. They are
files of their own so that nobody loads them where nobody sits. Each is complete in itself, with
all pieces of the other files at the same places and with the same areas for dyes. So the same
list of what somebody wears fits both. What somebody holds goes down with them and then lies
beside them on the ground.

| Pose | What it looks like | Man | Woman |
| --- | --- | --- | --- |
| 1 | legs crossed | yes | |
| 2 | kneeling, sitting on the heels | yes | yes |
| 3 | one leg crossed, the other knee up | yes | |
| 4 | both legs to the side | | yes |
| 5 | both legs to the other side | | yes |
| 6 | both knees up | | yes |

| Action | What it shows | Man | Woman |
| --- | --- | --- | --- |
| `sit_<pose>` | sitting down into that pose, once | `sit_1`, `sit_2` | `sit_2` |
| `sit_1_3` | the last three frames of sitting down into pose 3, after the first five of `sit_1` | yes | |
| `turn_<from>_<to>` | changing the pose, once | `turn_1_3`, `turn_3_2` | `turn_2_4`, `turn_2_5`, `turn_4_6` |
| `rest_<pose>` | sitting there and breathing, a loop | 1, 2, 3 | 2, 4, 5, 6 |
| `sit`, `rest` | the same as those of the basic pose: 1 for the man, 2 for the woman | yes | yes |

Some poses need two or three actions, one after the other. These frames, counted from 0, are
the way down:

| Body, pose | Sitting down |
| --- | --- |
| man 1 | `sit_1` 0-7 |
| man 2 | `sit_2` 0-7 |
| man 3 | `sit_1` 0-4, `sit_1_3` 0-2 |
| woman 2 | `sit_2` 0-7 |
| woman 4 | `sit_2` 0-6, `turn_2_4` 1-3 |
| woman 5 | `sit_2` 0-6, `turn_2_5` 1-3 |
| woman 6 | `sit_2` 0-6, `turn_2_4` 1-2, `turn_4_6` 0-3 |

The server says how long sitting down takes. So spread all frames of the way evenly over that
time, instead of using their own lengths.

For the way back, and for standing up, show the frames in the opposite order. **The client
chooses the pose** and when to change it. The server only says that somebody sits, and the pose
means nothing in the game.

## Points of weapons

Ten weapons say where they are held and where they end, for effects such as a burning blade:
`points` in their art has `grip` and `tip` for every action, facing and frame. The renderer gives
them as `weapon.grip` and `weapon.tip`, and those of the bow as `bow.grip` and `bow.tip`, because
the bow has a place of its own.

| Shape | `grip` | `tip` |
| --- | --- | --- |
| `sword`, `sword_great`, `dagger` | middle of the handle | point of the blade |
| `axe`, `mace`, `hammer` | middle of the handle | top of the head, in line with the handle |
| `staff` | middle of the handle | top end, not the foot |
| `spear`, `halberd` | middle of the handle | the point |
| `bow` | middle of the handle, in the left hand | end of the limb that is the upper one when standing |

Each entry is `[x, y, front]`, in pixels of the box of that file; the half size has numbers of its
own. `front` is 0 where the body in plain clothes, with its hair, lies clearly before the point,
and otherwise 1. The hand that closes around the handle does not count, and neither do armour, robe,
cloak and shield. So a point with 1 can still be covered by them. When somebody sits
down, the points go to the ground with the weapon.

## What items look like

`figures/looks.json` has a line for the picture of every item that can be worn or held,
without the number at its end: `sword.101` is `sword`.

```json
"chainmail": [["shirt", "steel", "walnut"]],
"plate_mail": [["plate", "silver", "steel", "walnut"], ["pauldrons", "silver", "steel"]],
"whip": []
```

- Each part is a name and then its colours. `colours` has them in three groups, `dyes`,
  `metals` and `stones`; each name is in only one of them.
- If `bodies` has the name for the body, it is a role, and the body has its own pieces for
  it: each line there is a piece and, for each of its areas, the number of the part's
  colour, counted from 0. Look here first, since `shirt` is a role and a piece.
- Any other name is a piece of the figure file, with one colour for each of its areas.
- `[]` shows nothing, on purpose: rings, belts, and what no piece comes near.

What an item shows replaces the plain clothes at the same place. If two worn items show a
piece at the same place, draw only one: a cloak before armour, and leg armour before
boots. A few kinds of items are not in the list: arrows and things to throw, rods, horns, wands and quivers. Show nothing
for them, or for any other picture without a line.

Many old pictures have no piece of their own and get the nearest one. A trident, for
example, is a spear.

An item has at most two parts and four different colours. The new server gets these lines
with the converted world: see [What others see](WORLD_LOOKS.md).

## What players look like

`figures/outfits.json` has skins with the hair that goes with them, and 16 outfits for
each body: the pieces and a dye for each of their areas. `areas` says what the areas are.
These names are pieces, never the roles of `looks.json`. Its `dyes` are those of `looks.json`
without the special ones, which only players use. The `colour` of the skin dyes the
body, and the colour of the hair dyes the piece `hair`.

The name of a player picks from these lists, so everybody sees the same:

1. Take the UTF-8 bytes of the name in lower case and make their FNV-1a number of 32 bits:
   start with `0x811C9DC5`, and for each byte xor it, multiply by `0x01000193` and keep 32
   bits.
2. The skin is the number modulo the length of `skins`. Divide the number by that length,
   without the rest.
3. The hair is the number modulo the length of the skin's `hair`. Divide by that length in
   the same way.
4. The outfit is the number modulo the length of the body's `outfits`.

All places count from 0. To test:

| Name | Number | Skin | Hair | Outfit |
| --- | --- | --- | --- | --- |
| Ingrid, a woman | 827063334 | porcelain | blond | 9 |
| Borin, a man | 4089420443 | dark | black | 14 |
| Ásta, a woman | 1872476765 | dark | black | 4 |

**Never change the order or the length of these lists**, or players look like somebody
else. A colour may change; it changes for everybody who has it.

In both files, a change of what a field means raises `version`.

## What players can choose

`figures/choices.json` says which body, skin colour, hair colour, hair style and highlights a
character can have. [Decision 0011](https://github.com/atrinik/server/blob/main/decisions/0011-look-choices.md)
of the server says why it is made this way. **The game does not use the list yet.** Its form is
`schemas/look-choices-v1/choices.schema.json`.

Characters hold only numbers: that of an option, and that of the value chosen there. What
nobody has chosen is missing, and then the look follows from gender and name as above.

| Part | What it has |
| --- | --- |
| `options` | What can be chosen: `number`, `name`, `kind`, and all `values`, also those that nobody is offered |
| `values` | `number`, `name`, and what the kind needs |
| `peoples` | `number`, `name`, and the `race` of the characters that belong to it |
| `bodies` of a people | For each value of the option `body` the folder with its `figure`, and its `own` shapes, which it has where nothing was chosen |
| `animations` of a people | The body that goes with an animation where none was chosen |
| `offers` of a people | For each option the values that it can choose, in the order on the screen |

The kinds of options:

| `kind` | What a value has | What the option has |
| --- | --- | --- |
| `body` | nothing more | `coloured_by`: the option with the colour of the body |
| `colour` | `colour` | `free_colours`: whether any other colour can be taken as well. Only then it may have no values |
| `shape` | `shape`: the name of the piece in the figure files | `coloured_by`: the option with the colour of all its areas. `areas`: what the areas of each shape in the list are, in their order; the first is number 1 |
| `areas` | `areas`: the numbers of areas that take another colour | `on`: the option with these shapes. `coloured_by`: the option with the other colour |

More kinds may come. A reader skips an option of a kind that it does not know.

- **0 is none, and chosen**: a bald head. It is no value of the list, but an offer can have it.
- **A number belongs to its option.** 2 is `porcelain` as a skin and `black` as a hair colour. A
  name is also there only once in its option, but `brown` and `honey` are skins and hair colours.
- **The names are also for the screen**: `ice_blue` is "Ice blue".
- **A hair style** replaces `hair` at the same place. It has four areas, and so has the one for
  under a helmet, whose name ends in `_low`: that is the `instead` of the style and no value.
  Today's `hair` and `hair_low` keep their single area.
- **Highlights** need two options: `highlight_colour`, and the way they lie in the hair, such as
  streaks or tips. The way comes later, as an option of the kind `areas`: streaks would be the
  areas 2 and 4. All areas have the hair colour unless a way and a highlight colour are
  chosen. 0 as the way is no highlights, for whoever wants to be rid of them. The highlight
  colour is not offered before the way is, and shows only on the hair styles of the list.
- **Ten hair styles have their numbers, but nobody is offered one yet**, because their pictures are
  not here. A bald head is not offered before they are, or nobody could get hair again.
- **Dwarves and thelra** have their numbers and are offered nothing until they have bodies.

### Numbers are for ever

`figures/choices_kept.json` has every people, option and value that was once released: peoples
with their race, options with their kind and what they colour, values as `option.value`, with
their shape or areas. A number that is gone or means something else would change characters, so
the check stops. After adding something, run

```sh
python3 tools/validate_choices.py --add
```

It only adds, and it adds nothing if an old line does not fit. Never edit an old line by hand.
What is offered, the order, and the tone of a colour may change. A new tone changes everybody who
has it. What shall not be chosen any more leaves the offers and stays in `values`.

## Credit and release

`figures/COPYING` says how to credit the pictures, and `figures/credits.md` lists the
sources. Each release has the whole folder as `atrinik-content-<version>-figures.tar.gz`.
While nothing in it changes, the file has the same bytes in every release, unless the
release uses another version of tar or gzip.

## Changing it

`python3 tools/validate_figures.py --check` is part of `tools/validate.py`. It fails on

- a picture that is missing or has another size than its figure file says
- a frame that is not inside its picture or not inside the box of the figure
- an action without all eight directions, or with too many or too few frames
- a point without all eight directions, with too many or too few frames, or with other
  numbers than a place and a `front` of 0 or 1
- `pixels` that is not 2 in the whole size and 1 in the half size
- a whole and a half figure file that differ in more than their pictures, sizes, the
  places of their frames and points, and loops that stand still in the half size; `front` is
  the same in both
- a figure file for sitting with other pieces than the one for standing, or that only one of
  the bodies has
- a file that no figure file names

It does not read the pictures beyond their size, and it does not check every rule of the
form. The renderer refuses a figure file that breaks the others.

`python3 tools/validate_looks.py --check` is part of it too. It fails on

- an item that can be worn and has no line, or a line that belongs to no such item
- a piece that a body does not have, or a stand-in
- a number of colours that does not fit the areas, or a colour that is not in the list
- two pieces at one place, or a role or piece that differs between the bodies
- an outfit that does not have exactly the pieces and areas that `areas` names

A test keeps the lists for the players as they are.

`python3 tools/validate_choices.py --check` is part of it too. It fails on

- a number of `choices_kept.json` that is gone or means something else, or a new one that is not
  in there
- a number, name, race or shape that is there twice, or a value that does not fit its kind
- a people that is offered something without having every body
- a style that is offered although one of the bodies lacks its picture, the one for under a
  helmet included, or that has another number of areas than the list says
- a colour or a way that is offered although nothing shows it
- a bald head, or no way, that is offered without anything else, and a way without 0
- highlights with other colours or numbers than the hair
- a skin or hair colour of `outfits.json` that is missing, has another tone or is not offered
- a look of a new character without a people, or with the body of the other gender, and an
  animation that does not exist

`drawn_but_not_offered` in its report names the styles that could be offered now.
