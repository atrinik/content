# World fields

Generated from `tools/world_conversion/fields.json`; do not edit. After a
change there, run
`python3 -m tools.world_conversion.names > docs/WORLD_FIELDS.md`.

Every field of a converted object or definition, by its new name, with the
Classic field it comes from. A name before a dot is a group. A field that is
missing means no, 0, nothing or the first word listed, unless its note says
otherwise. [World conversion](WORLD_CONVERSION.md) explains the rest.

`group` and the groups `bag` and `spell` come from no Classic field.
[Groups, bags, levels and spells](WORLD_RULES.md) describes them.

## Fields without a group

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `actions_per_second` | number | `speed` | times 8 | remains, container | Only counts down until it is gone. 0: never |
| `actions_per_second` | number | `speed` | times 8 | player | Before bonuses and load |
| `actions_per_second` | number | `speed` | times 8 | spell_bullet, lightning | Each action moves it along its path |
| `actions_per_second` | number | `speed` | times 8 | lasting_effect | Sets how fast effect.duration_actions counts down |
| `actions_per_second` | number | `speed` | times 8 | disease | How often the symptoms strike and it tries to infect others |
| `actions_per_second` | number | `speed` | times 8 | clock | How often it checks whether to strike the hour 0: never |
| `actions_per_second` | number | `speed` | times 8 | mover | How often it moves whoever stands on it 0: never |
| `actions_per_second` | number | `speed` | times 8 | wall_caster | How often it casts while wall_caster.is_active 0: never |
| `actions_per_second` | number | `speed` | times 8 | exit | How often it takes along whatever stands on it. 0: only when walked on, applied or triggered |
| `actions_per_second` | number | `speed` | times 8 | misc | Counts down actions_until_gone and runs timed scripts 0: never |
| `actions_until_gone` | whole number | `food` |  | remains |  |
| `actions_until_gone` | whole number | `food` |  | container with `sub_type` 1 | How long a corpse lasts, up to the limits for fresh, searched and empty corpses |
| `actions_until_gone` | whole number | `food` |  | misc | Counts down once per action; needs expires |
| `allows_building` | yes or no | `is_buildable` |  | all |  |
| `animation` | text | `animation` |  | all | "NONE" means no animation |
| `animation_first_frame` | whole number | `state` |  | spawned_monster | Counted from 0; only where the animation starts |
| `animation_step_seconds` | number | `anim_speed` | times 0.125 | all | How long each picture shows |
| `armor_class` | whole number | `ac` |  | monster, spawned_monster, player | The level is added |
| `attuned_spell_paths` | any of: protection, fire, frost, electricity, missiles, self, summoning, abjuration, restoration, detonation, mind, creation, teleportation, information, transmutation, transference, turning, wounding, death, light | `path_attuned` |  | spawned_monster | Spells of these paths cost 0.8 x the mana and do 1.25 x the damage |
| `becomes` | definition | `other_arch` |  | misc | What changes_when_expired turns it into |
| `becomes_artifact` | definition | `amask` |  | cloak | The object is changed by this artifact when it is loaded |
| `binds_to_buyer` | yes or no | `soulbound` |  | all |  |
| `blocks_movement` | yes or no | `no_pass` |  | all |  |
| `blocks_pushing` | yes or no | `xrays` |  | floor | Objects cannot be pushed onto it |
| `blocks_teleport` | yes or no | `no_teleport` |  | all |  |
| `blocks_view` | yes or no | `blocksview` |  | all |  |
| `can_be_pushed` | yes or no | `can_roll` |  | spawned_monster |  |
| `can_be_pushed` | yes or no | `can_roll` |  | misc | A closing gate pushes it aside too |
| `can_move_on` | any of: ground, water, underwater, fire, inside_fire, clouds, shallow_water | `terrain_flag` |  | monster, spawned_monster, player | Every kind of terrain on the tile must be in the list |
| `can_move_on` | any of: ground, water, underwater, fire, inside_fire, clouds, shallow_water | `terrain_flag` |  | god | Only visible in a random bestiary, which lists gods among the creatures |
| `can_move_on` | any of: ground, water, underwater, fire, inside_fire, clouds, shallow_water | `terrain_flag` |  | misc | Terrain it can be pushed onto. With slows_movement: which walkers it slows |
| `can_see_in_dark` | yes or no | `can_see_in_dark` |  | monster, spawned_monster | On a monster this only shows when it is examined |
| `can_see_invisible` | yes or no | `see_invisible` |  | monster, spawned_monster |  |
| `can_stack` | yes or no | `can_stack` |  | potion, food, building_material, ammunition, money, drink, pearl, gem, flesh, inorganic, lamp, lamp_fuel, spell_book, organic, scroll, jewel, nugget, misc |  |
| `cannot_be_dropped` | yes or no | `no_drop` |  | all | It is not left behind by a dead creature either |
| `cannot_be_picked_up` | yes or no | `no_pick` |  | all |  |
| `category` | text | `race` |  | key, money, pearl, gem, jewel, nugget, misc | A container whose container.only_holds is this word accepts it |
| `changes_when_expired` | yes or no | `changing` |  | misc | Turns into becomes, but only if its animation is at the first picture at that moment; otherwise expires applies |
| `condition_percent` | whole number | `item_condition` |  | rod, potion, food, book, building_material, ammunition, armor, key, shield, helmet, money, remains, amulet, skill_item, drink, pearl, gem, ring, flesh, inorganic, lamp, lamp_fuel, spell_book, organic, cloak, boots, gloves, bracers, wand, scroll, jewel, nugget, container, compass, mana_crystal | Scales the attacks and positive protections a worn item gives, and weapon damage; on other items it is only shown |
| `condition_percent` | whole number | `item_condition` |  | misc | Only shown |
| `connection` | whole number | `connected` |  | spawn_point | Each signal is one more try |
| `connection` | whole number | `connected` |  | duplicator, pedestal, creator, detector, wall_caster, inventory_check, exit, gate, button, lever, sign | Things with the same number work together |
| `connection_ignores_press` | yes or no | `connect_no_push` |  | sign | Reacts only when the switch is released |
| `connection_ignores_release` | yes or no | `connect_no_release` |  | spawn_point | Reacts only when the switch turns on, not when it turns off |
| `connection_ignores_release` | yes or no | `connect_no_release` |  | duplicator, creator, wall_caster, sign | Reacts only when the switch is pressed, not when it is released |
| `constitution` | whole number | `con` |  | player |  |
| `count` | whole number | `nrof` |  | all |  |
| `damage` | number | `dam` | times 0.1 | monster, spawned_monster | Base amount; grows with level. Applied weapons add to it |
| `damage` | whole number | `dam` |  | spell_cone | Health per hit. Replaced by the spell's own damage when a spell makes it |
| `damage` | whole number | `dam` |  | exit | To players who use it |
| `damage` | whole number | `dam` |  | gate | To whoever it closes on |
| `dexterity` | whole number | `dex` |  | player |  |
| `direction` | one of: none, north, northeast, east, southeast, south, southwest, west, northwest | `direction` |  | all |  |
| `drops_once_per_player` | yes or no | `one_drop` |  | ring, lamp, cloak, gloves, container, misc |  |
| `enchantment` | whole number | `magic` |  | ammunition, bow | Added to hit bonus and damage |
| `enchantment` | whole number | `magic` |  | cloak, boots | Added to armor class, and to hit, damage, block and absorb where the item has them |
| `experience` | whole number | `exp` |  | book | For the first reading; adjusted by level and intelligence |
| `experience` | whole number | `exp` |  | monster, spawned_monster | Base amount; multiplied by a table for its level and by the level difference |
| `experience` | whole number | `exp` |  | disease | For a player who casts its cure; adjusted by the levels of both |
| `expires` | yes or no | `is_used_up` |  | remains, container, misc | Vanishes after actions_until_gone actions |
| `first_action_delay_actions` | number | `speed_left` | times -1 | spawned_monster, lasting_effect, wall_caster, misc | Actions that pass before its first one. 0 or less: acts at once |
| `forbids_magic` | yes or no | `no_magic` |  | floor, shop_floor, bed, map_area |  |
| `forbids_player_combat` | yes or no | `no_pvp` |  | floor, map_area |  |
| `fullness` | whole number | `food` |  | player | At the start of a new character; 999 is full, 0 is starving |
| `has_directions` | yes or no | `is_turnable` |  | all | It has a picture for each direction |
| `health` | whole number | `hp` |  | monster, spawned_monster, player | -1: starts at full health |
| `hides_material_name` | yes or no | `is_named` |  | all |  |
| `hit_bonus` | whole number | `wc` |  | monster, spawned_monster | The level + level/3 is added |
| `hit_bonus` | whole number | `wc` |  | player | The weapon skill's level and a dexterity bonus are added |
| `hit_range` | whole number | `wc_range` |  | monster, spawned_monster | A hit roll is 1 to this. 0: 20 |
| `hit_range` | whole number | `wc_range` |  | player | A hit roll is 1 to this |
| `image` | text | `face` |  | all | The picture; the start of the animation if there is one |
| `intelligence` | whole number | `int` |  | monster, spawned_monster | How often it calls allies when it fights: 0-5 never, 6 1 in 20, 20 1 in 3, 22 and up always. Nothing else, except the strength of its destruction spell |
| `intelligence` | whole number | `int` |  | player |  |
| `inventory_picture` | text | `inv_face` |  | scroll | Shown instead of the image once identified |
| `is_animated` | yes or no | `is_animated` |  | all |  |
| `is_applied` | yes or no | `applied` |  | misc |  |
| `is_cursed` | yes or no | `cursed` |  | ammunition, weapon, armor, shield, helmet, amulet, ring, cloak, boots | Once applied it cannot be taken off until the curse is removed, and it is worth nothing in a shop. Food with it harms |
| `is_damned` | yes or no | `damned` |  | rod, armor, shield, helmet, amulet, ring | Like is_cursed, but only removing damnation lifts it |
| `is_drawn_double` | yes or no | `draw_double` |  | all | Drawn twice, one above the other, to look taller |
| `is_drawn_double` | yes or no | `draw_double_always` |  | all | Classic has two settings with the same effect |
| `is_evil` | yes or no | `is_evil` |  | all |  |
| `is_female` | yes or no | `is_female` |  | all | Both together mean hermaphrodite |
| `is_floor` | yes or no | `is_floor` |  | all |  |
| `is_flying` | yes or no | `flying` |  | monster, spawned_monster | Crosses ground, water, fire and clouds whatever can_move_on says |
| `is_flying` | yes or no | `flying` |  | spell_bullet, lightning, spell_cone | It sets off flying triggers, not walking ones |
| `is_flying` | yes or no | `flying` |  | misc |  |
| `is_for_players_only` | yes or no | `player_only` |  | all | Nothing but players can enter the tile |
| `is_good` | yes or no | `is_good` |  | all |  |
| `is_hidden_from_players` | yes or no | `sys_object` |  | ammunition | Never shown to players. The supply is endless: shooting uses a copy |
| `is_hidden_from_players` | yes or no | `sys_object` |  | bow, key, wealth, clock, duplicator, pedestal, magic_mirror, mover, creator, detector, marker, ambient_sound, wall_caster, inventory_check, exit, light_source, misc, spinner, button, lever, director, beacon, map_area, map_label | Never shown to players |
| `is_hidden_from_players` | yes or no | `sys_object` |  | spawn_point, spawn_link, spell_cone, random_drop, ability, lasting_effect, event, waypoint, quest, map_event, spell_swarm, disease, symptom | Players never see it, it weighs nothing and a dead creature does not drop it |
| `is_hidden_from_players` | yes or no | `sys_object` |  | trap | Until the trap is found or goes off |
| `is_hidden_from_players` | yes or no | `sys_object` |  | treasure | Normally gone before anyone could see it, as it turns into its treasure |
| `is_hidden_from_players` | yes or no | `sys_object` |  | sign | Never shown to players; also skips the "cannot read" messages and makes direction matter |
| `is_identified` | yes or no | `identified` |  | all |  |
| `is_invisible` | yes or no | `is_invisible` |  | all |  |
| `is_invulnerable` | yes or no | `invulnerable` |  | spawned_monster | Monsters also ignore it as a target |
| `is_invulnerable` | yes or no | `invulnerable` |  | misc |  |
| `is_magical` | yes or no | `is_magical` |  | rod, potion, food, ammunition, bow, weapon, armor, key, shield, helmet, pants, amulet, drink, gem, ring, lamp, cloak, boots, gloves, bracers, scroll, girdle, container, mana_crystal, misc | Only a label: shown as (magical) once identified |
| `is_male` | yes or no | `is_male` |  | all |  |
| `is_neutral` | yes or no | `is_neutral` |  | all |  |
| `is_never_saved` | yes or no | `no_save` |  | exit, misc |  |
| `is_permanently_cursed` | yes or no | `cursed_perm` |  | all |  |
| `is_permanently_damned` | yes or no | `damned_perm` |  | all |  |
| `is_player` | yes or no | `is_player` |  | player | Marks the tile as occupied by a player |
| `is_quest_item` | yes or no | `quest_item` |  | all |  |
| `is_roof` | yes or no | `hidden` |  | all with `layer` 5 | A roof: it covers what is below it |
| `is_secret` | yes or no | `hidden` |  | all | It is there, but the map does not show it to players |
| `is_temporary` | yes or no | `no_save` |  | spell_bullet, lightning, spell_cone | Never saved with the map. Casting a spell sets it anyway |
| `is_undead` | yes or no | `undead` |  | monster, spawned_monster | Cannot be blinded; only diseases that name undead catch it |
| `is_unpaid` | yes or no | `unpaid` |  | all |  |
| `item_power` | whole number | `item_power` |  | bow, weapon, armor, shield, helmet, pants, amulet, ring, cloak, boots, gloves, bracers, girdle | Wearing more item power than your level allows has bad effects |
| `keeps_dropped_items` | yes or no | `unique` |  | floor | Everything on the tile is saved separately and survives map resets |
| `key` | text | `slaying` |  | key |  |
| `key` | text | `slaying` |  | gem, inorganic | Only an inventory check looks for it, and none in the game asks for this value |
| `key` | text | `slaying` |  | container | The key that opens it. On an owned corpse: the name of the owner or party |
| `key` | text | `slaying` |  | door, lever | Opened by a key or lasting effect with the same text |
| `lets_ghosts_pass` | yes or no | `pass_thru` |  | all | Creatures with passes_through_barriers can walk through |
| `level` | whole number | `level` |  | rod | Strength of the spell; also limits who can use it, by wizardry skill |
| `level` | whole number | `level` |  | potion, scroll, wall_caster | Strength of the spell |
| `level` | whole number | `level` |  | book | How hard it is to read |
| `level` | whole number | `level` |  | skill, monster |  |
| `level` | whole number | `level` |  | spawned_monster | With spawn.level_color this is only the lowest level it can get |
| `level` | whole number | `level` |  | player | At the start of a new character |
| `level` | whole number | `level` |  | spell_cone | A higher level makes confusion, blindness and such more likely and is harder to block. It never misses |
| `level` | whole number | `level` |  | trap | A trap made from a treasure list gets a random level near the area's difficulty instead |
| `level` | whole number | `level` |  | disease | Whether it beats an immunity and how hard it is to cure |
| `level` | whole number | `level` |  | exit | Level of the exit when it does damage |
| `level` | whole number | `level` |  | gate | Level of the gate when it does damage |
| `loot` | treasure list | `randomitems` |  | monster, spawned_monster | The items are made when the monster is, so it also carries and can use them |
| `made_of` | any of: paper, iron, glass, leather, wood, organic, stone, cloth, adamant, liquid, soft_metal, bone, ice | `material` |  | all |  |
| `mana` | whole number | `sp` |  | monster, spawned_monster, player | -1: starts at full mana |
| `mana_capacity` | whole number | `maxsp` |  | mana_crystal |  |
| `material` | material definition | `material_real` |  | all | Also gives the quality if the object has none |
| `max_health` | number | `maxhp` | times 0.1 | monster, spawned_monster | Base amount: the real health is this times (level + 3 + level/2, that half rounded down), and less at levels 1-5 |
| `max_health` | whole number | `maxhp` |  | player | Multiplied by level + 3; no division by 10 as for monsters |
| `max_mana` | whole number | `maxsp` |  | monster, spawned_monster | Multiplied by level + 1 |
| `max_mana` | whole number | `maxsp` |  | player | Multiplied by the wizardry level + 3 |
| `name` | text | `name` |  | all |  |
| `npc_id` | text | `npc_id` |  | spawned_monster | The game never reads it; the content tools use it to tie this character to its interface and property files |
| `offset_x` | whole number | `align` |  | all | Pixels to the right |
| `passes_through_barriers` | yes or no | `can_pass_thru` |  | monster, spawned_monster | Only through barriers with lets_ghosts_pass |
| `picture_file` | text | `slaying` |  | painting |  |
| `plural_name` | text | `name_pl` |  | all |  |
| `power` | whole number | `pow` |  | player |  |
| `price` | whole number | `value` |  | rod, potion, food, book, building_material, ammunition, bow, weapon, armor, key, start_map, shield, helmet, pants, painting, remains, amulet, trinket, skill_item, drink, pearl, gem, ring, flesh, inorganic, lamp, lamp_fuel, spell_book, organic, cloak, boots, gloves, bracers, wand, scroll, girdle, jewel, nugget, container, compass, mana_crystal | Worth of one item; cursed or damned items are worth nothing in a shop |
| `price` | whole number | `value` |  | money | What the coin is worth |
| `price` | whole number | `value` |  | wealth | Turned into coins worth this times the difficulty |
| `price` | whole number | `value` |  | spell | Added to the price of its spell book. 0: never found as a spell book |
| `price` | whole number | `value` |  | treasure | The chests cannot be picked up, so it hardly matters |
| `price` | whole number | `value` |  | misc, bed, sign |  |
| `property` | text | `property_id` |  | exit, bed | Which player property this belongs to |
| `quality_percent` | whole number | `item_quality` |  | all | Percent |
| `race` | text | `race` |  | monster, spawned_monster | Decides slaying damage, which diseases catch it and which corpse it leaves |
| `race` | text | `race` |  | player |  |
| `refill_amount` | whole number | `food` |  | lamp_fuel |  |
| `refill_type` | text | `race` |  | skill_item, lamp, lamp_fuel | A refill fits what has the same word |
| `reflects_missiles` | yes or no | `reflect_missile` |  | monster, spawned_monster | Most of the time, not always |
| `reflects_spells` | yes or no | `reflect_spell` |  | monster, spawned_monster | Most of the time, not always |
| `repelled_spell_paths` | any of: protection, fire, frost, electricity, missiles, self, summoning, abjuration, restoration, detonation, mind, creation, teleportation, information, transmutation, transference, turning, wounding, death, light | `path_repelled` |  | spawned_monster | Spells of these paths cost 1.25 x the mana and do 0.7 x the damage |
| `rotation_degrees` | whole number | `rotate` |  | all |  |
| `scale` | number | `zoom` | times 0.01 | all | 1 is the normal size |
| `scale_x` | number | `zoom_x` | times 0.01 | all | A negative value mirrors the picture |
| `shows_only_from_its_side` | yes or no | `draw_direction` |  | all | Whether it shows depends on its direction and where the player stands |
| `slowdown_seconds` | number | `exp` | times 0.125 | misc | Delay for whoever walks in; only with slows_movement |
| `slows_movement` | yes or no | `slow_move` |  | misc |  |
| `starting_items` | treasure list | `randomitems` |  | player |  |
| `strength` | whole number | `str` |  | player |  |
| `terrain` | any of: ground, water, underwater, fire, inside_fire, clouds, shallow_water | `terrain_type` |  | all | What a creature must be able to cross to stand here |
| `text` | text | `msg` |  | all | What it says, or its description |
| `title` | text | `title` |  | rod, potion, food, ammunition, bow, weapon, armor, shield, helmet, pants, painting, amulet, trinket, drink, pearl, gem, ring, inorganic, lamp, cloak, boots, gloves, bracers, girdle, jewel, nugget, container, mana_crystal, misc |  |
| `vanishes_when_dropped` | yes or no | `startequip` |  | all | Such items are also never left in a corpse |
| `weight_kg` | number | `weight` | times 0.001 | all |  |
| `works_when_flown_off` | yes or no | `fly_off` |  | all |  |
| `works_when_flown_over` | yes or no | `fly_on` |  | all |  |
| `works_when_walked_off` | yes or no | `walk_off` |  | all |  |
| `works_when_walked_on` | yes or no | `walk_on` |  | all |  |

