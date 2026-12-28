# Old pictures that are left

The new game is to end up without any of the old pixel pictures. `tools/old_pictures.py`
counts how many of them players still see, and keeps that number from growing. It reads
the world that `tools.world_conversion` writes and looks at everything that is on a map there:

```console
python3 -m tools.world_conversion --output build/world
python3 tools/old_pictures.py build/world
```

The first line of its output says how many are left. `--summary FILE` adds a table by kind.
The `World conversion` CI job runs it after the conversion, which takes two seconds, and
shows the table in its summary.

## How it counts

A picture is one name with its number, such as `tree_big2.101`. Creatures that move count by
their animation, whatever its number of pictures. Every picture is in one of three states:

| State | Meaning |
| --- | --- |
| `new` | Players see something else: a wall, block, slope or roof of a material in `materials/kinds.json`, a picture of `materials/items/` that the world names itself, or a figure of a person in `figures/`. These are not in the list |
| `waits` | There is a replacement, but the web client does not draw it yet: rock, a floor of `ground-kinds.json` or `thing-kinds.json`, a line in `models3d/models.tsv`, a name in `object-kinds.json`, `object-mixes.json` or `item-kinds.json`, or a creature of `figures/creatures.json` |
| `old` | There is no replacement |

- **The same picture can be in two states.** The web client keeps the old picture of a wall that
  shines, is turned or has another size. A material that is still `planned`
  replaces nothing, except for slopes and two walls that the web client draws by itself.
- **Players do not see everything.** Invisible, hidden and secret things are left out. What
  somebody carries counts as on no map.
- **Kinds of water count as one.** `water_lt_calm.101` is `water_lt.101` here, because a
  [kind](WORLD_WATER.md) is only a name.
- **Only the first picture of an animation counts**, or the last one of a gate. A new picture
  further on in it goes unnoticed.
- **The first area** is the region of Brynknot and the island where new characters begin.
- **A thing shows its animation** only if it is animated or has directions, and a creature only if it is
  animated, as in the server. A lamp
  that is out shows its own picture, and the burning one is in the list with the number 0.
- **Icons in windows are not told apart** from the same picture in the world. The pictures that
  items have only in a bag, and those of things that are on no map, such as loot and spells, are in
  the list with the number 0, but the first line does not count them.

When the web client draws one of the waiting replacements, change `Pictures` or `shown` in
`tools/old_pictures.py` so that these become `new`.

## The list

`tools/old_pictures.tsv` has a line for each old picture: its name, kind and state, and how
often it is on all maps and in the first area. The check fails if

- an old picture is used that is not in the list,
- one that was on no map is now on one,
- one is no longer used, is on no map any more, or has another state, which is mostly good news.

It then prints the lines to add and to take out. Copy them, or write the whole list anew:

```console
python3 tools/old_pictures.py build/world --write
```

Take lines out whenever it says so. Add one only if the map needs that picture and nothing in the
list would do.

**How often a picture is placed is not checked.** Maps are for Classic as well, and they
always name the old picture: that is how the web client finds what to draw instead. One more
tree or floor from the list is therefore no step back. The numbers in the list are those of the
day it was last written; the output of the check has today's.
