# Pictures of water

`materials/water/` has three kinds of water in three depths, small waves and the rings of rain.
**No client draws them yet.** The web client is to do so, and until then all water keeps its old
pictures. `water.json` there lists the files. Its form is in
`schemas/water-pictures-v1/water.schema.json`.

## The water

| Kind | What it is for |
|---|---|
| `lively` | The sea and its coast |
| `calm` | Ponds, canals and rivers |
| `dark` | Caves and sewers |

Each kind is a list of its three depths: shallow, middle and deep. A depth has

- `full`: a picture of 768 x 384 pixels for 128 tiles. It is laid and repeated like the
  [ground](GROUND_MATERIALS.md)
- `half`: the same at half the size, for when the world is shown small
- `map_color`: its mean colour, for where no picture is drawn

These pictures are opaque and have no relief. There are none of shores, so a client makes the shore from
the water and the ground beside it.

No table says which old picture gets which water, because the name does: the last word before the number
is the kind, as in `water_lt_calm.101` and `water_lt_dark.101`. Without such a word it is lively.
The converted world uses these two words ([Kinds of water](WORLD_WATER.md)). Classic's maps do not, and
no old picture has such a name. The depth does not come from
`lt`, `md` and `dk` in the name, but from how far the land is.

## What moves on it

`waves` and `rings` are pictures with alpha, each with eight moments of one movement. They follow row by
row, from the left. `moment` is the size of one, and `columns` says how many are in a row.

| | Whole picture | One moment | Columns |
|---|---|---|---|
| `waves` | 1536 x 1536 | 768 x 384 | 2 |
| `rings`, where rain falls | 384 x 1536 | 384 x 192 | 1 |

## Credit and release

The pictures were drawn by code, without a photograph or another picture. `materials/water/COPYING`
says how to credit them. They are part of `atrinik-content-<version>-materials.tar.gz`.

`python3 tools/validate_wall_kinds.py --check`, part of `tools/validate.py`, fails if

- `water.json` has another form than its schema
- a file is missing, is in the list twice or not at all, or has another size or hash than the list says
- a half picture is not half as wide and high, or the moments do not fill their picture
- water has alpha, or what moves on it has none

[`OLD_PICTURES.md`](OLD_PICTURES.md) counts the old water as `old` until a client draws the new one.