## Group `ability`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `ability.extra_cast_delay_actions` | whole number | `last_grace` |  | ability | Added after this spell; counted in the monster's own actions, not in time |
| `ability.long_range_spell` | spell definition | `hp` | -1 sets `ability.not_on_itself_in_combat` | ability | Used when the enemy is more than 6 tiles away |
| `ability.short_range_spell` | spell definition | `sp` |  | ability | Must be set, or the whole ability is never used, not even its long range spell |
| `ability.weight` | whole number | `maxsp` |  | ability | How often it is picked compared with the monster's other abilities; only 20 in total count. 0: same as 1 |
| `ability.works_where_magic_is_blocked` | yes or no | `is_magical` |  | ability | It does not add magic damage |

## Group `altar`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `altar.consecration_level` | whole number | `level` |  | altar | A caster needs at least this level to consecrate it to another god |
| `altar.god` | definition | `other_arch` |  | altar |  |

## Group `ammunition`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `ammunition.returns_to_shooter` | yes or no | `stand_still` |  | ammunition | Only to a player. Not if it breaks, or the player has left the area, is levitating or cannot carry it |

## Group `armor`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `armor.speed_limit_per_second` | number | `last_sp` | times 0.8 | armor | The most actions per second the wearer can take. 0: no limit |

## Group `attack`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `attack.acid` | whole number | `attack_acid` |  | all |  |
| `attack.blind` | whole number | `attack_blind` |  | all |  |
| `attack.chaos` | whole number | `attack_chaos` |  | all |  |
| `attack.cleave` | whole number | `attack_cleave` |  | all |  |
| `attack.cold` | whole number | `attack_cold` |  | all |  |
| `attack.confusion` | whole number | `attack_confusion` |  | all |  |
| `attack.divine_power` | whole number | `attack_godpower` |  | all |  |
| `attack.drain` | whole number | `attack_drain` |  | all |  |
| `attack.electricity` | whole number | `attack_electricity` |  | all |  |
| `attack.fire` | whole number | `attack_fire` |  | all |  |
| `attack.force` | whole number | `attack_force` |  | all |  |
| `attack.impact` | whole number | `attack_impact` |  | all |  |
| `attack.internal` | whole number | `attack_internal` |  | all |  |
| `attack.life_steal` | whole number | `attack_lifesteal` |  | all |  |
| `attack.magic` | whole number | `attack_magic` |  | all |  |
| `attack.paralyze` | whole number | `attack_paralyze` |  | all |  |
| `attack.pierce` | whole number | `attack_pierce` |  | all |  |
| `attack.poison` | whole number | `attack_poison` |  | all |  |
| `attack.slash` | whole number | `attack_slash` |  | all |  |
| `attack.slow` | whole number | `attack_slow` |  | all |  |
| `attack.weapon_magic` | whole number | `attack_weaponmagic` |  | all |  |

