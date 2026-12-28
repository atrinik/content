# Children and teens in the converted world

`tools/world_conversion/ages.json`, kept by hand, names every definition that is a child or a
teen. The conversion gives these the field `age_group`, `child` or `teen`, and takes their `loot`
away. Everybody else is an adult and has no such field. The maps and archetypes of this repository
don't change.

**Nobody can harm them.** The server sees to it since version 1.65.0, whatever their faction, level
and values say, and they notice nobody. It also lets them walk at 0.66 (children) and 0.88
(teens) of the speed that the world gives, because the pictures have shorter steps. Older servers
ignore the field.

Rules for both, which the owner has set:

- Players can never be one. The server does not load such a world.
- They have no armour, no weapons and no beards, and wear ordinary clothes that cover them.
- No quest treats them as fighters or targets.
- A teen sells no weapons and no alcohol, and does not flirt.

## Who they are

Classic has twelve definitions of children, and eight children on its maps. It has no teens.
`tools/world_conversion/young.json`, kept by hand too, adds what is new. The owner chose all names,
places, words and looks:

- **Two children get a look of their own.** Roy and Maria Thrat looked just like two others.
- **Three people of Classic are teens now:** Princess Helena, Sivinn Palmer and Gemi, who also got
  something to say.
- **Five teens are new:** Jory Green, Wenna Pike and Perrin Combe in Brynknot, Lina West at the docks
  of Asteria, and Corin Strake near Greyton. Each has a family there.

Every teen has an animation of their own, such as `teen_helena`, which leads to the look in
`figures/people.json`. The `image` beside it, the same in both files, is that of an adult, for clients
that do not have the new pictures. Children keep the names of their old animations.

## What stops the conversion

- A definition in the table that is no longer there, is there twice, or is nobody.
- A child or teen on a map without a look for their age in `people.json`, somebody else with such a
  look, or a look that nobody has.
- Somebody in `young.json` who is no longer where it says, or a place that is taken.
- Somebody who looks like a child or a teen, by picture or animation, or builds on one, and has no
  line. This holds for a changed picture on a map, too.
- A child or teen who carries something else than `may_carry` allows, which is what they say and where
  they walk, or who has `loot` or `carries`. So there is nothing to win from them.

What the rules say about words and clothes is for whoever writes them: no check can read it.
