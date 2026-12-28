# Weather in the converted world

The new game gets seasons, day and night, rain, snow and fog. [Decision
0010](https://github.com/atrinik/server/blob/main/decisions/0010-weather.md) of the server
says how. This page describes what the content has for it: the calendar, climates, which
part of the world has which weather, what snow and water do on each ground, warm clothes,
fires, and the checks. There is also [a small world](#a-world-to-try-it-in) to try it in.

`tools/world_conversion/weather.json` holds all of it and is kept by hand. Classic has none
of this, so it is added after the comparison with Classic.

**The weather has effects.** Deep snow makes slower, fog hides, cold wears out, and rain and
snow change what fire and frost do. All four are on in every climate. Only the Deserted
Island, where everybody begins, has weather that is just to look at (`is_gentle`). This
world needs a server from v1.61.0 on: older ones know neither the step `tell_weather` nor the
scrolls that call the weather.

## Calendar

The definition `world`, of the type `calendar`:

| Field | Meaning |
|---|---|
| `day_minutes` | Real minutes of a day of 24 hours |
| `year_1_began` | The moment in UTC at which the first day of the first year began |
| `seasons` | The name of each of the four |
| `months` | All months of a year in their order, with `name`, `season` and `temperature`. Each has 28 days |
| `is_of_the_world` | It holds for every plane that has no calendar of its own |
| `planes` | The planes with this calendar, if it is not that of the world |
| `fixed_hour` | Light and temperature are always those of this hour, 0 to 23 |
| `fixed_month` | The same for a month, by its number in the year |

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

### Strange planes

`strange_calendars` in `weather.json` has planes with a sky of their own. What they do not
say is as in the calendar of the world, and the date is the same everywhere.

| Plane | Sky |
|---|---|
| Everlink | A golden summer evening that never ends. It is always 17 o'clock in Highsun, and dry |

The Bone Cairn has the days of the world, but a fog that never lifts.

## Climates

Definitions of the type `climate`:

| Field | Meaning |
|---|---|
| `warmer` | Degrees that are added to the calendar's temperature |
| `spell_percent` | By season: how likely it is that rain or snow falls in a window of 50 real minutes |
| `fog_percent` | By season: how likely a day is to begin with fog |
| `always` | Strengths of `rain`, `snow` or `fog` that never end |
| `is_inside_too` | The weather is also under roofs and in caves |
| `cannot_be_called` | No scroll changes the weather. `dry` and `clear` have it: the desert stays dry, and the evening of Everlink golden |
| `effects` | Switches: `snow_slows`, `limits_sight`, `chills`, and `changes_harm` for rain on fire and snow on frost |

| Climate | Warmer | Spells | Where |
|---|---:|---:|---|
| `mild` | 0 | 50% | Most of the world |
| `warm` | 8 | 50% | The Deserted Island, Incuna, the southern shores. It never freezes there |
| `foothills` | -10 | 50% | Between a mild and a cold area, so that no line between snow and green meadow is seen |
| `cold` | -22 | 83% | The Giant Mountains, Mount Winter, Morliana, Lyondale and the sea around them |
| `dry` | 12 | 4% | Berri Lur and Dragons Island |
| `always_fog` | 0 | 0% | The Bone Cairn, with fog of strength 40 |
| `clear` | 0 | 0% | Everlink. No fog either |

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
- Rooms without a roof have none either, see below.
- **The property `weather` of a zone is Classic's** and stays until no client reads it.

## Rooms without a roof

In many houses of Classic's maps the roof is missing, because no weather falls there. The new
server goes by roofs, so it would rain on the beds. The conversion finds such rooms: walls and
doors close them in, and the whole floor is one of those in `floors`, such as wood, marble or
something like it. They get a zone of their own without `weather_area`, `clearhaven.without_weather`.
Daylight still comes in, as in Classic.

- This only looks at the ground level. Higher up such a floor is often a terrace or a roof.
- `maps` are rooms as a whole: the homes in the trees of Clearhaven, which have grass for a
  floor.
- `rooms` are closed places that the rule does not find, such as those with a floor of stone,
  which courtyards and battlements have as well. `world_0_43 1,10` is tile 1, 10 of that map.
- `not_rooms` are places that the rule takes for a room by mistake. There is none now.

Some places with such a floor keep their weather, because they are open: a ruined house in the
foothills with a gap in its wall, and the edges of the courtyard of Fort Sether.

## Grounds

`weather_ground` of each floor says what snow and water do there:

| Value | Snow | Water | Which |
|---|---|---|---|
| `soil` | covers it | leaves puddles | Grass, fields, sand, earth |
| `hard` | covers it, and slows half as much | leaves puddles | Stone, wood, roads, bridges |
| `path` | none | leaves puddles | Paths through snow. No ground of the game has it at the moment |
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

- All together count as 30 at most, whatever the clothes add up to. The server sees to that.
- **What a new character wears gives 8.** With that, a night of snow in Brynknot does no harm.

### The tailor of Brynknot

Hilda Woolcott lives in the house in the southwest of the town that is empty in Classic, and
sells what is warm enough for the mountains. The owner chose her name and words, the clothes
and the prices. She and her clothes are in `tailor` of `tools/world_conversion/newcomers.json`,
as Classic has none of this.

| Definition | Name | Price | Warmth |
|---|---|---:|---:|
| `cloak_wool` | thick woollen cloak | 60 | 15 |
| `boots_lined` | lined boots | 50 | 4 |
| `hat_wool` | woollen hat | 20 | 4 |
| `mittens_wool` | woollen mittens | 20 | 4 |

With leather trousers that is 30, the most that counts. So nobody gets too cold in the Giant
Mountains at night, as Hilda says, unless there is a snow storm. The leather clothes of the
smith come to 23, or 26 with leather trousers. They protect better in a fight, and with the
trousers they are enough by day. If the climates or
the clothes change, check her words; a test holds the most important ones.

## Fires and open flames

- `is_fire`: one gets warm within three tiles. Campfires, braziers, hearths, kettles and
  lit forges. Classic's maps also make fountains and the wakes of ships from campfires with
  other pictures. Those get `is_fire: false` where they are placed.
- `is_open_flame`: rain puts it out in the hand. So far only the torch. Lanterns go on.

## At home in snow

`is_at_home_in_snow` marks creatures that deep snow does not slow. Whatever flies needs no
mark.

- `always`: snowmen, ice giants, ice golems, ice elementals, polar bears and winter wolves.
- `where_it_is_cold`: giants, ogres, grey bears and wolves, but only those that are placed in
  an area with one of the `climates`. The same creatures elsewhere are slowed.

## The fisherman of Brynknot

Wendell Pike stands with his bucket at the small bay in the south of the town, across the
path from Hilda's house. Whoever asks him hears what weather there is, and what comes within the
next three game hours: rain, snow, a storm, fog, nothing new, or the end of what there is. The
server chooses, with the step `tell_weather` of his [talk](WORLD_DIALOGUE.md), and he does not
know beforehand what a player calls. The owner chose his
name, place and words. They are in `fisherman` of `newcomers.json`.

## Scrolls that call the weather

| Definition | Name | `calls_weather` |
|---|---|---|
| `scroll_rain` | scroll of rain | `rain` |
| `scroll_snow` | scroll of snow | `snow` |
| `scroll_clear_sky` | scroll of clear sky | `clear` |

They work outside of towns under the open sky, once an hour for each area and each character.
They do nothing where the climate has `cannot_be_called` or `is_inside_too`, nor on the
Deserted Island. Whoever tries keeps the scroll.
What is called comes within two minutes and stays for ten. Everybody can read them, and knows
them at once. Each is worth 200, so a trader who buys magic gives 40.

| Where | How often |
|---|---|
| What creatures from level 12 on leave | 1 in 1000 has a scroll |
| The five [chests with special dyes](WORLD_DYES.md#where-special-pots-are) | 1 in 40, each time one is filled anew |
| Albar's thanks in Morliana for the wood of his telescope | Always, a scroll of clear sky. It is gone if it is dropped |

The owner chose names, words, worth and how rare they are. All of it is in `weather_scrolls` of
`newcomers.json`, and hidden like special dyes: in a list of its own, `weather_scrolls`, which
only creatures and those chests lead to.

## Checks

The conversion stops

- when a region under the open sky has neither an area nor a reason in `without_area`;
- when more than eight areas are near each other, because a client is told of all of them;
- when nobody has said what snow does on a floor, how warm clothes of a material are, whether
  something with the light of a fire warms, or whether rain puts out a lamp;
- when two floors, also placed ones, with the same picture have different values;
- when one piece of clothing gives more than 30, or those of a new character are too thin for
  the coldest night of the calendar with snowfall;
- when a room that is named by hand is outside of its map, is not closed in, or has no weather
  anyway;
- when a creature of `where_it_is_cold` is placed nowhere in the cold;
- when a trader has a scroll that calls the weather, or anything but the places above names one;
- when a list names something that nothing has.

`weather` in the report has all areas with their maps, the climates, rooms, grounds, clothes,
fires and creatures.

## A world to try it in

```bash
python3 -m tools.world_conversion.weather_world --output build/weather --tilewright PATH
```

Nobody can reach it from the real world.

| Tiles of the overworld | What |
|---|---|
| 24 to 47, 1632 to 1655 | A mild meadow, `brynknot`. Players start at 36, 1651 |
| 0 to 23, 1632 to 1655 | The edge of `giant_mountains`, with a brazier at 12, 1650 |
| Both, 1632 to 1645 | Two rows of each: grass, stone, earth, snow, water, lava, desert |
| 39 to 44, 1647 to 1652 | A house with a roof. Its door is at 39, 1650 |
| 29 to 35, 1648 | A cape, a coat, a hat, gloves, boots, trousers and plate mail |
| 29 and 30, 1650 | Five torches and a lamp |
| 33, 1653 | A campfire |
| 27, 1653 | Stairs down into a cave without weather |
| 46, 1654 | A bat that is only there from 19 to 7 |