## Group `bonus`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `bonus.absorb_percent` | whole number | `absorb` |  | weapon, shield | Percent of damage removed; the total stops at 90 |
| `bonus.absorb_percent_increase` | whole number | `absorb_add` |  | weapon, shield | Only on variants: added to the base item's bonus.absorb_percent |
| `bonus.armor_class` | whole number | `ac` |  | food, weapon, armor, shield, helmet, pants, amulet, cloak, boots, gloves, bracers, girdle |  |
| `bonus.armor_class_increase` | whole number | `ac_add` |  | weapon, armor, shield, helmet, pants, cloak, boots, bracers | Only on variants: added to the base item's bonus.armor_class |
| `bonus.attuned_spell_paths` | any of: protection, fire, frost, electricity, missiles, self, summoning, abjuration, restoration, detonation, mind, creation, teleportation, information, transmutation, transference, turning, wounding, death, light | `path_attuned` |  | helmet, amulet, ring |  |
| `bonus.block` | whole number | `block` |  | weapon, shield | Raises the chance to block a hit; not a percentage |
| `bonus.block_increase` | whole number | `block_add` |  | weapon, shield | Only on variants: added to the base item's bonus.block |
| `bonus.constitution` | whole number | `con` |  | potion, food, weapon, armor, shield, helmet, pants, drink, ring, cloak, gloves, bracers, girdle, disease |  |
| `bonus.damage` | whole number | `dam` |  | food, ring, shield |  |
| `bonus.damage_increase` | whole number | `dam_add` |  | gloves | Only on variants: added to the base item's bonus.damage |
| `bonus.dexterity` | whole number | `dex` |  | potion, food, weapon, armor, shield, helmet, pants, drink, ring, cloak, gloves, bracers, girdle, disease |  |
| `bonus.health_regeneration` | whole number | `hp` |  | trinket, ring | Points, not health per second |
| `bonus.hit_bonus` | whole number | `wc` |  | food, shield, amulet, ring |  |
| `bonus.hit_bonus_increase` | whole number | `wc_add` |  | gloves | Only on variants: added to the base item's bonus.hit_bonus |
| `bonus.intelligence` | whole number | `int` |  | rod, food, weapon, armor, shield, helmet, pants, amulet, ring, cloak, gloves, bracers, girdle, disease |  |
| `bonus.is_blinded` | yes or no | `is_blind` |  | helmet |  |
| `bonus.is_stealthy` | yes or no | `stealth` |  | ring, boots |  |
| `bonus.mana_regeneration` | whole number | `sp` |  | helmet, amulet, trinket, ring | Points, not mana per second |
| `bonus.max_health` | whole number | `maxhp` |  | food, armor, trinket, drink, ring, boots, girdle |  |
| `bonus.max_mana` | whole number | `maxsp` |  | food, trinket |  |
| `bonus.power` | whole number | `pow` |  | potion, food, weapon, armor, shield, helmet, pants, amulet, drink, ring, cloak, gloves, bracers, girdle |  |
| `bonus.reflects_missiles` | yes or no | `reflect_missile` |  | amulet |  |
| `bonus.reflects_spells` | yes or no | `reflect_spell` |  | shield, helmet |  |
| `bonus.repelled_spell_paths` | any of: protection, fire, frost, electricity, missiles, self, summoning, abjuration, restoration, detonation, mind, creation, teleportation, information, transmutation, transference, turning, wounding, death, light | `path_repelled` |  | amulet, ring |  |
| `bonus.saves_life_once` | yes or no | `lifesave` |  | amulet | The item is destroyed when it saves its wearer |
| `bonus.sees_in_dark` | yes or no | `can_see_in_dark` |  | food, armor, helmet, ring |  |
| `bonus.sees_invisible` | yes or no | `see_invisible` |  | food |  |
| `bonus.sees_through_walls` | yes or no | `xrays` |  | helmet | Sees through walls up to 3 tiles away |
| `bonus.speed` | whole number | `exp` |  | armor, drink, ring, boots | Points, not actions per second; positive ones also raise the speed limit |
| `bonus.speed` | whole number | `exp` |  | lasting_effect | An amount, not a rate. Negative: speed is divided by 1 plus its size, so -1 halves it. Positive adds a fixed step |
| `bonus.strength` | whole number | `str` |  | potion, food, weapon, armor, shield, helmet, pants, drink, ring, cloak, gloves, bracers, girdle, disease |  |
| `bonus.sustenance` | whole number | `food` |  | amulet, ring, cloak | Shown to players, but hunger is off, so it has no effect |

## Group `book`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `book.is_already_read` | yes or no | `no_skill_ident` |  | book | Reading it gives no experience |

## Group `building`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `building.builds` | definition | `slaying` |  | building_material |  |
| `building.kind` | one of: floor, wall, item, window; missing means none of them | `sub_type` |  | building_material |  |

