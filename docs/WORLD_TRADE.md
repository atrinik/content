# Trade and services in the converted world

Whoever sells, buys or does something for money has a list of offers in the converted
world. This page describes that data, for the server that sells and for the browser that
shows the window. [World conversion](WORLD_CONVERSION.md) explains the converter,
[Dialogue and quests](WORLD_DIALOGUE.md) the talks, and [decision
0007](https://github.com/atrinik/server/blob/main/decisions/0007-play-one-area.md) of the
server why there is one window for everything.

To read what somebody offers, with the talk that goes with it:

```sh
python3 -m tools.world_conversion --output build/world
python3 -m tools.world_conversion.show build/world conbran
```

## A trade

The event that starts the talk of a character names a definition of the type `trade` in
`event.trade`, beside `event.dialogue`. Every trader has one of their own, also if several
share a talk: a stock belongs to one character.

| Field | Meaning |
|---|---|
| `offers` | What the character always has, in the order of the window |
| `random_offers` | Treasure lists from which goods are made |
| `refills_every_seconds` | When the whole stock is made anew. Without it, nothing here runs out |
| `buys` | The `groups` of items the character takes, and at how many `percent` of the value |
| `buys_items` | Single items the character wants, each for its own `price` |

An offer has one of `item`, `spell` and `service`:

| Field | Meaning |
|---|---|
| `id` | The name of the offer. **It stays the same from one conversion to the next**, and is unique within the trade. For an item it is the name of its definition |
| `item`, `fields` | What the player gets, one piece unless `gives` says otherwise, with the fields in which it differs from its definition |
| `spell` | The spell that the player learns. Its own `requires` says who can learn it |
| `service` | What the character does, see below |
| `price` | For one piece, or for all that `gives` says, in copper. 0 is free |
| `price_per_player_level` | Comes on top for each level of the player |
| `free_up_to_player_level` | Players of this level or lower pay no money: neither `price` nor `price_per_player_level`. Without it everybody pays |
| `costs` | Items to give as well as the price. So far only the [dyer](WORLD_DYES.md) asks for any, see [Barter](#barter) |
| `gives` | How many pieces of `item` the player gets for `price` and `costs` together. 1 if it is not there. Only for making [dyes](WORLD_DYES.md) so far |
| `stock` | How many there are when the stock is new |
| `stock_least`, `stock_most` | The same, picked at random |
| `if` | The offer is there only for players for whom this holds, with the conditions of a talk |

An entry of `random_offers` makes several offers each time the stock is new:

| Field | Meaning |
|---|---|
| `id` | The name of the entry. The server gives each item that comes out a name of its own from this and a number, and a new one with each new stock |
| `list`, `level`, `times` | Go through this treasure list so many times, for this level |
| `has_no_artifacts` | Nothing special comes out, whatever the list says |
| `is_what_was_made` | There is as much of an item as came out. Otherwise `stock_least` and `stock_most` say how much, and without these there is no end to it |

The price of such an item is the value of what came out, by the rule under
[Prices](#prices). Cursed and damned items are thrown away, as in Classic. If two items are
the same, the server can put them together.

## Services

| `kind` | What the character does |
|---|---|
| `identify` | Identifies the item the player picks, or everything they carry, also in bags (`items`: `one` or `all`) |
| `end_weakness` | Casts `spell` with `level` on the player, which ends the weakness after a death |
| `remove_curse`, `remove_damnation`, `cure_disease`, `cure_poison` | Casts `spell` with `level` on the player |
| `wash` | Takes all [dyes](WORLD_DYES.md) out of the item the player picks. Only the dyer offers it |
| `change_look` | Gives the player another look, chosen in the window. Only the [barber](WORLD_LOOKS.md#the-barber-of-brynknot) offers it |
| `feed` | Fills the player's food up to `feeds_up_to`. In Classic it does nothing for those who have more |

`name` and `text` are the words of Classic. A smith asks for more the higher their own
level; the price here already contains that.

## Prices

An item costs what it is worth, and a character who buys pays a part of that. The protocol
says how parts of a coin count: prices go out in thousandths of a copper coin, and only the
sum is rounded down. (Classic gives at least 1 copper for anything with a value.) The value is `price` of the item, and:

- a rod, potion or scroll: once more for each of its levels;
- a wand: once more for each level and charge;
- a book of spells: once more for each level of the spell, and the price of the spell;
- nothing if it is cursed or damned.

Items in an offer already have their price; the rule is for random goods and for what
players sell. **Everything bought here is identified.** An item that is not identified sells
for a part of the price of its definition, whatever is special about it. In Classic an
unknown potion counts as worth 50, and an unknown gem, jewel, nugget or pearl as worth 3.

Nobody can buy or make something here and sell it at a profit elsewhere. If prices ever
allow that, the conversion stops. For each offer of an item it adds the price and what the
items in `costs` come to, divides that by `gives`, and compares it with what the best buyer
pays for one piece:

- An item in `costs` is free if it lies somewhere in the world, or if no offer gives it, like
  what creatures leave. Otherwise it comes to as much as its cheapest offer, by the same rule.
- If every offer of an item needs one already, the first may come from a chest. It comes to
  what somebody pays for it, and making more out of it must not come to less.
- Conditions count as met, and beginners' prices as what everybody pays.
- Offers that make more and more out of each other stop the conversion too.
- Only what is paid with can be free. Finding a lamp and selling it is no loop.

### Other prices than in Classic

`changed_on_purpose` in `tools/world_conversion/trade.json` lists every offer that costs
something else here than in Classic, with the reason. Classic's own maps and prices stay as
they are.

| Who | What | Classic | Here |
|---|---|---|---|
| Feldain Goodwin | Magic bullet | 6000 | 600 |
| Feldain Goodwin | Minor healing | 5000 | 500 |
| Feldain Goodwin | Cause light wounds | 4000 | 400 |
| Conuld Burch | Removal of depletion | 525, and 65 for each level | Free up to level 5, then as in Classic |

Only the offer changes. The `price` of the spell itself stays, because the value of a book
with this spell contains it. A spell that somebody has learned cannot be sold, so its price
opens no way to earn money.

To change another offer, add it there with the value in Classic (`null` if Classic has no
such field) and the one here. The conversion stops if Classic's value is another, if the
offer is gone, or if any price differs without being in the list.

## New goods

Every two hours all characters whose stock can run out get a new one, all at once and also
while players are around. In Classic, new goods came whenever a map was loaded again. The
old stock is gone then, so a list that a player is looking at has to be sent again.

## The talk around it

Nothing in the talks lists goods or asks how many. The step `open_trade` opens the window,
beside what is said. A few topics have `said_when`: no answer leads to them, but the server
says them when something happens in the window. `{item}` in them is the name of the item or
spell.

| `said_when` | Say it when |
|---|---|
| `bought`, `sold` | It worked |
| `too_little_money`, `too_heavy` | It did not, for this reason |
| `sold_out` | The offer is gone. The only words that Classic has but never says |
| `not_needed` | The player knows the spell, or has eaten enough |

A topic with an `offer` as well is for this one alone and comes first. Look for these topics
in the talk that the player would get now, by the openings, as with an answer. With no such
topic, the character says nothing and only the window tells why: a smith who also keeps a
shop has no words for goods that are too heavy. The condition `has_offers` holds if the window would show this
player anything to buy or to give: something without a limit, or with some left.

`tools/world_conversion/services.xml` holds the words that Classic's Python says for
merchants, taverns, smiths, temples and guards, in the form of the interface files. Talks
build on them as before. What ordinary guards shout in a fight is in
`characters.xml` beside it. In Classic they are silent then, because their script forgets to
import `random` and stops. The new world has what it was meant to say.

## Walk-in shops

In Classic some shops are a room full of goods, which players enter over a mat. Their goods
are now in the trade of a character nearby. `tools/world_conversion/trade.json` says who has
which shop, and is kept by hand:

- `shops`: the character (`keeper`), the `rooms` and the `mats` of each shop;
- `names`: names of trades, where several characters nearby are called the same;
- what shopkeepers and bartenders buy, what services cost, and how often there are new goods.

Goods, mats and treasure lists of these rooms are gone from the world. The rooms are still
there, empty and without a way in, until someone changes them in the editor; the report
lists them. As before, nobody can cast spells in them.

A character who only had a text to say keeps it, as the talk `shops.<shop>`.

## Barter

Only items that are identified can be given in payment, and many ordinary items start out
unidentified. No trade of Classic breaks by that: its merchants take only money, and what
quests ask for is given in a talk, which does not look at that. Only the
[dyer](WORLD_DYES.md) uses `costs`. Such an offer should ask only for things that are
identified when they are found, or bought.

## What a player must not learn

The offers a player can see now may be sent: name, looks and values of the item, the `name`
and `text` of a service, the price, and how many are left. Never sent are offers whose `if`
does not hold and the reason for it, `random_offers` with their lists and levels, and
`stock_least` and `stock_most`. Everything goes out under a number.

## What is left

`trade` in `report.json` lists what a person should look at, `trade_changed_on_purpose` the
offers with [other prices](#other-prices-than-in-classic), and `trade_left_out` the few
things of Classic that have no place here, with the reason:

| Kind | Meaning |
|---|---|
| `a shop that nobody has` | `keeper` is `null` in `trade.json`, so its goods would be lost. Only possible for a shop without any |
| `an empty room without a way in` | The room of a former walk-in shop |
| `a shop that is not in the list` | Goods or shop floors on a map that `trade.json` does not name. They stay in the world as they are |
| `waits for step 4: a service with a program of its own` | Banks, the post, auctions, houses and apartments, and posters. They keep the script in `event.script` |
| `broken: ...` | A merchant without goods, a trade that no talk opens, words for goods that are not there, and the like |

Guards who stop a player for a bounty, and those who end it, are in `talks` of the report.

## How it is checked

After every conversion, `compare.py` works out each trade a second time from Classic's
files, with code of its own: which goods lie in which room or event, their price, number,
treasure lists and services. It also makes sure that nothing else is gone from the maps.
Then `play.py` buys what a character offers once in Classic's own scripts: with enough
money, without any, and as somebody who cannot carry more. The price, every word and what a
service does must be the same here. For both checks, the prices that are changed on purpose
count as they are in Classic. Goods from the floor of a shop have no script, so only
`compare.py` looks at them.
