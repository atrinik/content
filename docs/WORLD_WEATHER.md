# Weather in the converted world

The new game gets seasons, day and night, rain, snow and fog. [Decision
0010](https://github.com/atrinik/server/blob/main/decisions/0010-weather.md) of the server
says how. This page describes what the content has for it: the calendar, climates, which
part of the world has which weather, what snow and water do on each ground, warm clothes,
fires, and the checks. There is also [a small world](#a-world-to-try-it-in) to try it in.

`tools/world_conversion/weather.json` holds all of it and is kept by hand. Classic has none
of this, so it is added after the comparison with Classic.

**The real world has no calendar yet.** Without one the server shows no weather, and no
creature keeps its hours. It comes when the web client can show all that. The effects on
players are off in every climate as well, and are switched on later, by themselves.

## Calendar

The definition `world`, of the type `calendar`:

| Field | Meaning |
|---|---|
| `day_minutes` | Real minutes of a day of 24 hours |
| `year_1_began` | The moment in UTC at which the first day of the first year began |
| `seasons` | The name of each of the four |
| `months` | All months of a year in their order, with `name`, `season` and `temperature`. Each has 28 days |
| `is_of_the_world` | It holds for every plane that does not name another one |

`temperature` is that in the middle of the month, in degrees Celsius, between noon and
midnight. The specification of the
[play protocol](https://github.com/atrinik/protocol/blob/main/spec/play.md) says how the
temperature of an hour follows from it.

| Season | Months |
|---|---|
| Season of the Blizzard | Longnight, Deepfrost (the first of the year), Icebreak |
| Season of the Blossom | Seedtime, Blossom, Greenleaf |
| Season of the Sun | Highsun, Haymonth, Goldfield |
| Season of the Falling Leaves | Applefall, Redleaf, Mistfall |

The owner has chosen these names. "Season of the Blizzard" is what a talk about a cave on
Morliana already says.

## Climates

Definitions of the type `climate`:

| Field | Meaning |
|---|---|
| `warmer` | Degrees that are added to the calendar's temperature |
| `spell_percent` | By season: how likely it is that rain or snow falls in a window of 50 real minutes |
| `fog_percent` | By season: how likely a day is to begin with fog |
| `always` | Strengths of `rain`, `snow` or `fog` that never end |
| `is_inside_too` | The weather is also under roofs and in caves |
| `effects` | Switches: `snow_slows`, `limits_sight`, `chills`, and `changes_harm` for rain on fire and snow on frost |

| Climate | Warmer | Spells | Where |
|---|---:|---:|---|
| `mild` | 0 | 50% | Most of the world |
| `warm` | 8 | 50% | The Deserted Island, Incuna, the southern shores. It never freezes there |
| `foothills` | -10 | 50% | Between a mild and a cold area, so that no line between snow and green meadow is seen |
| `cold` | -22 | 83% | The Giant Mountains, Mount Winter, Morliana, Lyondale and the sea around them |
| `dry` | 12 | 4% | Berri Lur and Dragons Island |
| `always_fog` | 0 | 0% | The Bone Cairn, with fog of strength 40 |

A spell takes 20 minutes on average, so 50% means rain or snow for a fifth of the time.

## Areas

A definition of the type `weather_area` is a part of the world with one weather. The zones
name it in the property `weather_area`.

| Field | Meaning |
|---|---|
| `name` | For players, such as in "Mira has called snow in the Giant Mountains" |
| `climate` | Its climate |
| `follows` | It has the same ordinary weather as this area, and the same climate |
| `is_town` | Nobody can call the weather here |
| `is_gentle` | Nor here, and the weather has no effects |

`weather.json` gives each region an area. `places` lists parts of regions that get another
one: `from` and `to` count in maps, as in the names of the maps, so `world_3_57` is at
`[3, 57]`. If a zone lies in several areas, the one with the most maps keeps its name, and
the others get a zone of their own, such as `strakewood_island.foothills`.

- Zones without open sky, and those below the ground, have no area.
- Everlink has none yet. Its sky is to look strange, and the owner sees it first.
- **The property `weather` of a zone is Classic's** and stays until no client reads it.

## Grounds

`weather_ground` of each floor says what snow and water do there:

| Value | Snow | Water | Which |
|---|---|---|---|
| `soil` | covers it | leaves puddles | Grass, fields, sand, earth |
| `hard` | covers it, and slows half as much | leaves puddles | Stone, wood, roads, bridges |
| `path` | none | leaves puddles | Paths through snow |
| `snow` | always there | none | Snow and ice that Classic's maps have |
| `water` | none | none | Water and swamp |
| `none` | none | none | Lava, fire, oil, and what is not seen |

It comes from the name of the floor, or from `definitions` where the name says too little:
earth is called "floor" in Classic. Floors with the same picture have the same value,
because a client looks up how a snowy ground is drawn by its picture. `ground_of_pictures`
in the report lists them, so that a client can compare its table.

## Warmth

`warmth` of a piece of clothing adds to what a character feels, in degrees. It follows from
kind and material: wool is warm, leather a little, and metal not at all.

- The warmest of everything together is 30.
- **What a new character wears gives 8.** With that, a night of snow in Brynknot does no harm.

## Fires and open flames

- `is_fire`: one gets warm within three tiles. Campfires, braziers, hearths, kettles and
  lit forges. Classic's maps also make fountains and the wakes of ships from campfires with
  other pictures. Those get `is_fire: false` where they are placed.
- `is_open_flame`: rain puts it out in the hand. So far only the torch. Lanterns go on.

## Checks

The conversion stops

- when a region under the open sky has neither an area nor a reason in `without_area`;
- when more than eight areas are near each other, because a client is told of all of them;
- when nobody has said what snow does on a floor, how warm clothes of a material are, whether
  something with the light of a fire warms, or whether rain puts out a lamp;
- when two floors, also placed ones, with the same picture have different values;
- when all clothes together give more than 30, or those of a new character are too thin for
  the coldest night of the calendar with snowfall;
- when a list names something that nothing has.

`weather` in the report has all areas with their maps, the climates, grounds, clothes and
fires.

## A world to try it in

```bash
python3 -m tools.world_conversion.weather_world --output build/weather --tilewright PATH
```

It has the calendar, and all effects are on. Nobody can reach it from the real world.

| Tiles of the overworld | What |
|---|---|
| 24 to 47, 1632 to 1655 | A mild meadow, `brynknot`. Players start at 36, 1651 |
| 0 to 23, 1632 to 1655 | The edge of `giant_mountains`, with a brazier at 12, 1650 |
| Both, 1632 to 1645 | Two rows of each: grass, stone, snow path, snow, water, lava, desert |
| 39 to 44, 1647 to 1652 | A house with a roof. Its door is at 39, 1650 |
| 29 to 35, 1648 | A cape, a coat, a hat, gloves, boots, trousers and plate mail |
| 29 and 30, 1650 | Five torches and a lamp |
| 33, 1653 | A campfire |
| 27, 1653 | Stairs down into a cave without weather |
| 46, 1654 | A bat that is only there from 19 to 7 |