## Group `casts`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `casts.charges` | whole number | `hp` |  | rod |  |
| `casts.charges_per_second` | number | `speed` | times 8 | rod | How fast used charges come back |
| `casts.effect_seconds` | number | `food` | times 62.5 | potion | Always at least 62.5, and three times as long when cursed. Only for potions without a spell |
| `casts.is_thrown` | yes or no | `is_thrown` |  | potion | It cannot be thrown |
| `casts.max_charges` | whole number | `maxhp` |  | rod | Generating the item adds a random number from 0 to this on top. 0: unlimited |
| `casts.potion_kind` | one of: potion, balm, dust | `sub_type` |  | potion |  |
| `casts.range` | whole number | `last_sp` |  | potion | Only shown as "range+7"; potions and dust can no longer be thrown |
| `casts.spell` | spell definition | `sp` |  | rod, potion, spell_book, wand, scroll | Missing: a random spell is picked when the item is generated. A plain potion gets an effect instead, and a scroll becomes a random kind of scroll |
| `casts.spell` | definition | `spell_id` |  | rod, potion, scroll | Missing: a random spell is picked when the item is generated. A plain potion gets an effect instead, and a scroll becomes a random kind of scroll |
| `casts.use_delay_seconds` | number | `last_grace` | times 0.125 | rod, wand |  |

## Group `container`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `container.kind` | one of: normal, corpse, player_corpse, quiver, owned_by_player, corpse_owned_by_player, owned_by_party, corpse_owned_by_party | `sub_type` |  | container |  |
| `container.look_when_open` | definition | `other_arch` |  | container |  |
| `container.max_weight_kg` | number | `container` | times 0.001 | container | 0: unlimited |
| `container.only_holds` | text | `race` |  | container | On a corpse: the race it is for instead |
| `container.only_holds_kind` | a kind | `food` |  | container | Holds only this kind of object. Only with container.only_holds |
| `container.treasure_level` | whole number | `level` |  | container | Level of random treasure inside it that has no level of its own. 0: that of whatever holds this, or the difficulty of the map |
| `container.weight_factor` | number | `weapon_speed` |  | container | 0.85 means the contents weigh 85% of normal |

## Group `creator`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `creator.has_unlimited_uses` | yes or no | `lifesave` |  | creator |  |
| `creator.skips_existing_items` | yes or no | `one_drop` |  | creator |  |
| `creator.uses` | whole number | `hp` |  | creator | Ignored with creator.has_unlimited_uses |

## Group `detector`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `detector.match_name` | text | `slaying` |  | detector |  |
| `detector.removes_match` | yes or no | `last_heal` |  | detector | Removes one from a stack |

## Group `director`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `director.turn_steps` | whole number | `maxsp` |  | director | 45-degree steps per trigger. 0: does not turn |

## Group `disease`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `disease.damage` | whole number | `dam` |  | disease | The damage per action is rolled once, from 1 to this, when the symptoms start. Negative: percent of the victim's full health, never deadly |
| `disease.drops` | definition | `other_arch` |  | disease | Left under the victim on every action |
| `disease.duration_actions` | whole number | `food` |  | disease | -1: until cured. Every new infection is set to -1, whatever is written here |
| `disease.infection_chance_in_127` | whole number | `wc` |  | disease | Chance of N in 127 per action and creature in range |
| `disease.infection_chance_loss` | whole number | `last_grace` |  | disease | Taken off the infection chance with every generation |
| `disease.infection_range` | whole number | `magic` |  | disease | Tiles; the sign is dropped. Positive also grows with the caster's strength, negative does not |
| `disease.infects_races` | text | `race` |  | disease | Race or creature names separated by commas. "*": everything that is not undead |
| `disease.mana_loss` | whole number | `maxsp` |  | disease | Per action. Negative: percent of the victim's full mana |
| `disease.speed_percent` | whole number | `last_sp` |  | disease | Speed the victim keeps, so 50 is half speed. 0: no slowdown. Getting worse lowers it, down to 10. With several diseases the lowest counts |
| `disease.survives_outside_actions` | whole number | `maxhp` |  | disease | Actions it lasts without a host |
| `disease.worsening_percent` | whole number | `ac` |  | disease | Added to the severity on every action; each time all effects are multiplied by the severity again |

## Group `door`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `door.is_closed` | yes or no | `door_closed` |  | all |  |
| `door.sound` | one of: door, silent | `sub_type` |  | door | Any value but 0 is silent |
| `door.stays_open_seconds` | number | `sp` | times 1.25 | door | Starts again while something is in the way. Closing takes 0.25 s more |

## Group `drop`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `drop.chance_one_in` | whole number | `container` |  | random_drop | 0: always. Decided when the monster spawns; only works in the inventory of a spawned monster |

## Group `duplicator`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `duplicator.multiplier` | whole number | `level` |  | duplicator | 0: destroys the objects |
| `duplicator.target` | definition | `slaying` |  | duplicator |  |

## Group `effect`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `effect.blinds` | yes or no | `is_blind` |  | lasting_effect |  |
| `effect.bounces_off_walls` | yes or no | `reflecting` |  | lightning |  |
| `effect.confuses` | yes or no | `confused` |  | lasting_effect |  |
| `effect.duration_actions` | whole number | `food` |  | lasting_effect | Counted in the effect's own actions; only with effect.expires. Hitting again adds to it |
| `effect.expires` | yes or no | `is_used_up` |  | poisoning, lasting_effect | Otherwise it lasts until something removes it |
| `effect.explodes_into` | definition | `other_arch` |  | spell_bullet |  |
| `effect.fork_chance_percent` | whole number | `dex` |  | lightning | Per step; 10 less after each fork |
| `effect.fork_left_chance_percent` | whole number | `con` |  | lightning | When it forks; otherwise it forks right |
| `effect.hits_per_second` | number | `speed` | times 8 | spell_cone | 0: never hits by itself, only when stepped on |
| `effect.is_active` | yes or no | `applied` |  | lasting_effect | An effect that is not active does nothing |
| `effect.is_permanent` | yes or no | `lifesave` |  | spell_cone | Otherwise it spreads and fades like a spell |
| `effect.is_spell` | yes or no | `is_spell` |  | spell_bullet, lightning | What reflects spells can turn it back |
| `effect.only_harms_race` | text | `race` |  | spell_cone |  |
| `effect.pulses_per_second` | number | `speed` | times 8 | poisoning |  |
| `effect.range` | whole number | `last_sp` |  | spell_bullet | In tiles |
| `effect.shots_per_second` | number | `speed` | times 8 | spell_swarm |  |
| `effect.slowdown_seconds` | number | `exp` | times 0.125 | spell_cone | How long a creature is held up when it steps on. Only with effect.slows_creatures |
| `effect.slows_creatures` | yes or no | `slow_move` |  | spell_cone | Also turns off the damage for stepping on it; hits per second still hurt |
| `effect.slows_only_creatures_on` | any of: ground, water, underwater, fire, inside_fire, clouds, shallow_water | `terrain_flag` |  | spell_cone | Slows only creatures whose can_move_on shares one of these. 0: all creatures. Only with effect.slows_creatures |

## Group `event`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `event.ai_actions` | any of: random_move, guard_stop | `path_attuned` |  | event | Only read when event.trigger is ai |
| `event.inventory_is_shop_stock` | yes or no | `stock` |  | event | A merchant sells what is inside this event. Read by the script python/Merchant.py:76, which sets it to 0 once the stock is laid out |
| `event.option` | text | `slaying` |  | event, map_event | Passed to the script |
| `event.script` | text | `race` |  | event, map_event | Where the script is a talk, `event.dialogue` names its definition instead, and where it is a trigger, `event.does` |
| `event.trigger` | one of: none, apply, attack, death, drop, pickup, say, stop, time, throw, trigger, close, quest, ask_show, ai | `sub_type` |  | event |  |
| `event.trigger` | one of: enter, leave, reset, spell_cast, skill_used, drop, pickup, put_in_container, apply, login, drop_command, take_command, examine; missing means none of them | `sub_type` |  | map_event | Things that happen anywhere on the map |

## Group `exit`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `exit.lands_one_step_ahead` | yes or no | `xrays` |  | exit | Only with exit.level_change: one step in its direction, or against it when going up |
| `exit.leads_to_personal_map` | yes or no | `last_eat` |  | exit | Each player gets their own copy of the map |
| `exit.level_change` | one of: none, north, east, south, west, northeast, southeast, southwest, northwest, up, down | `last_heal` |  | exit | Leads to the same spot on that neighboring map and ignores exit.x/exit.y; only used without exit.map |
| `exit.map` | text | `slaying` |  | exit | Map path, may be relative. "/random/" makes a random map from the settings in its text |
| `exit.pair_group` | whole number | `sub_type` |  | exit | Without a destination it leads to a random exit with the same number within 5 tiles. 0: none |
| `exit.sets_respawn_point` | yes or no | `damned` |  | exit |  |
| `exit.sound` | text | `race` |  | exit |  |
| `exit.x` | whole number | `hp` |  | exit | -1: not set. Without exit.map and exit.level_change, x and y are on the same map |
| `exit.y` | whole number | `sp` |  | exit | -1: not set |

## Group `faction`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `faction.name` | faction | `faction` |  | all |  |

