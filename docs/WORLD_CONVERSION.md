# World conversion

Atrinik's maps move once from Classic's files to a
[Tilewright](https://github.com/seraphinastudios/tilewright-world) world, which
the new server and the web client will use. This is step 1 of the
[server roadmap](https://github.com/atrinik/classic/issues/684).

`tools/world_conversion` does the conversion. Until the switch it can run at any
time, and work on today's maps goes on as before: the authored files stay the
source, and converted output is never committed. After the switch the converter
is removed, and nothing converts back.

## Run it

```sh
python3 -m tools.world_conversion --output build/world
```

This writes `build/world/world`, the world, and `build/world/report.json`, the
counts and everything to check by hand. It then reads the world back and compares
it with the authored files: every object and its elevation, every definition, map
setting, zone and map position, and where every portal leads. Any difference is an
error.

With `--tilewright PATH`, the Tilewright tool also checks the world and compiles it
into a pack. The `World conversion` CI job does this for every pull request, with
the Tilewright release pinned in `.github/workflows/check.yml`.

## Where things go

| Classic | Tilewright |
|---|---|
| Maps joined by `tile_path_*` or by their numbers | One plane. The largest is `overworld`; the others are named after their folder or first map |
| Up and down neighbours | Layers of the plane |
| Region, name, music, difficulty, weather and rules | Zones |
| The first object on a tile, if it is plain ground | The terrain grid |
| The height of a tile's highest floor | The height grid. Objects are stored relative to it and keep the elevation they have in Classic |
| Every other object, with what it holds | Objects in their old order |
| Archetypes and artifacts | Definitions. `base` names the archetype an artifact changes, `artifact` when random items become it, `carries` what it holds, `part_of` the head of a large creature |
| Exits | Portals to an exact tile |
| Where each old map lies, and all its settings | `classic-maps.json`, because scripts, quests and map resets go by map |

Positions follow map numbers, so `world_5_66` always starts at tile 120, 1584.

Fields without a place of their own are kept under `classic`, with Classic's names
and values. The next stage replaces them with clear names, type by type.

The Desert Plane passages form an endless loop, so they cannot lie side by side.
Beyond each end of the loop the converter adds a row of portals to the other end.

## What stops it

The converter refuses what it does not know instead of guessing: an unknown map
setting, artifact setting or archetype, a neighbour that is missing, overlaps or
does not link back, an object outside its map, another loop, two floors in one
place, or a field given twice in a map. Where an archetype repeats a field, the
last value counts, as in Classic. Comments in archetype and artifact files are
not kept.

Exits it cannot place do not stop it. They become objects without a portal and are
listed in the report, for example stairs with nothing above or below them, exits
run by a script, and the two entrances to random dungeons. Those two stay closed
until the new server can make dungeons.

Not converted: `maps/celestial-fixtures` and `maps/python` (test data) and
`maps/styles` (patterns for random dungeons).

## Stages

1. **Maps and exits.** This tool.
2. **Objects.** Clear names for every field, type by type, plus random treasure and
   factions. No Classic field name is left at the switch.
3. **A look.** Brynknot in the Tilewright editor, with its pictures, walked through
   by the owner.
4. **Dialogue and quests.** The interface files become definitions.
5. **Scripts.** Every Python script gets an owner: data, server code or dropped on
   purpose. This also settles which places are private to one player.
6. **The switch.** The owner accepts the world, this repository changes over, and
   Classic stays on its last content release.

The converter follows Classic's own rules for joining maps and following exits. It
lives in this repository, and none of its code goes into the MIT-licensed ones.
