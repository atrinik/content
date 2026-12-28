# Kinds of water in the converted world

Classic has one water for everything. The new game has three looks, so that water can differ
from place to place. `tools/world_conversion/water.json`, kept by hand, says which is where,
and `tools/world_conversion/water.py` does it. The maps of this repository don't change.

| Kind | What it is for | Names |
|---|---|---|
| lively | The sea and its coast | Those from before, such as `water_lt.101` |
| calm | Ponds, fountains, canals and rivers | `water_lt_calm.101` |
| dark | Caves, sewers, mines and other water under the ground, and the stream in the great swamp | `water_lt_dark.101` |

The kind is the last word of a name, before its number. Definition, picture and animation all
get it. **There are no old pictures with these names.** The [new water](WATER_PICTURES.md) has a look for each kind. The client decides how a kind looks, and
takes one that it doesn't know as the name without that word. A further kind, such as ice, is
one more word.

A new definition has the old one as its `base`, so it stops walkers and takes the weather
as before. Only what shows it differs.

## Which water gets which kind

All water on a level that touches, also at a corner, is one water. The first of these that
holds decides:

1. **A map in `maps`.** Water that touches this map gets the kind given there.
2. **A plane in `planes`**, for places under the ground that are on no level below 0.
3. **Below the ground**, on a level under 0: dark.
4. **Fewer than 1,000 tiles** (`sea_has_at_least`): calm. Above the ground, the largest inland
   water has 639, and the smallest that is meant to be a sea 2,420.
5. Everything else is lively.

**A river that ends in the sea** is one water with it. So `rivers` names rectangles of the
overworld. In these, water is the river where no square of 11 by 11 tiles fits into it
(`narrower_than`), and the sea at its mouth stays lively. Parts of fewer than 60 tiles
(`at_least`) are corners of the coast and stay as they are. What lies on no map counts as open
sea here. A lake that only a river joined to the sea then counts by its own size.

**Swamps** (`swamp1`) are a floor that one can walk on, so they are no water here and keep their
one name.

**Shores** are pictures on the land beside the water. They get the kind of the nearest water
within two tiles, or else stay as they are.

## What stops the conversion

- A floor with the terrain `water` that is not in `waters`, or a shore named `water_…_m` that is
  not in `shores`: add its name there.
- A name, map or plane in the table that is no longer there, has no water, or a river that is
  not found.
- Two maps in `maps` that want different kinds for the same water.
- Water or a shore on a map with a picture of its own, if it would get a kind.

Water that a `creator` would make is not looked at. It keeps the lively name.

The report of a conversion has the tiles and the separate waters of each kind, and the tiles of
each river, under `water`.