## Group `food`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `food.health_restored` | whole number | `hp` |  | food, drink | Takes health instead when cursed |
| `food.mana_restored` | whole number | `sp` |  | food, drink | Takes mana instead when cursed |
| `food.nutrition` | whole number | `food` |  | food, drink, flesh | Heals 1 health per 50, but only counts what fits below a fullness of 999. Hunger is off, so fullness never drops by itself |

## Group `gate`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `gate.blocks_view_when_closed` | yes or no | `ac` |  | gate |  |
| `gate.closes_when_activated` | yes or no | `maxsp` |  | gate | Off: opens. No effect with gate.returns_after_seconds, where every trigger just reverses it |
| `gate.returns_after_seconds` | number | `maxhp` | times 0.25 | gate | 0: stays until triggered again |
| `gate.start_picture` | whole number | `state` |  | gate | Same number as gate.start_step in all content; replaced by it at the first move |
| `gate.start_step` | whole number | `wc` |  | gate | How far it is closed at first: 0 is open, the last picture is closed |

## Group `inventory_check`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `inventory_check.blocks_passage` | yes or no | `last_grace` |  | inventory_check | Whoever does not meet the condition cannot enter |
| `inventory_check.compares_key` | yes or no | `sp` |  | inventory_check, sign | Otherwise the name of the item is compared |
| `inventory_check.lets_creatures_pass` | yes or no | `xrays` |  | inventory_check | Only with inventory_check.blocks_passage |
| `inventory_check.looks_for` | text | `slaying` |  | inventory_check, sign | A key text or a name, see inventory_check.compares_key |
| `inventory_check.match_definition` | definition | `race` |  | sign |  |
| `inventory_check.must_have_item` | yes or no | `last_sp` |  | inventory_check | Off: whoever has the item does not meet the condition |
| `inventory_check.must_have_item` | yes or no | `last_sp` | reversed | sign | Off: whoever has the item does not meet the condition |
| `inventory_check.takes_item` | yes or no | `last_heal` |  | inventory_check | Takes one when stepped on; only with inventory_check.must_have_item |

## Group `light`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `light.becomes_when_burnt_out` | definition | `other_arch` |  | lamp | Also gives the look when put out, if that object has light.provides_unlit_look |
| `light.burns_out` | yes or no | `last_eat` |  | lamp |  |
| `light.color` | text | `light_color` |  | all |  |
| `light.fuel` | whole number | `food` |  | lamp | Used up only if light.burns_out |
| `light.fuel_capacity` | whole number | `maxhp` |  | lamp |  |
| `light.fuel_per_second` | number | `speed` | times 8 | lamp | A lit light without it never burns down. Classic only counts while its picture is the first of its animation, so a lamp with two pictures burns half as fast |
| `light.provides_unlit_look` | one of: no, yes, burnt_out | `sub_type` |  | lamp | Only "yes" has an effect, read on the object that light.becomes_when_burnt_out names |
| `light.strength` | whole number | `glow_radius` |  | armor, shield, inorganic, mana_crystal | Light it gives off; a player carrying it is lit too. Negative darkens |
| `light.strength` | whole number | `glow_radius` |  | lamp | Its brightness now. 0: not lit |
| `light.strength` | whole number | `glow_radius` |  | monster, spawned_monster, spell_bullet, lightning, spell_cone | A strength step from the light tables, not exact tiles; negative darkens |
| `light.strength` | whole number | `glow_radius` |  | door, wall_caster, exit, floor, wall, light_source, misc | Light it gives off. Negative darkens. 0: none |
| `light.strength_when_lit` | whole number | `last_sp` |  | lamp | 0: cannot be lit |

## Group `map_area`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `map_area.extends_east` | whole number | `hp` |  | map_area | Tiles beyond its own |
| `map_area.extends_south` | whole number | `sp` |  | map_area | Tiles beyond its own |
| `map_area.map_name` | text | `race` |  | map_area |  |
| `map_area.music` | text | `slaying` |  | map_area | No_music: none |
| `map_area.toggles_harmful_magic_ban` | yes or no | `stand_still` |  | map_area | Forbids harmful spells, or allows them if the whole map forbids them |
| `map_area.weather` | text | `title` |  | map_area | None: no weather |

## Group `map_label`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `map_label.extends_east` | whole number | `path_attuned` |  | map_label | Tiles |
| `map_label.extends_south` | whole number | `path_repelled` |  | map_label | Tiles |
| `map_label.kind` | one of: label, tooltip, hidden_area; missing means none of them | `sub_type` |  | map_label |  |
| `map_label.offset_x` | whole number | `last_heal` |  | map_label | Tiles; labels only |
| `map_label.offset_y` | whole number | `last_sp` |  | map_label | Tiles; labels only |
| `map_label.outline_color` | text | `slaying` |  | map_label | Missing: #ff0000. Needs map_label.outline_width |
| `map_label.outline_width` | whole number | `item_skill` |  | map_label | 0: none |
| `map_label.spans_to_same_name` | yes or no | `stand_still` |  | map_label | Tooltips without a size: covers the area up to the other map labels with the same name |

## Group `marker`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `marker.duration_seconds` | number | `food` | times 12.5 | marker | How long the mark in marker.gives_key lasts. 0: for ever |
| `marker.gives_key` | text | `race` |  | marker | Gives an invisible mark with this text, which works as a key |
| `marker.removes_key` | text | `slaying` |  | marker | Removes the mark with this text |

## Group `mirror`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `mirror.scale_percent` | whole number | `last_heal` |  | magic_mirror | 0: normal size |
| `mirror.scaled_layers` | any of: floor, floor_mask, item, second_item, wall, creature, effect | `path_attuned` |  | magic_mirror | Which layers mirror.scale_percent applies to |
| `mirror.target_map` | text | `slaying` |  | magic_mirror | Map path, may be relative. Missing: its own map |
| `mirror.target_x` | whole number | `hp` |  | magic_mirror | -1: its own x |
| `mirror.target_y` | whole number | `sp` |  | magic_mirror | -1: its own y |

## Group `monster`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `monster.ability_chance_one_in` | whole number | `dex` |  | monster, spawned_monster | A 1 in N chance per action to try a spell or its bow when it has an enemy, or a friend to cast on. The bow needs another 1 in 4. 0: never. Also changes the hit bonus of its arrows |
| `monster.always_leaves_corpse` | yes or no | `corpse_forced` |  | spawned_monster | Also when Classic would leave none, such as when no player killed it |
| `monster.attacks_only_when_provoked` | yes or no | `unaggressive` |  | monster, spawned_monster |  |
| `monster.attacks_only_when_provoked` | yes or no | `unaggressive` |  | god | Only visible in a random bestiary, which lists gods among the creatures |
| `monster.attacks_per_second` | number | `weapon_speed` | times 8 | monster, spawned_monster | Upper limit for melee hits; it still needs an action for each |
| `monster.base_actions_per_second` | number | `speed` | times 8 | monster, spawned_monster | It really acts at 2 x this when calm and 4 x this when it has an enemy (1 x and 3 x if slowed) |
| `monster.base_actions_per_second` | number | `speed` | times 8 | god | Only visible in a random bestiary, which lists gods among the creatures |
| `monster.behavior` | any of: casts_on_friends, opens_doors, prefers_dark_paths, uses_exits, uses_secret_passages, guards_gate | `behavior` |  | monster, spawned_monster, player | Guards_gate is also switched on by an event with event.ai_actions guard_stop. prefers_dark_paths only matters for choosing a path |
| `monster.can_cast_spells` | yes or no | `can_cast_spell` |  | monster, spawned_monster | Needs an ability in its inventory; also shown when examined |
| `monster.can_cast_spells` | yes or no | `can_cast_spell` |  | god | Only visible in a random bestiary, which lists gods among the creatures |
| `monster.can_use_bows` | yes or no | `can_use_bow` |  | monster, spawned_monster |  |
| `monster.can_use_weapons` | yes or no | `can_use_weapon` |  | monster, spawned_monster, player |  |
| `monster.can_use_weapons` | yes or no | `can_use_weapon` |  | god | Only visible in a random bestiary, which lists gods among the creatures |
| `monster.can_wear_armor` | yes or no | `can_use_armour` |  | monster, spawned_monster, player |  |
| `monster.can_wear_armor` | yes or no | `can_use_armour` |  | god | Only visible in a random bestiary, which lists gods among the creatures |
| `monster.extra_cast_delay_actions` | whole number | `magic` |  | monster, spawned_monster | Added after every spell; counted in the monster's own actions, not in time |
| `monster.fighting_style` | one of: approach, keep_distance, run_in_then_retreat, hit_and_run, wait_then_attack, rush, charge, keep_distance_until_hurt, wait_and_keep_away | `attack_move_type` |  | spawned_monster | How it moves while it has an enemy. rush and charge do the same; keep_distance_until_hurt retreats for good below flees_below_health_percent |
| `monster.flees_below_health_percent` | whole number | `run_away` |  | monster, spawned_monster | 0: never flees |
| `monster.health_per_six_actions` | whole number | `con` |  | monster, spawned_monster | Health regained on every sixth action. 0: never regains health |
| `monster.hits_back` | yes or no | `hitback` |  | spawned_monster | Whoever hits it in melee takes random damage, from 0 up to this monster's damage |
| `monster.is_creature` | yes or no | `monster` |  | monster, spawned_monster, none | It counts as alive: it can be hit and it blocks other creatures. False makes it scenery that still moves |
| `monster.is_creature` | yes or no | `monster` |  | god | Its only effect is that bestiaries can list the god |
| `monster.is_friendly` | yes or no | `friendly` |  | spawned_monster | Only skips the growl when it starts to fight and shows (friendly) when examined. Who it attacks depends on its faction |
| `monster.leaves_corpse` | yes or no | `corpse` |  | monster, spawned_monster | The corpse type comes from its race |
| `monster.mana_regeneration_per_second` | number | `pow` | times 0.5 | monster, spawned_monster | 0: never regains mana |
| `monster.movement_pattern` | one of: none, small_circle, large_circle, pace_horizontally, pace_horizontally_long, straight_until_blocked, random, pace_vertically, pace_vertically_long, waypoints | `movement_type` |  | spawned_monster | How it moves while it has no enemy; stands_still overrides it. straight_until_blocked goes north, and one step in a random direction when blocked |
| `monster.never_attacks` | yes or no | `no_attack` |  | spawned_monster |  |
| `monster.sight_range` | whole number | `item_power` |  | monster, spawned_monster | Tiles at which it notices enemies; 3 more once fighting, half when asleep or blind, at most 35 |
| `monster.stands_still` | yes or no | `stand_still` |  | spawned_monster | It still attacks enemies within reach |
| `monster.wander_distance_x` | whole number | `item_race` |  | spawned_monster | Tiles from its home. With both at 0 there is no limit; if only one is 0, it never wanders along that axis |
| `monster.wander_distance_y` | whole number | `item_level` |  | spawned_monster | Tiles from its home. With both at 0 there is no limit; if only one is 0, it never wanders along that axis |
| `monster.wanders` | yes or no | `random_move` |  | monster, spawned_monster | A movement_pattern takes priority |

