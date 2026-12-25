# Authored floor validation

`tools/validate_floors.py` finds things that sink below the floor of their tile.

Both clients and the world converter place a thing on the floor of its own
`sub_layer`, plus its own `z`. If that sub-layer has no floor on the tile, the
thing starts from height 0. That is right on the ground, but wrong where every
floor of the tile is raised, such as on a deck: the thing then ends up inside
the deck and players see only a part of it, or nothing.

Run a standalone check with:

```sh
python3 tools/validate_floors.py --root . --check
```

On a tile whose floors are all above 0, the check reports:

- a spawn point whose `sub_layer` has no floor;
- a creature inside a spawn point whose own `sub_layer` has no floor. The spawned
  creature keeps this value, not the one of the spawn point; and
- any other visible thing except a wall whose `sub_layer` has no floor and whose
  `z` is more than 8 below the lowest floor. Smaller differences pass, because
  the ground itself has such steps and ladders start a little below their floor.

To fix a finding, move the thing to the `sub_layer` of the floor. If its
`sub_layer` orders it among other things, as in a bunk bed, give it the full
height in `z` instead.

Walls (type 77) are not checked, because they may reach below a deck on purpose.
Rocks and cave decorations are often walls of this type. Look at those in a
client. Test fixtures and the patterns of random
dungeons are not checked either.
