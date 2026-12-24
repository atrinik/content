# What a Classic character holds

Everything the Classic server keeps for a player: account, character, and what lies
elsewhere. It is for two readers. Whoever builds saving in the new server needs to know what
must fit. Whoever builds the import later needs to know where it is.

The rows named S2, S3 and so on are those of the
[design for playing in one area](https://github.com/atrinik/server/blob/main/decisions/0007-play-one-area.md);
steps 4 and 5 are the ones after it. The rule there is that players keep **everything**.
Names in `code` are Classic's. New names for its fields are in [World fields](WORLD_FIELDS.md).
All examples are invented. It describes Classic at commit `22d218d1c` with content 1.46.0.

## What has no place yet

The design names look, name, place, safe place, health, mana, experience, money, items,
bags, spells, quests, hidden rooms, weakness and effects. For items it names count, quality,
condition, identified, curse, artifact, fuel and a player's name for it. The following is
beyond that. "Proposal" is not decided.

**Needed in the form that S2 and S3 save, or it is lost:**

| What | Proposal |
| --- | --- |
| Text and title of written books, with who signed them and when | Fields of an item. Books are only read in step 3, but the text must fit |
| Values that Classic rolled for one item: bonuses, price, level, weight, title, picture | A list of changed fields and yes-or-no marks per item, by the names in World fields. Classic changes any of them, not only by artifact |
| Which lock a key opens, what a container accepts, the mana in a crystal | Fields of an item |
| Which spell a wand, rod, scroll or potion holds, its level and charges | Fields of an item |
| Curses that cannot be lifted, damnation, "cannot be dropped", "vanishes when dropped", quest item, bound to one player (with that player's name) | Fields of an item |
| Locked against dropping; not yet paid for | Locked: a field of an item. Unpaid: see the decisions below |
| Which item is worn, and which quick slot (1 to 32) an item, skill or spell has | Worn is in S3. Quick slots are saved with the character from S2 on, though W7 shows them |
| Names that players gave to containers, and which items lay together | The name goes to the bag. What lay together is lost, because the design has groups; see the decisions |
| Quests: when one can be done again, kills and items so far, failed, extra notes of a quest, things found only once, spent quest points | Fields of a quest and its parts, plus free name-and-value pairs |
| Lost attributes from dying or poison, illness, immunity to an illness | Effects with a name, a strength, and either time left or no end |
| Food in the stomach | A number, even if nothing uses it |

**Needs a place later, but nothing in step 3 stands in its way:**

| What | Where it belongs |
| --- | --- |
| Reputation with up to 56 factions, and fame | Quests and guilds of step 4. No row names it |
| Bank | Step 4, bank |
| Parcels in the post | Step 4, post |
| Items for sale in the auction | Step 4, auctions |
| Apartments and the house: tier, paid until when, and all that was built or stored there | Step 4, houses |
| Guild: members, ranks, limits, log, and what lies in the storage rooms | Step 4, guilds |
| Map of the places seen, one per account | No row. The browser's map is the natural place |
| About 180 statistics for character and account | No row. Not shown to players in Classic either |
| High scores | No row |
| Bans, muted players, and rights to use operator commands | S2 has none of its own. Set by the operator, not by import, unless decided otherwise |

**Does not fit the new rules:**

- **Names.** The length is the same, but Classic also allows a name that starts or ends with
  a space, hyphen or apostrophe, or has two spaces in a row. Such a character needs a new
  name.
- **Two characters of one account in the world at once.** Classic allows it, so both can hold
  the same moment's state. After the switch it is one.
- **Passwords from long ago.** The current method can be checked by the new server, older
  ones only partly; see [Account](#account).
- **Accounts without an invite code.** The import has to be allowed to make them.
- **Characters that were made but never played** are empty files. Only their name and look
  exist, in the account.

**Proposed not to carry over,** because they are not a player's possessions: the record of
where each item came from, the game journal, the last connection, saved session numbers, and
values that are counted anew at each login.

### Decisions that are missing

None is needed for S2, if it can save all of the first table.

1. Unpaid shop goods in the bag: leave them out, or carry them over as unpaid? Classic saves
   them with the character and puts them back only if it dies in the shop.
2. Is it fine that nested containers are flattened into groups? A player who sorted
   things into named sacks loses the sorting, not the items. The design says yes already.
3. Do old statistics and high scores move, or start anew?
4. Bans: written again by the operator, or imported?
5. Items on sale and unopened parcels at the moment of the switch: carried over to step 4's
   post and auction, or handed back to their owners?

## Where it is

All paths are below the server's data directory, except the auctions. `<x>` stands for a
growing row of folders from the first letters, such as `m/mi/mir`.

| File | Holds | Form |
| --- | --- | --- |
| `accounts/<x>/<account>.dat` | Password, characters, statistics | Text, one entry a line |
| `accounts/<x>/<account>.dat.exploration` | Places seen | Binary, starts with `AEXP0001` |
| `players/<x>/<character>/player.dat` | The character with all it carries | Text: header, then objects |
| `players/<x>/<character>/metrics.dat` | Statistics | Text, one entry a line |
| `players/<x>/<character>/$…` | Private maps. The name is the map's path with `$` for `/` | A map file |
| `unique-items/….v00` | What lies on lasting floors of public maps. `@` stands for `/` | Text: objects |
| `postoffice` | Parcels | Python shelve |
| `guilds`, `Quick Wolves.log` | Guilds and one guild's log | Python shelve; text |
| `auction_house_<region>`, **in the directory the server runs in** | Auction rooms and counter | Python shelve |
| `bans`, `highscore` | Bans, high scores | Text, one entry a line |

- Folder and file names are lower-case. A character's folder can hold spaces and apostrophes.
- The shelves are SQLite files with today's Python, with pickled values. `guilds` stays
  open, so `guilds-wal` and `guilds-shm` can hold the newest changes; `postoffice` can have
  such files too. **Stop the server
  before copying.** Older files may have another database format.
- The post, the guild and its log always lie in `../server/data` from where the server runs,
  even if it was started with another data directory. Normally that is the same place.
- **The auction file is not in the data directory.** A copy of only that directory misses
  it. The items on sale are in `unique-items`, not in that file.
- `tmp/` and its list `temp.maps` hold public maps with dropped items until the map resets.
  They are not anyone's possession, and the design does not save them.

## Account

| What | Form and bounds | Invented example | Goes to |
| --- | --- | --- | --- |
| Name | 4 to 16 letters and digits, lower-case. It is the file's name | `throwaway` | S2 |
| `password` | Argon2id, version 19. Usually 65,536 KiB, 3 passes, 1 lane; accepted: 8,192 to 262,144 KiB, 1 to 10 passes, 1 to 4 lanes. Salt 16 and key 32 bytes, in hexadecimal | `$argon2id$v=19$m=65536,t=3,p=1$00…$00…` | S2 |
| `pswd`, `salt` | Older: PBKDF2 with SHA-256, both 32 bytes in hexadecimal. Oldest: `pswd` alone with 13 or 40 characters. Replaced at the next login | | Step 5 |
| `char`, up to 16 | Look, name, region and level. Region and level are copies for the list | `half_elf_female:Mira O'Test:Brynknot:12` | S2 |
| `time` | Last login, in seconds since 1970 | `1790000000` | Step 5, if wanted |
| `connection` | Mark of the last connection; in old files it can be an address | | Not carried over |
| Statistics | See [Statistics](#statistics) | | No row |

**Can the new server check Classic's passwords?** Yes for `password`: it is the same standard
method that the new server uses. Only the notation of salt and key differs, hexadecimal
instead of Base64, which the import can rewrite. The new server accepts up to 131,072 KiB
today, which covers Classic's usual value but not its highest. PBKDF2 could be added as a
second method. For the oldest form, a new password is the better way. How many accounts have
which form is not known, because nobody looked at real ones.

An account cannot delete a character in the game. The new design has no such thing either.

**Places seen:** for each public map its path, width, height (1 to 256) and one bit per tile;
up to 10,000 maps and 96 MiB. Shared by all characters of the account.

## Character

The header of `player.dat`, up to the line `endplst`:

| Entry | What | Invented example | Goes to |
| --- | --- | --- | --- |
| `map` | Where they are. A path, or for a private map one of two forms: `unique-v1:<account>:<character>:<path>`, or the name of its file, starting with the data directory as the server was given it (`./data/…` or `/…`). That form has `/players/` in it and a last part that starts with `$` | `/shattered_islands/world_0_70` | S2, with `classic-maps.json` |
| `bed_map`, `bed_x`, `bed_y` | Safe place, the bed last used. It can be a private map, in either form, or the jail | `/shattered_islands/world_0_70`, `5`, `6` | S2 |
| `faction`, one a line | Reputation, a decimal number that can be negative | `incuna_barn_ants 2.0e+03` | No row |
| `fame` | A whole number. Nothing in the content changes it | `0` | No row |
| `no_chat` | Muted, 0 or 1 | `0` | Step 4, chat |
| `cmd_permission`, one a line | Operator commands this player may use, or a group in brackets | `[MOD]` | Operator |
| `tcl`, `tgm`, `tsi`, `tli`, `tls` | Operator's switches: walk through walls, cannot be hurt, see hidden things, see all light, see through walls | `0` | Not carried over |
| `stuck_cooldown` | When `/stuck` can be used again, seconds since 1970 | `1790000000` | Not needed after the switch |
| `journal_run`, `journal_sequence` | Link to the game journal | | Not carried over |

The character is itself the first object. What counts of it:

| Field | What | Bounds | Goes to |
| --- | --- | --- | --- |
| `arch` | The look, one of 8: `human`, `half_elf`, `dwarf`, `thelra`, each `_male` or `_female` | | S2 |
| `name` | Name with capitals | 4 to 20 letters, digits, spaces, `'`, `-` | S2 |
| `x`, `y` | Place on the map | | S2 |
| `hp`, `sp` | Health and mana now | up to `maxhp`, `maxsp` | S2 |
| `food` | How full | 0 to 999, 750 for a new one | No row |
| `is_male`, `is_female` | Gender, if it differs from the look | | S2, follows from the look |
| `exp`, `level` | Counted anew at login from the skills, by the rule below | level 1 to 115 | S2, from the skills |

Everything else on it is counted anew at each login from look, level, worn items and
effects: attributes, `maxhp`, `maxsp`, `wc`, `ac`, `dam`, `attack_…`, `protect_…`, `block`,
`absorb`, `speed`, `weapon_speed`, `carrying`, `path_…`, and states such as `confused` and
`has_ready_weapon`. The import must not take these. `custody_actor` belongs to the record of
items below, `object_int1` is a leftover value of the running game.

**Not saved by Classic at all:** party, target, marked item, "away" and its message, whom one
answers, path being walked, a fight going on. Settings, key bindings, macros and the text
log are on the player's own computer.

## What a character carries

After the first object come the others, each inside the one that holds it, up to 10 deep.
An object is the name of its definition (`arch`), the fields that differ from it, and `end`.
Not everything in there is an item:

| Kind | How it is recognised | Goes to |
| --- | --- | --- |
| Skill | `skill_…` | S2, a list |
| Spell | `spell_…` | S2, a list |
| Quests | `quest_container` | S2 has room, S5 uses it |
| Money | `coppercoin`, `silvercoin`, `goldcoin` and the others | S2, one amount. Also inside containers |
| Bank and homes | `player_info` | Step 4 |
| Effect | see [Effects](#effects) | S2 has room; S4, S3 and S7 use it |
| Script of an item | `event_obj` inside the item. A few have one, such as a smoking pipe | Not carried over; the item is. Mostly the map put the script there, not the definition, so the new world must give such an item its use by its name |
| Item | all others | S3 |

### Skills and spells

- **A skill** has `exp` (up to 67,200,000,000, level 115) and `level`, which follows from it.
  Players have 17: `inscription`, `impact_weapons`, `pierce_weapons`, `cleave_weapons`,
  `slash_weapons`, `sling_archery`, `crossbow_archery`, `bow_archery`, `remove_traps`,
  `find_traps`, `meditation`, `magic_devices`, `wizardry_spells`, `throwing`, `unarmed`,
  `construction`, `literacy`. Classic's program knows five more (`alchemy`, `bargaining`,
  `karate`, `two_hand_mastery`, `polearm_mastery`), but the content has none of them.
- **A spell** is known or not. The program has 52. Not every one has a counterpart that works
  yet, so an unknown one is kept by name.
- **The character's experience is not the plain sum.** `find_traps` and `remove_traps` count
  a fifth. `inscription`, `literacy`, `meditation` and `construction` count nothing. The
  total stops at 67,200,000,000.
- Either can have a `quickslot`.
- Goes to: S2 for the lists, C3 for levels and values, S7 for the first three spells.

### Items

| What | Fields | Invented example | Goes to |
| --- | --- | --- | --- |
| Which | `arch`, and `artifact` for a special kind | `arch sword`, `artifact holding_fine` | S3 |
| How many | `nrof` | `250` | S3 |
| Quality, condition | `item_quality`, `item_condition`, 0 to 100 | `92`, `80` | S3 |
| Known | `identified`, and `been_applied` once tried on | `1` | S3; tried on: no row |
| Curse | `cursed`, `damned`, `cursed_perm`, `damned_perm` | `1` | S3 for the first two; the lasting ones: no row |
| Worn, open or lit | `applied` | `1` | S3 |
| Fuel, ink, charges, nourishment | `food`, `maxhp`; for a rod `hp`, `maxhp` | `food 974` | S3 for lamps; others: no row |
| Mana in a crystal | `sp` now, `maxsp` at most | `sp 300` | No row |
| Spell inside | `spell_id`, `level` | `spell_firebolt`, `61` | S3 for potions, else S7; no row for the field |
| Player's name for it | `custom_name`, up to 127 bytes. Not for money and books | `Old Friend` | S3 |
| Book | `name`, `msg` (up to 2,037 bytes of UTF-8), `title`, `exp`, `level` | `My Invented Tale` | No row |
| Signature | `book_finalized`, `book_signer`, `book_signed_date` (the game's calendar), `book_signed_utc` | `Mira O'Test` | No row |
| What it fits | `slaying`: for a key the lock it opens, for a container the key it needs, for a weapon or arrow whom it hurts more, for building material what it builds. `race`: kind of ammunition, what a container accepts, what refills a lamp | `slaying invented_door_7` | No row. Many keys on the maps have their own |
| Names and looks | `name`, `name_pl`, `title`, `msg`, `face`, `inv_face`, `animation`, `inv_animation`, `glow` | `title of slay` | Partly by the artifact; no row |
| Bonuses | `Str`, `Dex`, `Con`, `Pow`, `Int`, `hp`, `sp`, `maxhp`, `maxsp`, `wc`, `ac`, `dam`, `wc_range`, `magic`, `block`, `absorb`, `speed`, `weapon_speed`, `attack_…`, `protect_…`, `path_attuned`, `path_repelled`, `path_denied`; `exp` is faster walking, `food` on a ring or amulet is needing less food, `last_sp` on armour is the highest speed it allows, on bows and ammunition the range; `last_grace` is a weapon's delay; `last_eat` is how often ammunition breaks; marks such as `reflect_missile`, `reflect_spell`, `lifesave`, `see_invisible`, `can_see_in_dark`, `stealth`, `xrays` | `Str 1`, `reflect_spell 1` | No row. Rings and amulets are rolled one by one, so no definition has their values |
| Needs | `item_level`, `item_skill`, `item_power` | `item_power 2` | No row |
| Price, weight | `value` in copper, `weight` in grams | `value 1003` | No row for changed ones |
| Material | `material`, `material_real` | `267` | No row |
| Rules | `soulbound` with `soulbound_name`, `startequip`, `no_drop`, `quest_item`, `one_drop`, `is_magical`, `is_named` | `soulbound_name Mira O'Test` | Partly in S3 and S5 |
| Locked, unpaid | `inv_locked`, `unpaid` | `1` | No row |
| Quick slot | `quickslot`, 1 to 32 | `9` | W7 |
| Contents | Objects inside; `carrying` is their weight | | Groups and bags, C3 and S3 |
| Lure or trap | `is_trapped` | `1` | S3, chests |

- **The same field means different things on different kinds**: `food` is fuel, ink, charges or
  a bonus, `exp` is a book's reward or a ring's speed. World fields says which for each kind.
- Equal items may lie in several stacks. Order in the file is the order in the bag; the
  design sorts anew.
- Bag slots are new. Old containers fill them as far as there is room; the rest are carried
  as items. Key rings go, their keys stay.
- Items from old times may name a definition that the world has no more. The design keeps
  those as unusable.
- `custody_lineage`, `custody_provenance`, `custody_first`, `custody_last` and
  `custody_actor` record where an item came from and through whose hands it went. Only
  operators see it. The first owner's account is in there, so a copy of an item carries
  somebody else's account name. Proposed: not carried over.

### Quests

`quest_container` in the character holds one object for each quest, and these hold one for
each part. Parts within parts, as a quest is written, lie side by side here, each under its
own name only.

| Field | On the holder of all | On a quest | On a part |
| --- | --- | --- | --- |
| `name` | | The quest's name | The part's name |
| `magic` | Quest points spent | -1 not begun, 0 begun, 1 done, 2 failed | the same |
| `exp` | When points were last given back | When it can be done again, seconds since 1970 | |
| `sub_type` | | Kind | 1 kill, 2 item, 3 item found only once, 4 other |
| `last_grace`, `last_sp` | | | Needed; so far |
| `race`, `msg` | | Copies of title and text | the same |

Example, invented: the quest `two_lovers_doomed` begun, its part `deliver_tortwalds_letter`
begun, 1 needed.

- Some quests keep notes under names of their own, on the quest or the part. Today these are
  `forgotten_tunnels_magic_mouth` in `lost_memories`, and `clearhaven_mine_bomb_` with the
  chest's own ending in a part of `clearhaven_mine`. The import must take names it does not know here.
- An item marked `one_drop` is given only once. Classic remembers that as a finished quest
  without parts, under a name written on the map, which is **not** the item's. Those in use
  are `redhelm_lost_pouch`, `scursaur_smoking_pipe`, `hierro_ring`, `drula_gloves`,
  `king_rhun_cloak` and `brynknot_abyss_crystal`. Without it the item could be had twice.
- The 16 quests: `clearhaven_mine`, `construction_of_telescope`,
  `crazymix_alchemical_reagents`, `escaping_deserted_island`, `fort_sether_illness`,
  `frevia_tomboyish_fairy`, `galann_revenge`, `gandyld_mana_crystal`, `lairwenn_notes`,
  `lost_memories`, `melanye_lost_stick`, `mushroom_demon`, `portal_of_llwyfen`,
  `rescuing_lynren`, `shipment_of_charob_beer`, `two_lovers_doomed`.
- Goes to: S5 for those around Brynknot, step 4 for the rest. All states are saved from S5 on.

### Effects

| Effect | Object | What must be kept | Goes to |
| --- | --- | --- | --- |
| Death's weakness, lost attributes | `depletion` | Points lost of each attribute. No end until cured | S4 has another kind of weakness. No row for this one |
| Worn items too strong for the character | `soul_depletion` | Attributes, protections, `wc` and `ac` lost, time | No row |
| Poison | `poisoning` | Damage, attributes lost, time | S4 |
| Confused, blind, slowed | `confusion`, `blindness`, `slowness` | Time | S4, S7 |
| Illness and its symptoms | the illness, such as `flu`, and `symptom` | Which, level, attributes lost, time | No row |
| Immunity | `immunity` | Which illness, level. No end | No row |
| Potion | `force` of type 115 | Bonuses, attacks, time. A cursed one lasts up to three times as long | S3 |
| Food | `force` named `food effect` | Bonuses, time, and which food, so that two do not add up | S3 |
| Spell on oneself | `force_effect`, with the spell in `value` | Bonus up to `Str` 2 or `protect_…` 50, time | S7 and later |
| Pipeweed | `force` of type 115 named `pipeweed_force` | Bonuses, time | No row |
| Word of recall under way | `force` of type 96 | Time | Not needed after the switch |
| Jail | `force` named `jail_force`, and the jail as safe place | Time, or no end | Operator |
| Mark of a map | `force` with a text in `slaying` | The text, time. Only two are in use, `underground_city_force1` and `underground_city_force_drow`, both short | Step 4 |

Time is held as `food`, `speed` and `speed_left` together: `food` counts down once per
action, and `speed` says how often that is. An effect made by a spell has no `food` and
counts `speed_left` up to 0 instead. What a player sees of an effect is stored beside it as
`player_status_key`, `player_status_name` and `player_status_tooltip`; it can be made again.

Most effects last seconds or minutes, so on the day of the switch only the ones without an
end matter: lost attributes, illness, immunity, and jail for life.

## Kept elsewhere

| What | Where and form | Bounds | Invented example | Goes to |
| --- | --- | --- | --- | --- |
| **Bank** | `player_info` named `BANK_GENERAL`; `value` in copper | A whole number of 64 bits | `value 123400` | Step 4 |
| **Post** | `postoffice`: receiver's name, then a list of parcels with sender, item's name, and the item as an object | Not for locked, worn or quick-slot items, those that cannot be dropped, quest items, money, or full containers. Items bound to one player are allowed. The money from an auction comes as a locked pouch | from `Sender Invented`: `iron dagger` | Step 4 |
| **Auction** | The item lies on one of four maps, `shattered_islands/world_9_44_1` to `_4`, in `unique-items`, with `auction_house_seller`, `auction_house_value`, `auction_house_id`. `auction_house_<region>` has the rooms and the last number | 50 for each seller, each worth up to 100,000,000 copper as a whole stack | `auction_house_value 500` | Step 4 |
| **Apartment** | `player_info` named `incuna_apartment`, `strakewood_island_apartment` or `eld_woods_island_apartment`; `slaying` is the tier, `race`, `last_sp`, `last_grace` the way back out. One of each | `cheap`, `normal`, `expensive`, `luxurious`, not all everywhere | `slaying normal` | Step 4 |
| **House** | `player_info` named `luxury_house`; `msg` lists houses with "paid until", `slaying` is the last one. Only `greyton` | 5,000 copper a day, paid up to 120 days ahead | `[["greyton", 1790000000]]` | Step 4 |
| **What is in a home** | One whole map file per floor of the home, with walls, floors, furniture, signs, chests and what is in them | Anything a player can drop or build | `$shattered_islands$strakewood_island$apartments$apartment_normal` | Step 4 |
| **Guild** | `guilds`: founder, open or closed, members (rank, asked to join, leads, used up, since when), ranks (limit in copper, hours until it starts anew) | Only `Quick Wolves` | rank `Scout`, 50,000 copper in 24 hours | Step 4 |
| **Guild storage** | `unique-items`, maps `guilds/quick_wolves/storage` and `oracle` | Anything. Chests can be for one rank or person, by `title` in brackets | `title [Scout]` | Step 4 |
| **Guild log** | `Quick Wolves.log` | Text with time, names and items | | Step 4, or closed |
| **Bans** | `bans`: character and account, `*` for any | | `"Some Villain" *` | Operator |
| **High scores** | `highscore`: name, title, experience, killed by, where, `maxhp`, `maxsp` | 1,000 | `Mira O'Test:half-elf:5000:rat:Brynknot:40:20` | No row |

- The post, the guild and the homes name a **character**, not an account. If a character gets
  a new name, these must follow. So must `soulbound_name`, `auction_house_seller`, the
  guild's founder and the brackets on chests.
- A home's file starts with a header for the map (size, region, music, light), which comes from
  this repository, and then has objects in the same form as a character's.
- Homes hold objects from the map itself as well as the player's. To tell them apart, compare
  with the map in this repository. The import takes items and chests' contents first; what
  was built is only useful once homes can be built in.
- Lasting floors exist on six public maps only: the four of the auction and the two of the
  guild. Files for other maps in `unique-items` are empty.
- Homes and guild storage can hold money lying about. Coins count as money there too.
- Merchants' stock, clocks, map resets and settings belong to the server, not to a player.

### Statistics

About 180 counters, private to the operators. An entry is a number (`metric`), a list of
things (`unique`), or a number for each thing (`keyed`). `metrics_epoch` says since when they
count. Example: `metric survival.respawns 1`.

| Group | About |
| --- | --- |
| `lifecycle`, `sessions` | First and last played, times and lengths |
| `progression`, `skills` | Levels and experience won and lost, by skill; traps, building, books |
| `combat`, `ranged`, `pvp`, `survival`, `support` | Kills by kind, deaths, damage, healing, poisonings |
| `magic`, `items` | Spells cast, mana; food, potions, scrolls, books |
| `movement`, `exploration`, `lore` | Steps, maps, regions, landmarks, topics |
| `economy`, `social`, `quests` | Shops, bank, auctions, post, parties, jail; quests begun and done |
| `authentication`, `roster`, `discoveries` | Only for the account: logins, characters, things found by any of them |

They cannot be worked out from anything else. If they move, a list of names and values is
enough, and unknown names can be kept.

## For S2 in short

- Character: look, name, place, safe place, health, mana, food, skills with experience,
  spells, money, quick slots, and lists of effects, quests, items.
- Item, effect, quest and part each need **room for more fields by name**, numbers, texts and
  yes-or-no marks, not only the ones that the first rows use.
- The character's level comes from the skills by the rule under Skills and spells, not from
  their plain sum.
- Keep what the world does not know, for items, spells, skills, quests and effects alike.
- Money needs 64 bits.
- An old character's name, and an item's owner, are references. Give characters a number of
  their own, so that a new name changes nothing else.

## How this was checked

**From the code that writes.** Every place in the Classic server, its two plugins and the
content's Python scripts that opens a file for writing was listed and looked at. The rest,
such as logs, access codes for the server, the certificate, clock, lists of pictures and settings, belongs to the server.
For objects, the list comes from the one function that writes them: 95 names, where
`attack_` and `protect_` stand for 21 each, and 108 yes-or-no marks.

**With an invented character** on a local server built from the commit above. It got: levels
in 11 skills, 9 of the 52 spells, all 16 quests in the three states, bank, post, guild, house, three
apartments, reputation, operator rights, 60 kinds of items, some inside each other, worn
items, quick slots, a lock, a name for an axe, a written and signed book, food, potion and
spell effects, illness, a death, an item in an auction, items in a home, and items in the
guild's storage. A second character was never played. Then the server was stopped, every
file it had written was sorted into the tables above, and every name of an entry or field
in the character's files, homes and `unique-items` was compared with the writing function
and this page by a script. That finds a missing name, not a wrong meaning; the meanings were
read in the code, a second time by an independent reviewer, who corrected several. Only the entries of a map's header and some marks of building
blocks are left out here, because they come from this repository. The character was loaded and saved again.

**Not covered by the trial, only read in the code:** building in a home, poisoning,
blindness and slowness, pipeweed, unpaid and bound items, immunity, the two old password
forms, and shelves in an older database format. No real player's data was looked at. Fields
that only old files may have cannot be found this way; the import stops at what it does not
know, and a first run over the operator's own copy will show them.

### All names an object can have

For whoever writes the reader. Besides `arch`, `end`, `msg` … `endmsg` and free names:

- **Explained above:** `name`, `name_pl`, `custom_name`, `title`, `race`, `slaying`, `msg`,
  `artifact`, `face`, `inv_face`, `animation`, `inv_animation`, `glow`, `Str`, `Dex`, `Con`,
  `Pow`, `Int`, `hp`, `maxhp`, `sp`, `spell_id`, `maxsp`, `exp`, `food`, `dam`, `wc`,
  `wc_range`, `ac`, `x`, `y`, `speed`, `speed_left`, `sub_type`, `item_quality`,
  `item_condition`, `item_skill`, `item_level`, `item_power`, `weapon_speed`, `nrof`, `level`,
  `type`, `attack_…`, `protect_…`, `path_attuned`, `path_repelled`, `path_denied`, `material`,
  `material_real`, `value`, `carrying`, `weight`, `magic`, `last_sp`, `last_grace`,
  `quickslot`, `block`, `absorb`, `object_int1`, `custody_…`.
- **Working values of the running game, or of kinds that are not carried:** `last_heal`,
  `last_eat` (on lamps, ammunition and food effects they have a meaning, see World fields),
  `object_int2`, `object_int3`, `state`, `move_state`, `movement_type`, `attack_move_type`,
  `direction`, `skill_id`, `item_race`, `other_arch`, `randomitems`, `run_away`, `container`
  (the weight a container can hold), `behavior`, `connected`, `projectile3d`.
- **How it is drawn or lies on a map**, of use only in homes: `z`, `zoom_x`, `zoom_y`,
  `align`, `alpha`, `rotate`, `glow_speed`, `anim_speed`, `layer`, `sub_layer`,
  `terrain_flag`, `terrain_type`, `glow_radius`, `light_color`.
- **Marks that matter on a carried item:** `identified`, `been_applied`, `applied`,
  `inv_locked`, `unpaid`, `cursed`, `damned`, `cursed_perm`, `damned_perm`, `startequip`,
  `soulbound`, `no_drop`, `quest_item`, `one_drop`, `is_trapped`, `is_named`, `is_magical`,
  `unique`, `two_handed`, `no_skill_ident`, `is_used_up`, and those under Bonuses. **Any other
  field or mark that is saved on an item differs from its definition too**, so it is kept, not
  dropped. A mark can also be saved as `0`, when the definition has it and the item does not.