## Group `mover`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `mover.freeze_seconds` | number | `maxsp` | times 0.125 | mover | Only with mover.freezes, where 0 means 0.25 s |
| `mover.freezes` | yes or no | `sp` |  | mover | Whoever is moved cannot act for mover.freeze_seconds |
| `mover.keeps_walking_direction` | yes or no | `xrays` |  | mover | Only without a direction; otherwise the direction is random |
| `mover.moves_creatures` | yes or no | `hp` |  | mover |  |
| `mover.moves_players` | yes or no | `level` |  | mover |  |
| `mover.only_moves_periodically` | yes or no | `is_magical` |  | mover | Does nothing at the moment it is stepped on |
| `mover.stops_at_walls` | yes or no | `stand_still` |  | mover |  |

## Group `outline`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `outline.color` | text | `glow` |  | all |  |
| `outline.pulse_seconds` | number | `glow_speed` | times 0.125 | all |  |

## Group `part`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `part.number` | whole number | `mpart_nr` |  | all |  |
| `part.shape` | whole number | `mpart_id` |  | all |  |

## Group `pedestal`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `pedestal.match_definition` | definition | `race` |  | pedestal |  |
| `pedestal.match_kind` | a kind | `hp` |  | pedestal | Every match_ setting that is present must fit |
| `pedestal.match_name` | text | `slaying` |  | pedestal | Exact name |

## Group `protection`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `protection.acid` | whole number | `protect_acid` |  | all | Percent |
| `protection.blind` | whole number | `protect_blind` |  | all | Percent |
| `protection.chaos` | whole number | `protect_chaos` |  | all | Percent |
| `protection.cleave` | whole number | `protect_cleave` |  | all | Percent |
| `protection.cold` | whole number | `protect_cold` |  | all | Percent |
| `protection.confusion` | whole number | `protect_confusion` |  | all | Percent |
| `protection.divine_power` | whole number | `protect_godpower` |  | all | Percent |
| `protection.drain` | whole number | `protect_drain` |  | all | Percent |
| `protection.electricity` | whole number | `protect_electricity` |  | all | Percent |
| `protection.fire` | whole number | `protect_fire` |  | all | Percent |
| `protection.force` | whole number | `protect_force` |  | all | Percent |
| `protection.impact` | whole number | `protect_impact` |  | all | Percent |
| `protection.internal` | whole number | `protect_internal` |  | all | Percent |
| `protection.life_steal` | whole number | `protect_lifesteal` |  | all | Percent |
| `protection.magic` | whole number | `protect_magic` |  | all | Percent |
| `protection.paralyze` | whole number | `protect_paralyze` |  | all | Percent |
| `protection.pierce` | whole number | `protect_pierce` |  | all | Percent |
| `protection.poison` | whole number | `protect_poison` |  | all | Percent |
| `protection.slash` | whole number | `protect_slash` |  | all | Percent |
| `protection.slow` | whole number | `protect_slow` |  | all | Percent |
| `protection.weapon_magic` | whole number | `protect_weaponmagic` |  | all | Percent |

## Group `quest`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `quest.kind` | one of: none, kill, item, item_drop, special | `sub_type` |  | quest |  |
| `quest.title` | text | `race` |  | quest | Without it the object's name is used |

## Group `requires`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `requires.level` | whole number | `item_level` |  | bow, weapon, armor, shield, helmet, amulet, ring, cloak, boots, gloves, girdle | Level of requires.skill if set, otherwise of the character |
| `requires.level` | whole number | `level` |  | spell | Level of the wizardry skill |
| `requires.minimum_level` | whole number | `item_level_art` |  | weapon, armor, shield, helmet, pants, amulet, ring, cloak, boots, gloves, bracers, girdle | Only on variants of a base item. Above 0: requires.level becomes the higher of the base item's and this. 0 or below: requires.level is set to exactly minus this |
| `requires.skill` | skill definition | `item_skill` |  | bow, weapon, ring, shield | Also the skill a weapon is used with |

## Group `shop`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `shop.generates_stock` | yes or no | `auto_apply` |  | shop_floor | Makes the goods when the map loads. Only in a shop that `trade.json` does not name, see WORLD_TRADE.md |
| `shop.has_no_artifacts` | yes or no | `damned` |  | shop_floor |  |
| `shop.item_level` | whole number | `exp` |  | shop_floor | 0: difficulty of the map |
| `shop.stock` | treasure list | `randomitems` |  | shop_floor |  |
| `shop.stock_is_limited` | yes or no | `cursed` |  | shop_floor | Off: every purchase is a copy and the goods stay |

## Group `sign`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `sign.accepts_neighboring_directions` | yes or no | `splitting` |  | sign | Also works 45 degrees to either side; only with a direction and is_hidden_from_players |
| `sign.notice.command` | text | `notification_action` |  | all |  |
| `sign.notice.shortcut` | text | `notification_shortcut` |  | all |  |
| `sign.notice.shown_seconds` | number | `notification_delay` | times 0.001 | all |  |
| `sign.notice.text` | text | `notification_message` |  | all |  |
| `sign.sound` | text | `title` |  | sign | Sound file. "immunity" on the immunity definition is no sound: it marks an immunity to a disease |
| `sign.uses` | whole number | `food` |  | sign | 0: unlimited |

## Group `skill`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `skill.attack_delay_seconds` | number | `last_grace` | times 0.125 | skill |  |
| `skill.ink` | whole number | `food` |  | skill_item | One is used per written byte |
| `skill.ink_capacity` | whole number | `maxhp` |  | skill_item |  |
| `skill.is_ignored_for_character_level` | yes or no | `stand_still` |  | skill |  |
| `skill.tool_action` | one of: remove, build; missing means none of them | `sub_type` |  | skill_item |  |
| `skill.used_with` | skill definition | `sp` |  | skill_item |  |

## Group `sky_light`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `sky_light.lets_through` | text | `celestial_transmission` |  | all |  |
| `sky_light.lets_through_closed` | text | `celestial_transmission_closed` |  | all |  |
| `sky_light.lets_through_open` | text | `celestial_transmission_open` |  | all |  |
| `sky_light.opening` | text | `celestial_aperture_id` |  | all | A unique number of this window or door |

## Group `sound`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `sound.file` | text | `race` |  | ambient_sound |  |
| `sound.is_heard_through_walls` | yes or no | `xrays` |  | ambient_sound |  |
| `sound.plays_when` | text | `match` |  | ambient_sound | A condition on hour and minute, worked out left to right without precedence |
| `sound.range` | whole number | `item_level` |  | ambient_sound | Tiles; the client plays it out to 1.5 times this, at least 1 |
| `sound.volume_percent` | whole number | `item_condition` |  | ambient_sound | Can be above 100 |

## Group `spawn`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `spawn.alert_group` | text | `title` |  | spawn_point | When one monster of the group finds an enemy, the whole group on the map attacks it |
| `spawn.chance_one_in` | whole number | `last_grace` |  | spawn_point | Chance per try. 0: always |
| `spawn.first_try_is_certain` | yes or no | `last_sp` | -1 is yes | spawn_point | Ignores spawn.chance_one_in until the first monster appears |
| `spawn.hours` | text | `spawn_time` |  | spawned_monster | "H:MM - H:MM" in game time with the last minute included, may run past midnight. Outside these hours the spawn point removes the monster at its next successful try |
| `spawn.level_color` | one of: none, green, blue, yellow, orange, red, purple | `item_condition` |  | spawned_monster | Gives a random level that has this color for the map's difficulty, but never below level. none: exactly level |
| `spawn.link_object` | definition | `other_arch` |  | spawn_point | Hidden object put in the monster to tie it to its spawn point; always spawn_info |
| `spawn.tiles_tried` | whole number | `last_heal` |  | spawn_point | Where the monster may appear if the spot is taken, nearest first. 1: only the spot itself; 9: also the tiles around it |
| `spawn.tries_per_second` | number | `speed` | times 8 | spawn_point | 0: only when its connection is triggered |
| `spawn.weight` | whole number | `object_int1` |  | spawned_monster | Chance compared with the other monsters of the spawn point; anything below 1 counts as 1 |

