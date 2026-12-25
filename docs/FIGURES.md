# Pictures of people

`figures/` has the finished pictures of a man and a woman, with hair, plain clothes,
armour and weapons. No client draws them yet: a table that says which item in the game
gets which piece comes later.

## Files

Each body has a folder with two figure files, `<body>.figure.json` and
`<body>.half.figure.json`. A figure file says how the pieces go together: the actions and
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
actions and pieces.

Three pieces are only in one of the bodies: the man has `forearms` and `hands`, the woman
has `gloves`.

Some pieces are stand-ins that the `instead` of another piece names. Most show the same
pictures at another depth: `cloak_over` is a cloak that lies over a robe. `hair_low` has
pictures of its own, hair that fits under a helmet. The renderer chooses stand-ins by
itself, so a list of what somebody wears never names them.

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
- `pixels` that is not 2 in the whole size and 1 in the half size
- a whole and a half figure file that differ in more than their pictures, sizes and the
  places of their frames
- a file that no figure file names

It does not read the pictures beyond their size, and it does not check every rule of the
form. The renderer refuses a figure file that breaks the others.
