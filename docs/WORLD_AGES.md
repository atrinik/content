# Children and teens in the converted world

`tools/world_conversion/ages.json`, kept by hand, names every definition that is a child or a
teen. The conversion gives these the field `age_group`, `child` or `teen`. Everybody else is an
adult and has no such field. It also takes their `loot` away. The maps and archetypes of this repository don't change.

**Nobody can harm them.** The server sees to it since version 1.65.0, whatever their faction, level
and values say, and they notice nobody. It also lets them walk at 0.66 (children) and 0.88
(teens) of the speed that the world gives, because the pictures have shorter steps. Older servers
ignore the field.

Rules for both, which the owner has set:

- Players can never be one. The server does not load such a world.
- They have no armour, no weapons and no beards, and wear ordinary clothes that cover them.
- No quest treats them as fighters or targets.
- A teen sells no weapons and no alcohol, and does not flirt.

## What stops the conversion

- A definition in the table that is no longer there, is there twice, or is nobody.
- Somebody who looks like a child or a teen, by picture or animation, or builds on one, and has no
  line. This holds for a changed picture on a map, too.
- A child or teen who carries something else than `may_carry` allows, which is what they say and where
  they walk, or who has `loot` or `carries`. So there is nothing to win from them.

What the rules say about words and clothes is for whoever writes them: no check can read it.