## Group `start`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `start.map` | text | `slaying` |  | start_map | The map new characters start on |
| `start.x` | whole number | `hp` |  | start_map |  |
| `start.y` | whole number | `sp` |  | start_map |  |

## Group `switch`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `switch.reset_seconds` | number | `exp` | times 0.125 | pedestal, button | -1: stays pressed forever; 0: no timed reset |
| `switch.reset_seconds` | number | `exp` | times 0.125 | lever | -1: stays pressed forever; 0: no timed reset. One with a key can be used again before the reset |
| `switch.resets_at_once` | yes or no | `connect_reset` |  | pedestal |  |
| `switch.searches_neighbor_maps` | any of: north, east, south, west, northeast, southeast, southwest, northwest, up, down | `path_repelled` |  | pedestal, button, lever | Also triggers the same connection on these neighboring maps |
| `switch.toggles_wall_casters` | yes or no | `last_eat` |  | pedestal, button, lever | Connected wall casters are switched on or off instead of turned; no other effect |

## Group `trap`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `trap.concealment` | whole number | `int` |  | trap | How hard it is to find, at least its level; 1 or less means already visible. A trap made from a treasure list gets a new value |
| `trap.damage` | whole number | `dam` |  | trap | Health at level scale: x 1.5 and x the damage factor of its level. Only without a spell |
| `trap.diseases` | treasure list | `randomitems` |  | trap | Diseases the victim catches. Only without a spell |
| `trap.spell` | spell definition | `sp` |  | trap | Missing: no spell; the trap does trap.damage and gives trap.diseases |
| `trap.uses` | whole number | `hp` |  | trap | -1: unlimited; 0: never goes off |

## Group `treasure`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `treasure.chest_level` | whole number | `level` |  | treasure | Level of the treasure. 0: that of whatever holds it, or the difficulty of the map |
| `treasure.list` | treasure list | `randomitems` |  | treasure |  |
| `treasure.opens_on_load` | yes or no | `auto_apply` |  | treasure | Turns into its treasure as soon as the map loads |
| `treasure.quality_level` | whole number | `exp` |  | treasure | Only with treasure.opens_on_load. 0: its level, that of whatever holds it, or the difficulty of the map |

## Group `wall_caster`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `wall_caster.is_active` | yes or no | `last_eat` |  | wall_caster |  |
| `wall_caster.spell` | spell definition | `dam` |  | wall_caster | Missing: casts nothing |
| `wall_caster.turn_steps` | whole number | `maxsp` |  | wall_caster | 45-degree steps it turns each time it is triggered, unless the switch has switch.toggles_wall_casters. 0: does not turn |

## Group `waypoint`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `waypoint.arrival_distance` | whole number | `maxsp` |  | waypoint | Tiles. 0: exactly on the spot |
| `waypoint.is_active` | yes or no | `cursed` |  | waypoint | The one the monster is walking to now |
| `waypoint.map` | text | `slaying` |  | waypoint | Empty: the map the monster is on |
| `waypoint.next` | text | `title` |  | waypoint | Name of the next waypoint |
| `waypoint.wait_actions` | whole number | `wc` |  | waypoint | Counted in the monster's own actions, not in time |
| `waypoint.x` | whole number | `hp` |  | waypoint |  |
| `waypoint.y` | whole number | `sp` |  | waypoint |  |

## Group `weapon`

| Field | Value | Classic | Changed | Kinds | Notes |
|---|---|---|---|---|---|
| `weapon.ammunition_type` | text | `race` |  | ammunition, bow | Bow and ammunition must have the same word; a container with this word in container.only_holds accepts it |
| `weapon.attack_delay_increase_seconds` | number | `last_grace_add` | times 0.125 | ammunition | Only on variants: added to the base item's weapon.attack_delay_seconds |
| `weapon.attack_delay_seconds` | number | `last_grace` | times 0.125 | ammunition | Added to the bow's delay |
| `weapon.attack_delay_seconds` | number | `last_grace` | times 0.125 | weapon |  |
| `weapon.attack_delay_seconds` | number | `sp` | times 0.125 | bow | The ammunition's delay is added |
| `weapon.bounces_off_walls` | yes or no | `reflecting` |  | ammunition |  |
| `weapon.break_chance_one_in` | whole number | `last_eat` |  | ammunition | 50 means it breaks in 1 of 50 shots. 0: never breaks |
| `weapon.damage` | whole number | `dam` |  | ammunition, bow | Plain points for players. Bow and ammunition damage are added together |
| `weapon.damage` | whole number | `dam` |  | weapon | Plain points for players; a monster's total damage, including its weapon, is divided by 10 |
| `weapon.damage_increase` | whole number | `dam_add` |  | ammunition, weapon | Only on variants: added to the base item's weapon.damage |
| `weapon.hit_bonus` | whole number | `wc` |  | ammunition, bow, weapon |  |
| `weapon.hit_bonus_increase` | whole number | `wc_add` |  | ammunition, bow, weapon | Only on variants: added to the base item's weapon.hit_bonus |
| `weapon.hit_range` | whole number | `wc_range` |  | ammunition | Only used when thrown; ammunition takes the bow's |
| `weapon.hit_range` | whole number | `wc_range` |  | bow |  |
| `weapon.is_assassin_weapon` | yes or no | `is_assassin` |  | ammunition, weapon | X2.25 instead of x1.75 damage against weapon.slays_race |
| `weapon.is_thrown` | yes or no | `is_thrown` |  | ammunition | Thrown by hand, needs no bow |
| `weapon.is_two_handed` | yes or no | `two_handed` |  | bow, weapon | A shield gives nothing meanwhile |
| `weapon.range` | whole number | `last_sp` |  | ammunition, bow | Tiles; the ranges of the bow, the ammunition and the skill are added together |
| `weapon.slays_race` | text | `slaying` |  | ammunition, weapon | Extra damage (x1.75) against this race. none: a random race is picked when the item is generated |

Next to a number that was changed "times 8", `starts_at_random_moment` says that the
first action comes at a random moment. Classic writes that as a minus sign.

`ability.not_on_itself_in_combat` comes from an ability without a long range
spell. If its short range spell is a friendly one, such as healing, the monster
does not cast it on itself while it has an enemy. It still helps its friends.

## Zone settings

| Setting | Value | Classic | Changed | Notes |
|---|---|---|---|---|
| `region` | text | `region` |  |  |
| `music` | text | `bg_music` |  |  |
| `difficulty` | whole number | `difficulty` |  | Level of its random treasure and creatures |
| `light` | whole number | `light` |  | Daylight or room light; 0 is dark |
| `weather` | text | `weather` |  |  |
| `sky_above` | text | `sky_above` |  | open, sealed, or linked to the map above |
| `forbids_harmful_magic` | yes or no | `no_harm` |  |  |
| `forbids_summoning` | yes or no | `no_summon` |  |  |
| `forbids_magic` | yes or no | `no_magic` |  |  |
| `is_never_saved` | yes or no | `no_save` |  | For maps each player has a copy of: the copy starts afresh each time. No map with this can be reset by force |
| `allows_player_combat` | yes or no | `pvp` |  |  |
| `shows_height_differences` | yes or no | `height_diff` |  |  |
| `login_at_entrance` | yes or no | `fixed_login` |  | Players who log in here start at its entrance |
| `resets_despite_visits` | yes or no | `fixed_resettime` |  | Visits do not put off its next reset |
| `reset_after_seconds` | whole number | `reset_timeout` |  |  |
| `unload_after_seconds` | number | `swap_time` | times 0.125 | After the last player left |

## Treasure lists and factions

A treasure list has `entries`, and `picks_one` if it gives only one of them. A
tried entry is in a list that goes through them all, a picked one in a list that
picks one. Tried entries can hold more entries: `then` for what comes on top if
the entry was given, `otherwise` for what is tried if it was not.

A faction holds its `parents` as a list, the main one first.

## Treasure lists

| Where | Field | Value | Classic | Changed | Notes |
|---|---|---|---|---|---|
| tried item, picked item | `item` | definition | `arch` |  | Wealth becomes coins worth 81 to 120% of its value, times the level in a picked entry, or half the level (rounded down) plus 1 in a tried one |
| tried list, picked list | `list` | treasure list | `list` |  | Goes on with that list |
| tried list, picked list | `is_nothing` | yes or no | `list NONE` |  |  |
| tried item, tried list | `chance_percent` | whole number | `chance` | missing becomes 100 | 100: always. Classic's roll falls one point short, so 65 happens in 64% of cases |
| tried item, tried list | `chance_one_in` | whole number | `chance_fix` |  | 10: a chance of 1 in 10. Stands instead of chance_percent |
| picked item, picked list | `weight` | whole number | `chance` | missing becomes 100 | Its share of the sum of all weights. Classic's roll gives the first entry one more and the last one less |
| picked item, picked list | `minimum_level` | whole number | `difficulty` |  | Level of the monster, chest or map. If an entry is picked below it, Classic picks again, and gives nothing after 11 picks |
| tried item, picked item | `count_up_to` | whole number | `nrof` |  | A random number from 1 to this. Not for an item that is a stack already |
| picked item | `magic_bonus_up_to` | whole number | `magic` |  | Limit of the random magic bonus; higher levels make a high one likelier. Half of it in shops. 1 in 20 comes out negative, which has no limit and curses the item |
| tried item | `magic_bonus` | whole number | `magic_fix` |  | Always this bonus. A negative one also curses the item |
| tried item, tried list, picked item | `artifact_chance_percent` | whole number | `artifact_chance` |  | Of becoming an artifact, on top of the 1 in 20 of every item that is not magical by its definition. 0: never. Food, potions, scrolls and spell books have rules of their own |
| tried item, tried list | `treasure_style` | text | `affinity` |  | Rules out artifacts of another style. Those without a style stay possible |
| tried item | `name` | text | `name` |  | Replaces the item's name, unless it becomes an artifact |
| picked item | `extra_quality_up_to` | whole number | `quality_range` |  | Percent added at random to the quality its material gives, up to 100 in all |
| tried item, tried list, picked item | `quality_percent` | whole number | `material_quality` |  | The item gets a variant of its material with this quality. With quality_spread a number is rolled from here up, and it gets the variant with that quality, or else the first one listed in between. If there is none, it gets the first variant, with exactly this quality |
| tried item, tried list, picked item | `quality_spread` | whole number | `material_range` |  | Up to this much is added to quality_percent at random |

