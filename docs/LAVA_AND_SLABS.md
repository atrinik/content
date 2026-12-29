# Lava, hedges and loose slabs

New pictures of moving lava, cooled lava, lava rock, hedges and of roads that fray out in loose stones.
**No client draws them yet.** Until one does, no table that a client reads today names them, and their
old pictures stay.

| What | Files | How a client learns which old picture it is |
|---|---|---|
| Moving lava | `materials/lava/` | `ground-kinds.json` will name the kind `lava`, once a client can draw it |
| Cooled lava | `cooled-lava` in `materials/ground/` | The same, with `cooled-lava` |
| Lava rock and hedges | `lava` and `hedge` in `materials/` | `kinds.json` names both already. They are [`planned`](WALL_KINDS.md#materials-and-dyes) until a client can draw them. So a client leaves out what is `planned`, even where it has the files |
| Loose slabs | `materials/slabs/` | `slabs.json` there names 12 old pictures |

## Moving lava

`lava.json` has the form of the list for [water](WATER_PICTURES.md): three depths, and `waves` with eight
moments. Draw it in the same way, by how far the land is. But it is no water:

- no foam or pale line at the shore, no rings of rain, no glitter and no mirrored sky
- no wet strip on the land beside it, and neither snow nor ice on it

The crust is in the still pictures, so with movement turned off it still looks like lava. Some lava lies
higher than the ground; it works like water at a height.

## Snow and rain

| | Snow | Ice | Puddles and rings of rain |
|---|---|---|---|
| Lava, cooled lava, lava rock and the stones at the shore (`border_lava_…`) | none, also none that reaches over from the next square | none | none |
| Hedges | on top, as on other plants | none | none |
| Loose slabs | like the road | like the road | like the road |

## Light that the night does not darken

Moving lava, the embers in cooled lava and the cracks in lava rock look at night as they do by day. Draw
the ordinary picture as dark as everything else, then the light over it:

```text
seen = dark * (1 - a) + light * a
```

`light` and `a` are colour and alpha of the light picture. For moving lava this is the lava itself, with
`a` 1, and its waves with their own alpha. For the others `light` in `lava.json` has it: under `ground`
by the name of a ground, under `walls` by the name of a material. It lies exactly over the picture of
its material, with the same size, repeat and margin.

**It shows nothing that players should not see.** It is a colour in a picture, not a lamp: it lights
nothing around it. A square that the server did not send, or sent as wholly dark, gets none. The light
around lava and lava rock comes from the game, as before. Cooled lava has no light of its own. If the shape
of a creature shows too clearly on a square that is almost dark, let the light fade to zero with the last
bit of its brightness.

## Loose slabs

Where a road ends, single stones of it lie on the next square. `frays` in `slabs.json` says for an old
picture on layer 2

- `of`: the ground of the road
- `edges`: the one or two edges of the square where the road lies, or `corner`: its corner, as the player
  sees it. `back` is north and west, `right` north and east, `front` south and east, `left` south and west

The square shows its own ground. On it lie whole stones of the road, exactly where the road's own picture
has them, so they fit without a seam. `stones` has a picture for this. It lies over the picture of the
road, point by point:

| Channel | What it says |
|---|---|
| red, green | How far the middle of the stone is from this point, right and down, in pixels, plus 128 |
| blue | The lot of the stone, 0 to 255. All its points have the same |
| alpha | The stone, with a soft rim. The joints are clear |

Take all stones whose middle is less than 0.98 squares from the middle of the square, in x and in y. `u`
is the place of the stone's middle in the square from west to east, 0 to 1, and `v` from north to south.
`d` is its distance to the road: north `v`, south `1 - v`, west `u`, east `1 - u`. With two edges, one
that fits is enough. For a corner it is the length of (`u`, `v`) at the back, (`1 - u`, `v`) right,
(`1 - u`, `1 - v`) in front and (`u`, `1 - v`) left, where numbers below 0 count as 0.

What lies behind the edge or corner decides which stones stay:

| Behind it | Which stones |
|---|---|
| A road: `cobbles`, `setts`, `paving`, `slabs`, `slabs-long`, `slate`, `sandstone` or `planks` | `d < 0.26 + 0.34 * lot / 255`, and those with `d < 0.92` and `(37 * lot) mod 256 < 44` |
| No ground to stand on, or water | The same, but only with `u` and `v` from 0.12 to 0.88, so that none hangs over the edge |
| Other ground | Only those with `(37 * lot) mod 256 < 44`, and `u` and `v` from 0 to 1 |

Colour and relief come from the pictures of the road, at the same points. Under the stones is a soft
shadow: their alpha, blurred by 1.6 pixels, times 1.5, at most 1, times 0.42, in the colour (40, 34, 26).

**The stones are ground, not things.** Draw them for all squares right after the ground, before the first
thing or person. Nobody is hidden by them, and nobody can click on them.

## Credit and release

All were drawn by code, without a photograph or another picture, except that the picture in
`materials/slabs/` was made from `cobbles`. The `COPYING` in each folder says how to credit them. They
are part of `atrinik-content-<version>-materials.tar.gz`.

`python3 tools/validate_wall_kinds.py --check`, part of `tools/validate.py`, checks the files of both lists
as it does for water. It also fails if

- a light has another size than the picture of its ground or material, or that is not there
- `light`, `stones` or `frays` is empty
- `stones` has another size than the picture of its ground, or no old picture uses it
- `frays` names an old picture that is not in the art, a ground without `stones`, or two edges that do not
  meet

The forms are `schemas/lava-pictures-v1/lava.schema.json` and `schemas/loose-slabs-v1/slabs.schema.json`.
