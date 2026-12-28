# Pictures of people and creatures

`figures/` has the finished pictures of a man, a woman, a dwarf man, a thelra man and a thelra woman, with ten hair styles, their
streaks, tips and shadows, seven beards, plain clothes, armour and weapons. `looks.json` says which pieces
show an item, and `outfits.json` which skin, hair and clothes a player has. The web client draws
them. [Children and teens](#children-and-teens) have pictures and a list of their own, and so have
[creatures](#creatures). `choices.json` says what players can choose instead, and `bodies.json` how
each body sits.

## Files

Each body of a person has a folder with four figure files: `<body>.figure.json` and
`<body>.half.figure.json`, and the same two for [sitting](#sitting) with `.sit` after the name
of the body. Some have [smaller sets](#smaller-sets) too. A figure file says how the pieces go together: the actions and
their timing, where each piece is worn, which parts of it can be dyed, and where each
frame lies in the pictures. Its form is `tilewright.figure/1`, which the renderer
describes in its own `docs/FIGURES.md`.

Most pieces are in [parts](#parts), files of their own such as `man.robe.json`, which the figure
file names.

Both name their pictures, which lie beside them. Take the names from there. Each sheet has two:

- `color`: the piece as it is drawn. Gear is grey where it can be dyed. Bodies, hair and
  plain clothes have colours of their own, which a dye replaces.
- `guide`: numbers, not colours. Red is the area of a dye, green is the depth, which
  says what covers what. Read it without any colour correction, or dyes and depths shift.

`pixels` is how many pixels of the picture make one of the game: 2 in the whole size, so it is drawn at
half its size, and 1 in the half size, for a view from far away. Both have the same
actions and pieces. Only a loop may show nothing but its first frame in the half size, for as
long as the whole loop takes, because nobody sees somebody breathe from so far away.

Some pieces are not in all of the bodies: the men have `forearms` and `hands`, the women
have `gloves`. Only the dwarf man and the thelra have [ears](#ears) as pieces, and only the thelra have
`horn_…`, `tail` and `hair_mane`.

Some pieces are stand-ins that the `instead` of another piece names. Most show the same
pictures at another depth: `cloak_over` is a cloak that lies over a robe. `hair_low` has
pictures of its own, hair that fits under a helmet, and so has the one of each hair style and of
what lies over it. The
renderer chooses stand-ins by itself, so a list of what somebody wears never names them.

## Parts

A figure file has the body, plain clothes, plain hair and what the body has of its own. All other pieces are in parts, so that a
page loads what somebody wears and not the whole wardrobe. `parts` in the figure file has a line
for each: its `file`, which lies beside it, and its `shapes` with their places. So a client knows
every piece before it loads any part. A part has the form `tilewright.figure-part/1`: pieces as in
a figure file, and the sheets for them. **A client needs version 1.94.0 of the renderer for these
files.** Older ones refuse them.

What goes where:

- `forearms`, `hands`, `sleeves`, `shirt`, `trousers`, `boots`, `hair`, `hair_low` and what a body
  `wears` stay in the figure file. So does what `choices.json` says a body has of its own, with the
  stand-ins of it: the dwarf man's `hair_parted`, `beard_long` and `ears_round_l`.
- A hair style is one part with all that belongs to it: `hair_braid` has its streaks, tips and
  shadows, and those for under a helmet. The man's `hair_parted` itself is in the figure file,
  because it uses the sheets of his plain hair.
- Every other piece is a part of its own, together with the piece that its `instead` names.
- Pieces on the same sheet stay together, or it would be loaded twice.

Where a piece lies on the same places as another one, as streaks do on their hair, it says `like`
and the name of that one instead of repeating the numbers.

**Give a part a new name whenever its content changes,** if browsers may keep it or if somebody may
have a page open while you replace the files. The renderer refuses a part that does not match its
figure file, with all pieces in it. The names here stay the same from release to release, so a
client that puts the files on the web has to do this: name each part by its content, as for the
pictures, and write that name into `parts` of the figure file. Keep the old parts for as long as
pages may have the old figure file.

`python3 tools/figure_files.py figures/<body>/*.figure.json` splits figure files where they lie, by
these rules, which are at its top. It needs Pillow. It first reads the result back and compares
every value with the file as it was, and writes nothing if one differs. `like` can only give a
layer more places than it had. The tool looks into the picture and refuses that unless it is
completely clear there. A piece that lacks a whole side keeps its own numbers, so that the check
still finds that. Run `python3 tools/validate_figures.py --check` before splitting as well.

The tool can run again on files that are split already, and then changes nothing unless
`choices.json` gives the body something else of its own. A new piece with
sheets of its own can be added to a figure file as if that had no parts, and the tool moves it. If
it shares a sheet with a piece in a part, or its `instead` is there, add it to that part and to the
list in the figure file.

## Smaller sets

Two more sets of actions stand beside those for standing and [sitting](#sitting), as files of their own:
`<body>.shoot.figure.json`, `<body>.seat.figure.json` and the same with `.half`.

| Set | What it shows | Who has it |
| --- | --- | --- |
| `.shoot` | somebody with a bow ready. Never a child or teen | man, woman, dwarf man, thelra man, thelra woman |
| `.seat` | somebody on a chair or bench | man, woman, child, teen |

| Action | What it shows |
| --- | --- |
| `idle`, `walk` of `.shoot` | the bow ready, the arrow on the string. The legs of `walk` move as in the figure file for standing |
| `draw` | the bow comes up and is drawn, once. The last picture stays |
| `shoot` | the arrow leaves, once, and `idle` follows. It can start without `draw` |
| `lower` | from the drawn bow back to `idle` without a shot, once |
| `seat_1` | upright, the hands on the thighs |
| `seat_2` | leaning back a little, the hands in the lap. Only man and woman |

For running, striking, casting, being hurt and falling, take the figure file for standing, with the bow too. A
seat is 0.50 m high, and the foot point of the person lies on that of the chair. Which chairs somebody can
sit on is written nowhere yet.

- **They may lack pieces.** `shapes` and `parts` of the figure file name all that it has. If somebody wears one
  thing that is not there, take the whole person from the figure file for standing, and never mix the two.
  With a bow, the weapon and the shield don't count: the bow takes the place of the one and hides the other.
  `.shoot` lacks the other weapons, the shields and the pickaxe, and both lack [the newer clothes](#clothes-of-man-and-woman).
- **On a seat, show plain clothes instead of a newer piece,** since nobody can sit on a chair in the figure file for
  standing.
- **What they have is the same** as in the figure file for standing: areas for dyes and rules. In `.shoot` only the bow has `points`. All places are
  there, even those that no piece of the set uses. Only `plain` is missing where the set lacks that piece, and
  `wears` of a body names only pieces that the set has.
- **The box and `feet` are their own,** since a drawn bow is wide.
- **The arrow flies off** at the point `arrow` of `bow`, in the first picture of `shoot`. In the other
  pictures of `shoot` the point is `null`, and the other actions don't have it.

## Walking and running

The figure files say how long each frame of an action lasts, but not how far somebody
gets. The feet stand still on the ground if one round of the action covers this way:

| Action | Tiles in one round |
| --- | --- |
| `walk` | 0.8 |
| `run` | 3.4 |

These are the steps of adults. Those of children and teens are shorter: multiply by `step` in
`bodies.json`.

So choose the frame by the way somebody has come, not by the time. At the same part of a
round the same foot is in front in both actions. Keep that part when changing from one to
the other.

## Sitting

`<body>.sit.figure.json` and `<body>.sit.half.figure.json` have the actions of sitting. They are
files of their own so that nobody loads them where nobody sits. Each is complete in itself, with
all pieces of the other files at the same places and with the same areas for dyes. So the same
list of what somebody wears fits both. What somebody holds goes down with them and then lies
beside them on the ground.

The dwarf man and the thelra man sit like the man, the thelra woman like the woman.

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

`bodies.json` says how somebody of each body sits: see [What else a body has](#what-else-a-body-has).

**The client chooses the pose** and when to change it. The server only says that somebody sits,
and the pose means nothing in the game.

## What else a body has

`figures/bodies.json` has what a client needs to know about each body besides its pictures, by the
name of the folder. So a new body needs no change of the client. Its form is
`schemas/figure-bodies-v1/bodies.schema.json`.

| Field | What it says |
| --- | --- |
| `head` | How high the head is above the feet when standing, in art pixels: those of the half size |
| `step` | How long the steps are, compared with those of an adult. Without it they are as long |
| `sits.lower` | How much lower the head is when sitting. It is the same for all poses, that of the highest one |
| `sits.first` | The poses that somebody may sit down in |
| `sits.next` | For each pose those that it can change to. With an empty list the pose never changes |
| `sits.ways` | For each pose the pictures on the way down to it |
| `sits.barefoot` | How much lower somebody without shoes is drawn while sitting on the ground. Only man and woman have it |
| `pieces` | `"whole": true` for a piece that [dresses the whole body](#clothes-of-man-and-woman) |

- **The order of `first` and `next` counts.** Clients draw lots from these lists, and with another
  order somebody would sit differently on each of them.
- **A way** has one or more parts, one after the other: an action, its first picture, and the one
  after the last. The first picture of an action is 0. `["sit_1", 0, 5], ["sit_1_3", 0, 3]` are the
  pictures 0 to 4 of `sit_1` and then 0 to 2 of `sit_1_3`.
- **The server says how long sitting down takes.** So spread all pictures of the way evenly over
  that time, instead of using their own lengths. For standing up, show them in the opposite order.
- **A change** from 1 to 3 is `turn_1_3`. Where only `turn_3_1` is there, it is shown backwards. It
  takes 6 ticks of the server (0.3 seconds) for each of its pictures, in both directions, and not
  their own lengths.
- **`barefoot` counts when nothing is worn at the feet.** Socks and stockings are no shoes. For an action it
  has one number for each picture, in pixels of the whole size and the same for all sides. For the half size, halve and
  round it. An action that is not there needs nothing.

## Clothes of man and woman

Under all clothes, the bodies of man and woman wear plain, opaque underclothes: the piece `lower`, and hers also `upper`.
His `upper` is his bare chest. Bare arms, legs, feet and hands are pieces of their own too, such as `legs_bare`; the piece
at the place `hands_bare` is `hands` for him and `hands_bare` for her. They all are in `wears` of the body, so the
renderer always draws them, and `takes` and `hides` of a piece say what it covers.

43 newer clothes and eleven pieces of jewellery are cut for man and woman. So far, items show only the two skirts, and some
people of the world wear `skirt_long` or `dress_wedding_wide`. They are for grown
people only, so no body of a child or teen can have them. Dwarves and thelra do not have them either.

A client puts plain clothes on wherever somebody wears nothing, and has to know two things for that:

- **A piece that is `whole` in `bodies.json` dresses the whole body**, as a dress, a coat or swimwear. While it shows, add no
  plain clothes: no shirt, sleeves or trousers, and no boots or gloves either. So somebody in a dress without shoes is
  barefoot. Whatever is really worn stays.
- **Underclothes** are at the place `under_low`. Show them only while nothing is worn at the body and nothing at the
  legs. As soon as there is something at one of them, leave the underclothes out of the look, and add plain clothes as
  always. Otherwise they would show on top of the trousers.

Some rules keep everybody decent. Keep them when you add pieces:

- A piece takes `upper` or `lower` away only if it covers the same itself. Never add that to a piece that does not have it.
- Thin cloth, as a net or a veil, is in one picture with the opaque cloth under it, never in a piece of its own.
- A name with `_boots` is the version of a piece for boots. As the one with `_low` for hair, it is an `instead` and never
  stands in a list of what somebody wears.
- Jewellery has places of its own: `wrists`, `ear_piece`, `hair_piece`, `hat_piece`, and `neck` for the long chain. What is
  at `hat_piece` needs a hat, or it would float.

## Points of weapons

Eleven weapons say where they are held and where they end, for effects such as a burning blade:
`points` in their art has `grip` and `tip` for every action, facing and frame. The renderer gives
them as `weapon.grip` and `weapon.tip`, and those of the bow as `bow.grip` and `bow.tip`, because
the bow has a place of its own.

| Shape | `grip` | `tip` |
| --- | --- | --- |
| `sword`, `sword_great`, `dagger` | middle of the handle | point of the blade |
| `axe`, `pickaxe`, `mace`, `hammer` | middle of the handle | top of the head, in line with the handle |
| `staff` | middle of the handle | top end, not the foot |
| `spear`, `halberd` | middle of the handle | the point |
| `bow` | middle of the handle, in the left hand | end of the limb that is the upper one when standing |

Each entry is `[x, y, front]`, in pixels of the box of that file; the half size has numbers of its
own. `front` is 0 where the body in plain clothes, with its hair, lies clearly before the point,
and otherwise 1. While somebody sits, the hair does not count, because each style lies elsewhere. The
hand that closes around the handle never counts, and neither do armour, robe, cloak and shield. So
a point with 1 can still be covered by them. At the edge of the body `front` can differ between the
two sizes. When somebody sits down, the points go to the ground with the weapon.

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
- The roles `skirt` and `miniskirt` have one colour. For the woman they are real skirts, `skirt_long` and `skirt_short`, with
  a hem of the same colour, and for all other bodies trousers, because no skirt is cut for them.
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

**Man and woman are under `outfits`, and all other bodies under `bodies`,** because clients before
the dwarf man read only the first and would draw him without ears and beard.

```json
"bodies": {"dwarf_man": {"outfits": "man"}}
```

- `outfits` names a body whose list and `areas` count here as well. That one has a list itself.
- A body can also have its own: then `outfits` is a list as above, and `areas` stands beside it.
- What it has of its own, such as ears and a beard, is in `choices.json`, since one body can belong
  to several peoples. So are the colours: where nothing is chosen, the option `skin` has the one
  that the name gives, and so does `hair_colour`.

In both files, a change of what a field means raises `version`.

## Children and teens

`figures/child/` and `figures/teen/` have the pictures of children and teens. **Players can never be
one of them**, and no item shows on them. So neither is in `looks.json`, `outfits.json` or
`choices.json`, and each body in their figure files says `"playable": false`. The web client
draws them.

`figures/people.json` says what each of them in the world looks like, by the name of the animation
that the server sends. Neither the name of the person nor their gear changes anything. Its form is
`schemas/figure-people-v1/people.schema.json`.

```json
"childm2": {"figure": "child", "body": "child_shirt", "skin": "fair",
            "hair": "hair_coils", "hair_colour": "black", "clothes": ["slate", "charcoal", "charcoal"]}
```

| Field | What it says |
| --- | --- |
| `image` | Only for teens: the old picture of an adult. The art has no animation of this name, so a client shows this until it has the new pictures. The world has the same one |
| `figure` | The folder, the start of the names of its figure files, and the name in `bodies.json` |
| `body` | The body in these files: with shirt, tunic or dress. The three share a folder, and so the hair |
| `skin` | The colour of area 1 of the body, a name of `skins` in `outfits.json` |
| `clothes` | The colours of areas 2, 3 and 4, names of `dyes` there: shirt, tunic or dress; trousers, or the sleeves of a dress; shoes and belt |
| `hair`, `hair_colour` | The piece, and a name of `hair` in `outfits.json` |

- **The clothes are drawn into the body**, so nothing can take them off, and no missing file either.
- **Colours close to a skin are not allowed** for clothes: `walnut`, `sand`, `bone`, `rose` and
  `rust`. Only the sleeves of a dress may be `bone`.
- They stand, walk, run and sit in one pose. `wave` and `sleep` are there too, and nothing asks for
  them yet. There are no pictures of fighting, being hurt or falling, on purpose.

[Children and teens in the converted world](WORLD_AGES.md) says who they are.

## People of the world

The list `adults` in `figures/people.json` says what grown people of the world look like, again by the name
of the animation that the server sends. They are drawn like players and move like them. What such a person
shows says nothing about what one can win from them.

```json
"thelra_teldach": {"image": "mage_old.131", "figure": "thelra_man",
  "chosen": {"skin": "fawn", "hair_style": "long", "hair_colour": "white", "beard": "long_full", "ears": "upright_large"},
  "wears": [["robe", "slate", "gold", "gold", "walnut"], ["shirt", "charcoal", "walnut"], ["trousers", "charcoal"],
            ["boots", "walnut"], ["hat", "slate", "gold", "charcoal"]],
  "weapon": ["staff", "walnut", "walnut", "gold"]}
```

| Field | What it says |
| --- | --- |
| `image` | The old picture, for an animation that the art does not have |
| `figure` | The body of a player, which can sit |
| `chosen` | What a player could [choose](#what-players-can-choose): the names of options in `choices.json`, each with the name of one of its values. A shape can also be `none`. What is not there is as for a player who has chosen nothing. Skin, hair style and its colour are always there. The body is not, because `figure` says it |
| `wears` | The name of an item in `looks.json`, or a line as there: a role or piece, and then its colours. The first at a place shows |
| `weapon`, `ranged` | What is in the hands, in the same way |

- **Everybody wears what the plain clothes of the body have:** shirt, trousers or a skirt, and boots. So nobody is ever
  without clothes, and no gap shows. Women whose body has no bare hands, as those of the thelra, need gloves too.
- **A piece that is `whole`, as a dress, is enough by itself.** Underclothes are not: nobody wears only those.
- **One animation is one look.** Whoever should look different needs an animation of their own.
- **Players never have these animations,** and an animation is only in one of the lists.
- The check compares shapes with what the body has. Any colour in `choices.json` is allowed, also one that
  the people is not offered.

So far these are 37 thelra, 42 humans and 6 drow. The thelra, and the guards from `guard_2` to `guard_5`,
have names that only the [converted world](WORLD_LOOKS.md#people-with-looks-of-their-own) has. All others go by the
names that they have in Classic. A client shows them as soon as it reads the list, on Classic's servers as well.
Whoever has such a name looks like that, as with the old pictures: on Classic's servers, thelra
with `mage_old` or `woman_old` look like that human. On Classic's servers three people whom the new
world makes teens still go by `female1` and `female3`, so there they look grown up, as they always have.

The skins `drow_ash`, `drow_dusk` and `drow_night` are only for the drow of the world. No people is offered
them. The drow have round ears until there are pictures of their own ones.

## Creatures

`figures/creatures.json` says which creature is drawn as which figure, by the name of the animation
that the server sends: 70 creatures and 47 figures so far. A creature that is not in it stays as it is.
The web client draws the rats, and the others only once it takes a release with them. The form is `schemas/figure-creatures-v1/creatures.schema.json`.

```json
"figures": {"rat": {"head": 19, "walk": 0.406}},
"creatures": {"rat_b": {"figure": "rat", "colours": [[169, 107, 24], [36, 36, 36]]}}
```

| Field | What it says |
| --- | --- |
| `head` | As in `bodies.json`: how high the head is above the feet, in art pixels, for the name and the bars |
| `walk` | How many tiles one round of `walk` covers, instead of the 0.8 of adults |
| `figure` | The folder, the start of the names of its figure files, and its body |
| `colours` | Red, green and blue for each area of the body: for the rat fur and eyes. Never leave them out: the four rats differ only by them. Empty for a figure whose colours are in its pictures |

- **A creature has two figure files**, whole and half, and one body without any pieces.
- **Movements:** `idle`, `walk`, `strike` for an attack, `hurt`, and `fall` for a death, after which the
  last picture stays. There is no `run`, `cast` or sitting, so a client takes another movement there.
- **How long** `strike`, `hurt` and `fall` take is in the figure file, as `millis` of each picture.
- **Points:** `head`, and `hit`, where a hit shows.
- **The giant snowman has one set of pictures** for both sizes, because it is so large. Both files are the
  same, and `pixels` is 1 in both. So always take `pixels` from the file.
- **The edge of the slime is see-through,** so draw it with its alpha.
- **Jellies of one colour have two numbers** that differ a little, for body and spots. With them both look the
  same, so do not make them equal.
- **The two snowmen need a credit** to Asgart wherever they are shown: `figures/credits.md` has its words.

[3D models](MODELS.md#creatures) have a list of their own, with other colours.

## What players can choose

`figures/choices.json` says which body, skin colour, hair colour and hair style a character can
have, which streaks, tips and shadows in the hair, and which beard, ears, horns and tail.
[Decision 0011](https://github.com/atrinik/server/blob/main/decisions/0011-look-choices.md)
of the server says why it is made this way. The server offers what the list says since version
1.63.0. Its form is `schemas/look-choices-v1/choices.schema.json`.

Characters hold only numbers: that of an option, and that of the value chosen there. What
nobody has chosen is missing, and then the look follows from gender and name as above.

| Part | What it has |
| --- | --- |
| `options` | What can be chosen: `number`, `name`, `kind`, and all `values`, also those that nobody is offered |
| `values` | `number`, `name`, and what the kind needs |
| `peoples` | `number`, `name`, and the `race` of the characters that belong to it. `description` is a short text about the people |
| `bodies` of a people | For the values of the option `body` the folder with its `figure`, and its `own` shapes, which it has where nothing was chosen. One that is not drawn yet is missing |
| `animations` of a people | The body that goes with an animation where none was chosen |
| `offers` of a people | For each option the values that it can choose, in the order on the screen |

The kinds of options:

| `kind` | What a value has | What the option has |
| --- | --- | --- |
| `body` | nothing more | `coloured_by`: the option with the colour of the body |
| `colour` | `colour` | `free_colours`: whether any other colour can be taken as well. Only then it may have no values. It can have `follows` or `usual`: see [below](#where-nothing-is-chosen) |
| `shape` | `shape`: the name of the piece in the figure files. It can have [`areas`](#more-than-one-colour) | `coloured_by`: the option with its colour. It can have `also_coloured_by` for [more areas](#more-than-one-colour), and `layers`: see [below](#streaks-tips-and-shadows) |

More kinds may come. A reader skips an option of a kind that it does not know.

The `description` of a people is for whoever makes a character. It is one paragraph of plain English, and a
client shows it word for word. A people can be without one. The server does not send the descriptions:
a client reads them in this file, by the number of the people. Classic keeps its own texts in
`arch/server_settings`.

- **0 is none, and chosen**: a bald head, a shaven face, or no streaks. It is no
  value of the list, but an offer can have it.
- **A number belongs to its option.** 2 is `porcelain` as a skin and `black` as a hair colour. A
  name is also there only once in its option, but `brown`, `honey` and
  `violet` are skins and hair colours.
- **The names are also for the screen**: `ice_blue` is "Ice blue".
- **A hair style** replaces `hair` at the same place, and has one area, for the hair colour. The one
  for under a helmet has the name with `_low`: that is the `instead` of the style and no value.
  `hair_parted` is what the man has worn from the start, and `hair_shoulder` what the woman has,
  only that hers lies a little better over a cloak. A man or woman who has
  chosen nothing still wears `hair`, and a dwarf man `hair_parted`.
- **Dwarves** have their numbers and are offered nothing until they have both bodies, since the body
  itself is a choice.
- **The dwarf man is there but not shown.** Men and women of a people get their new look together,
  so its `animations` stay empty until both bodies are there. `dwarf_male` and `dwarf_female` keep
  their old pictures until then.
- **The thelra** have everything that the others have, and more. They wear `hair_parted` or
  `hair_shoulder` and `ears_upright_l` until they choose something else.
  On Classic's servers, 22 thelra who live in the world have the animations `thelra_male` and `thelra_female`
  as well, so they get the new bodies too, in plain clothes. In the converted world each has
  [a look of their own](WORLD_LOOKS.md#people-with-looks-of-their-own).
- **What only thelra get:** the skins from 11 to 18, `hair_mane`, horns and a tail.

### More than one colour

Two kinds of ears have an area for the skin and one for the fur, and the tail has one for itself and one for
its tip. `coloured_by` names the option for the first area, and `also_coloured_by` those for the second, the
third and so on:

```json
{"number": 10, "name": "ears", "kind": "shape", "coloured_by": 2, "also_coloured_by": [3], …}
```

- **A piece with fewer areas needs only the first ones.** Most ears have one, for the skin.
- **`areas` on a value says how many it has,** but only where that is fewer than the option has colours. So ears
  without fur have `"areas": 1`, and a client need not offer a colour for fur with them. It can read this
  before it has loaded the [part](#parts) with the piece.
- The renderer needs a colour for each area that the figure file has for a piece.
- A client that does not know the field must not draw pieces with more than one area.

### Where nothing is chosen

| Field of a colour | What counts then |
| --- | --- |
| `follows` | The colour of the option it names: the beard and the tail follow the hair |
| `usual` | This value of its own list: the tip of a tail is `white` (12), and horns are `bone` (1) |
| neither | Skin and hair colour come from the name. Streaks, tips and shadows are not drawn |

No colour has both. `usual` does not mean that something was chosen, so nothing is sent or saved. It is one of
the offered values, so players can go back to it, and 0 is not offered there.

### Streaks, tips and shadows

They are pictures of their own that lie over the hair, each with one colour area. They are soft: how
much of the colour is there differs from pixel to pixel. The `layers` of the option `hair_style` say
which there are:

| Field | What it says |
| --- | --- |
| `ending` | What follows the shape of the style in the name of the layer: `hair_braid` has `hair_braid_streaks` |
| `coloured_by` | The option with its colour. If that has no value or 0, the layer is not drawn |

- **The order of `layers` is that of drawing**, right after the hair. In another order the hair
  covers them.
- **Never name a layer that the figure file does not have for this body.** The renderer looks up a name
  that it does not know again without its last word. So it would take `hair_shaved_tips` for
  `hair_shaved` and give all of the hair the colour of the tips.
- **A style can lack a layer**: `hair_shaved` has no tips. The figure files say so, and no list repeats
  it. They also say what shows under a hat: a layer without `instead` vanishes there.
- **The hat covers five styles and their colours**: `hair_parted`, `hair_shaved`, `hair_coils`,
  `hair_rows` and `hair_mohawk`. Apart from a few pixels, mostly while somebody falls, nothing of
  them can be seen. The others show below the brim. So let players choose their hair without
  the hat.
- **Take the colour as it is in the list.** The pictures of the shadows are darker by themselves.
- **They belong to a style that was chosen.** `hair`, which a body has of its own, has none, and neither
  has a bald head. So whoever has not chosen a style has no streaks either, whatever they have
  chosen for them. That stays with the character and shows again with the next style. Offer the
  colours only while there is a style that has the layer.
- **They have the same colours as the hair**, with the same numbers. Each has its own copy of them, since
  the server and older clients look for the values in the option itself. The check keeps them equal.

### Beards

- **Every body can have each of them.** Only the dwarf man has one of his own, `beard_long`. Whoever
  else has chosen nothing has none.
- **`follows` names the option whose colour this one has while nothing is chosen here.**
  `beard_colour` follows `hair_colour`. So a beard has the colour that was chosen for the hair, or
  else the one that the name gives the hair, also on a bald head. Once a colour is chosen for the
  beard, it stays when the hair gets another one. For an option with `follows`, 0 means the same as
  no value: it follows. That is the way back to a beard like the hair, and it stands first in the
  offers.
- **Under a closed helmet** only the two long ones show: `beard_long` and `beard_plaits` have an
  `instead`. The renderer does this by itself. Hats, crowns and open helmets change nothing.

### Ears

- **The dwarf man's head has no ears.** They are pieces with a place of their own, so always draw
  some: those that were chosen, or else his own, `ears_round_l`. Nobody is offered 0 there.
- **They have the colour of the skin,** and `ears_upright_l` and `ears_upright_m` have fur in the colour of the hair.
- **Under a hat** the renderer takes the stand-in with `_low`, and under every helmet they are gone.
- **The thelra have ears as pieces too,** and always need some: their own are `ears_upright_l`.
- Man and woman have theirs on the head, and humans and half-elves cannot choose any yet.

### Horns and tail

- **Whoever has chosen none has none.** No body has them of its own, and 0 is offered for both.
- **Horns** come through a hat and sit on the steel of helmets.
- **Under a cloak** the renderer takes `tail_low`, which hangs close to the body.

### Numbers are for ever

`figures/choices_kept.json` has every people, option and value that was once released: peoples
with their race, options with their kind, what colours them, what they follow and what is usual,
colours of a second area and more as `option.area` with the option of their colour, layers as
`option.colour` with their ending, and values as `option.value` with their shape. A number that is gone or means something else would change
characters, so the check stops. After adding something, run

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
- a piece that cannot be seen in one of the actions, or from one of the sides. What only colours
  something else, as the `layers` of `choices.json` do, has to be seen from one side at least in each
  action
- a point without all eight directions, with too many or too few frames, or with other
  numbers than a place and a `front` of 0 or 1
- `pixels` that is not 2 in the whole size and 1 in the half size. A creature may have 1 in both if the
  two files are the same
- a whole and a half figure file that differ in more than their pictures, sizes, the
  places of their frames and points, the `front` of points, and loops that stand still in the
  half size. Where such a layer shows may differ, too
- a figure file for sitting with other pieces than the one for standing, or that only some of
  the people have
- a [smaller set](#smaller-sets) in which a piece, place or body is not as in the figure file for standing. It
  may lack pieces, and not everybody needs one
- a smaller set in which `wears` or `instead` names a piece that it lacks
- a set with a bow of a child or teen, with other actions, without a bow, or in which the point `arrow` is not
  there in exactly the first picture of `shoot`, from all sides
- a part that has other pieces, places, `pixels`, `frame` or `feet` than its figure file says, a
  piece or a sheet that is in two files, or an `instead` or `like` that leads into another part
- a file that no figure file names

It reads each figure file together with its parts, as if it had never been split, and so do the
other checks here. `read_figure` in `tools/figure_files.py` does that.

It does not read the pictures beyond their size, and it does not check every rule of the
form. The renderer refuses a figure file that breaks the others.

`python3 tools/validate_bodies.py --check` is part of it too. It fails on

- a folder with a body that `bodies.json` does not have, or the other way round
- a pose without a way or that `next` does not name, or one that nobody can get to
- an action that one of the two sizes does not have, or pictures outside it
- a way that does not end with the last picture of an action into its pose
- a change without pictures in either direction
- `barefoot` for an action that is not there, or with more or fewer numbers than that has pictures. A loop that stands still in
  the half size needs the same number for all
- a piece that is `whole` and does not dress the whole body, or the other way round: it is at `shirt` or `under_low`, and
  takes `lower` away
- one of these two on the body of a child or teen

A test keeps the man and the woman as they are.

`python3 tools/validate_people.py --check` is part of it too. It fails on

- a figure, body, hair or colour of `people.json` that is not there, or a body for another age
- clothes in a colour that is close to a skin
- a child or teen in `choices.json`
- a name in `adults` that is not there, or a value, item, piece or number of colours that does not fit
- hair, ears or a tail among the clothes, or an item that has no picture on a figure
- an adult without a piece that the plain clothes of the body have, with more than 20 parts, or with another list that has them too
- an animation that the art does not have, without an old `image`, or an `image` where it has one

`python3 tools/validate_creatures.py --check` is part of it too. For the figures and the 3D models of
creatures, it fails on

- a figure, model or animation that is not there, or a figure that no creature uses
- more or fewer colours than areas. Only a 3D model may have none, if no other creature with it has any
- a figure or model without one of the movements above, or a figure with pieces
- a creature that is also a person in `choices.json` or `people.json`

`python3 tools/validate_looks.py --check` is part of it too. It fails on

- an item that can be worn and has no line, or a line that belongs to no such item
- a piece that a body does not have, or a stand-in
- a number of colours that does not fit the areas, or a colour that is not in the list
- two pieces at one place, or a role or piece that differs between the bodies
- an outfit that does not have exactly the pieces and areas that `areas` names
- a body without clothes, or one that shares those of a body without a list or with other pieces

A test keeps the lists for the players as they are.

`python3 tools/validate_choices.py --check` is part of it too. It fails on

- a number of `choices_kept.json` that is gone or means something else, or a new one that is not
  in there
- a number, name, race or shape that is there twice, or a value that does not fit its kind
- a people that is offered something without having every body
- a style that is offered although one of the bodies lacks its picture, the one for under a
  helmet included, that names another one for it, or that has more areas than its option has colours. A beard
  needs none for under a helmet
- shapes of one option that belong to different places
- a colour that follows something else than a colour, or has other values than that,
  and streaks, tips or shadows that follow or are followed: there 0 is none
- a piece for under a hat that only one of the bodies has
- a colour that is offered although nothing shows it
- `areas` that differs from a figure file, or is missing where a shape has fewer areas than its option has
  colours, or is there where it has as many
- a colour of a shape that has neither `follows` nor `usual`, unless it is the skin or the hair
- a usual colour that is not in the list, not offered, or on an option that follows another one or
  colours only layers
- a piece of its own under an option that it does not belong to, or with more areas than that has colours
- a body with pieces for ears that has none of its own, or no ears as an offer
- a bald head that is offered without any hair style, or streaks, tips, shadows or a
  colour for the beard without none
- a layer that no offered style has, that only one of the bodies has, or that does not lie at the
  place of its style
- streaks, tips or shadows with other colours than the hair
- a skin or hair colour of `outfits.json` that is missing, has another tone or is not offered
- a look of a new character without a people, or with the body of the other gender, and an
  animation that does not exist
- a people that is shown before both of its bodies are there, or not shown although they are

`drawn_but_not_offered` in its report names the styles that could be offered now.