## Factions

| Where | Field | Value | Classic | Changed | Notes |
|---|---|---|---|---|---|
| faction | `gains_percent` | whole number | `modifier` | missing becomes 100 | How much counts here of a change that another faction passes up |
| faction | `kill_reputation` | number | `penalty` | missing becomes -25 | Added to the reputation of a player who kills a member, also in self-defence. Not if a conversation made it attack, or it helped one that a conversation made attack |
| faction | `hostile_up_to_reputation` | number | `threshold` | missing becomes -500 | Members attack a player with this reputation or less. The same size on the positive side makes a player a friend, unless a parent is hostile |
| faction | `is_alliance` | yes or no | `alliance` |  | The factions below it, by their first parent, defend each other and share a bounty |
| enemy | `enemies` | faction | `enemy` |  | Creatures of a faction listed here and members of this one attack each other. A player who is a friend of one loses, for this check only, the size of hostile_up_to_reputation plus 1 |
| parent | `faction` | faction | `parent` |  | Members are also hostile to whoever the parent is hostile to |
| parent | `share_percent` | whole number | `spill` | missing becomes 100 | How much of a change is passed up to this parent, whose gains_percent then applies. A kill is passed up as if this were 100 |
| parent | `shares_kills_the_same` | yes or no | `spill_force` |  | share_percent counts for kills as well |

## Left out

| Classic | Kinds | Why |
|---|---|---|
| `faction_kill_penalty` | all | no code reads it; a faction's own settings decide this |
| `faction_rep` | all | no code reads it; a faction's own settings decide this |
| `is_dust` | all | no code reads it |
| `ac` | god | a god is never placed in the world; the code only looks up its name and definition |
| `ac` | waypoint | the running counter for the wait, not a setting; it always starts at 0 |
| `applied` | quest | no code reads it for a quest |
| `con` | god | a god is never placed in the world; the code only looks up its name and definition |
| `container` | sign | a sign holds nothing |
| `cursed` | door | no code reads a curse on a door |
| `cursed` | map_area | no code reads the building mark since the server stopped drawing several levels |
| `dam` | skill | nothing reads the damage of a skill; unarmed damage starts from the character's own |
| `dam` | god | a god is never placed in the world; the code only looks up its name and definition |
| `dam` | spell_bullet | replaced from the spell table and the caster's level when the spell is cast |
| `dam` | poisoning | always set again when a creature is poisoned |
| `damned` | bed | no code reads it for a bed |
| `damned` | map_area | no code reads the overlook mark since the server stopped drawing several levels |
| `dex` | god | a god is never placed in the world; the code only looks up its name and definition |
| `exp` | god | a god is never placed in the world; the code only looks up its name and definition |
| `exp` | waypoint | no code reads it for a waypoint |
| `food` | inorganic | nothing reads it on goods that cannot be eaten |
| `food` | poisoning | always set again when a creature is poisoned |
| `friendly` | player | only monsters are checked for it |
| `friendly` | wall_caster | only read for monsters |
| `hp` | god | a god is never placed in the world; the code only looks up its name and definition |
| `hp` | spell_bullet | replaced from the spell table and the caster's level when the spell is cast |
| `hp` | lasting_effect | left over from a removed town portal spell; no code or script reads it |
| `hp` | disease | copied to the symptom, but nothing reads it there |
| `hp` | misc | no code reads the health of a misc object |
| `int` | god | a god is never placed in the world; the code only looks up its name and definition |
| `invulnerable` | container | only living things can be attacked |
| `is_cauldron` | container | no code reads it |
| `is_magical` | map_area | no code reads the balcony mark since the server stopped drawing several levels |
| `is_thrown` | misc | it cannot be thrown |
| `item_power` | god | a god is never placed in the world; the code only looks up its name and definition |
| `item_power` | map_area | only maps without a sky model use it, and every map has one |
| `last_eat` | disease | copied to the symptom, but nothing reads it there |
| `last_grace` | potion | potions and dust can no longer be thrown |
| `last_grace` | bow | a bow's delay is its sp plus the ammunition's last_grace |
| `last_grace` | shield | only a weapon has an attack delay |
| `last_grace` | misc | nothing casts or attacks with it |
| `last_heal` | armor, shield, helmet, pants, boots, gloves, bracers | armour no longer slows mana regeneration, which was removed on purpose |
| `last_sp` | lightning | replaced from the spell table and the caster's level when the spell is cast |
| `last_sp` | misc | only a lamp can be lit |
| `level` | god | a god is never placed in the world; the code only looks up its name and definition |
| `level` | spell_bullet, lightning | replaced from the spell table and the caster's level when the spell is cast |
| `level` | poisoning | always set again when a creature is poisoned |
| `level` | misc | no code reads the level of a misc object |
| `maxhp` | god | a god is never placed in the world; the code only looks up its name and definition |
| `other_arch` | sign | only a container changes its look when opened |
| `path_attuned` | god | a god is never placed in the world; the code only looks up its name and definition |
| `path_denied` | spawned_monster | casting refuses denied paths only for players, so a monster casts them anyway |
| `path_denied` | god | a god is never placed in the world; the code only looks up its name and definition |
| `path_repelled` | god | a god is never placed in the world; the code only looks up its name and definition |
| `pow` | god | a god is never placed in the world; the code only looks up its name and definition |
| `race` | god | a god is never placed in the world; the code only looks up its name and definition |
| `random_move` | god | a god is never placed in the world; the code only looks up its name and definition |
| `slaying` | lasting_effect | left over from a removed town portal spell; no code or script reads it |
| `sp` | disease | copied to the symptom, but nothing reads it there |
| `sp` | misc | only spell items hold a spell |
| `speed` | symptom | always replaced by the speed of the disease |
| `speed` | event | an event object does nothing by itself; it only waits for its trigger |
| `speed` | marker | a marker does nothing on its own, only when something moves onto it |
| `speed` | floor | a floor does nothing on its own |
| `speed` | spinner | a spinner only turns things that move onto it |
| `speed_left` | poisoning | always set again when a creature is poisoned |
| `stand_still` | potion | no code reads it on potions |
| `state` | misc | only sets a picture on the server; the client gets the animation without it and runs its own |
| `str` | monster, spawned_monster | only a creature that pushes things uses strength, and only players can push; weapon and damage code ignore a monster's strength |
| `str` | god | a god is never placed in the world; the code only looks up its name and definition |
| `sub_type` | ammunition | only an auction filter reads it, and it knows no 132, the only value used |
| `sub_type` | spell_book | only sent to the client, which never uses it |
| `sub_type` | misc | only other kinds have variants |
| `sys_object` | base_info | only the picture of this definition is used; the game builds the real object as a copy of the monster |
| `terrain_flag` | none | movement always uses the terrain list of the creature's main part; this is a further part of a large monster |
| `terrain_flag` | spell_bullet, lightning | only check_fired_arch reads it for a spell in the air, and nothing calls that any more |
| `terrain_flag` | exit | an exit never moves and does not slow walkers, the only two uses |
| `wc` | god | a god is never placed in the world; the code only looks up its name and definition |
| `wc` | spell_bullet, lightning, spell_cone | spells hit without a hit roll |
| `wc_range` | potion | potions and dust can no longer be thrown |
| `wc_range` | weapon | a fighter's own hit range is used, never the weapon's |
| `wc_range` | god | a god is never placed in the world; the code only looks up its name and definition |
| `wc_range` | spell_bullet, lightning, spell_cone | spells hit without a hit roll |
| `wc_range` | disease | infection uses its own chance roll |
| `wc_range` | misc | nothing attacks with it |
| `wc_range_add` | weapon | it changes the weapon's hit range, which nothing reads |
| `weapon_speed` | player | always replaced by the delay of the weapon or of unarmed fighting |
| `weapon_speed` | god | a god is never placed in the world; the code only looks up its name and definition |
| `weapon_speed` | sign | a sign holds nothing |
| `xrays` | altar | no code reads it; altars no longer convert anyone |
| `magic_chance` | picked item | the server reads past it; the level alone decides how likely a magic bonus is |
| `material_quality` | picked list | an entry that is picked and leads to another list does not hand it on |
| `material_range` | picked list | an entry that is picked and leads to another list does not hand it on |
| `attention` | parent | only 0% would do something, which is to ignore whom the parent is hostile to |
