# Atrinik content repository guide

- This repository owns authored maps, archetypes, graphics, animations,
  artifacts, treasures, factions, XML interfaces, quests, and embedded content
  Python. Server/client implementation and the map-checker application remain
  in their standalone repositories.
- Read the nearest nested `AGENTS.md` under `arch/` or `maps/` before changing
  those trees. Preserve file layout, formatting, case, attribution, and
  per-asset licensing; avoid unrelated normalizer churn.
- `tools/content_catalog` is the authoritative identity and cross-reference
  layer. Persist domain-qualified stable IDs, not display names, filesystem
  ordering, or runtime table positions.
- `schemas/authored-content-v1/source.json` is the authoritative typed field and
  logical-document source. Edit it rather than generated `FIELDS.md`, JSON, or C
  header projections; then run `python3 -m tools.content_schema generate --root
  .`. Keep types, roles, constraints, reference domains, consumer ownership,
  documentation, and migrations synchronized. Unknown standard fields must fail;
  extension data uses an explicit non-reserved custom namespace.
- `contracts/content-v1` owns the legacy ADS grammar/consumer inventory,
  interchange schemas, and lossless parity corpus. Preserve fixture bytes and
  update observations, baselines, documentation, and tests together whenever a
  loader, writer, checker, collector, analyzer, or grammar behavior changes. Do
  not treat the characterization inspector as a production parser.
- `docs/AUTHORED_SYNTAX_DECISION.md` and
  `prototypes/authored-syntax-v1/limits.json` own the selected strict JSONC
  surface and fail-closed machine limits. Keep the fixed baseline lock,
  prototype implementation digest, committed measurement evidence, decision
  text, and Linux/Windows tests synchronized. Do not promote the neutral
  physical-record comparison model into the final typed schema.
- `tools/content_core` is the production lossless parser, typed source view,
  project index, and targeted writer for legacy maps and archetypes. New content
  analyzers and editors must consume it instead of adding another ADS parser.
  Keep `schemas/content-core-v1`, CLI output, transaction preconditions, safety
  rules, Linux/Windows tests, and `docs/CONTENT_CORE.md` synchronized. Writes are
  dry-run-first and limited to authored source roots and `arch/*.arc` or `maps/`
  targets; never weaken digest/fingerprint checks or output/runtime refusals.
- `provenance/m1` is the fail-closed clean-room behavior and reusable-material
  boundary pinned to the `v1.8.1` main/1.x fork. Regenerate it only from a
  complete Git history with `python3 tools/m1_foundations.py generate --root
  .`. A behavior assignment is not permission to copy GPL Python. Only exact
  ID/digest rows in a package allowlist may cross into replacement owners, and
  every historical MIT grant row must cite the root registry revision and
  preserve the unchanged 1.x copy and terms.
- Trace every changed map path, archetype, animation, image, artifact, treasure,
  faction, interface, and script reference. Do not mask missing references with
  absolute paths, generated placeholders, or duplicated parsers.
- Generated runtime collection belongs under `build/` or another isolated
  output directory, never in source. Do not overwrite mutable server state.
- `main` is the sole forward authoring line and publishes explicit target
  artifacts. Use `python3 tools/build_runtime.py --target classic` for the
  schema-2 `classic-ads-v1` target; it remains `replacement_ready: false` and
  does not authorize replacement consumers to execute Classic-only GPL Python.
- `main` is the sole authored and released source. The `1.x` line is immutable
  rollback and migration evidence, not a supported delivery target.
  Preserve its final tags, releases, assets, checksums, licenses, attribution,
  parity ledger, and reachable history. Recreating maintenance requires a new
  explicit organization-owner decision.
- `tools/world_content_audit.py` is a read-only exploratory report. It may reveal
  review targets but never replaces `tools/validate.py` or the catalog, and its
  output is not generated source. Its map/archetype traversal must use the
  common lossless core. The checked main-line light review must preserve its
  pinned Classic decisions and replacement-runtime boundary, carry no Classic
  capture artifacts, and pass `python3 tools/world_content_audit.py lights
  --check` with zero unreviewed emitters.
- Run `python3 tools/validate.py` and `git diff --check` for every change. The
  aggregate validator already runs contracts, schema/syntax/catalog checks,
  lossless-core tests/audit, provenance/license gates, and an isolated runtime
  build. Run focused commands or the read-only world audit only when relevant;
  use wrapper builds/topologies for gameplay verification.
- `tools/validate_floors.py`, part of the aggregate validator, rejects spawn
  points, spawned creatures and other things that stand below a tile whose floors are
  all raised. `docs/AUTHORED_FLOOR_VALIDATION.md` has the rule. Fix the map:
  move the thing to the floor's `sub_layer`, or give it its own `z`.
- `figures/` has the pictures of people and creatures and the figure files that put them together;
  `docs/FIGURES.md` explains them. A figure file is split into parts: after a change to
  one run `tools/figure_files.py` on it, and read it with `read_figure` from there.
  `tools/validate_figures.py` and `tools/validate_looks.py`, both part of the aggregate
  validator, check them.
  A new picture of an item that can be worn needs a line in `figures/looks.json`. Never
  change the order or length of the lists in `figures/outfits.json`: players would look
  like somebody else. `figures/choices.json` says what players can choose for their look.
  Characters hold its numbers, so never change or reuse one; `tools/validate_choices.py`
  checks it, and `--add` puts new numbers into `figures/choices_kept.json`.
  `figures/bodies.json` says how each body sits; `tools/validate_bodies.py` checks it.
  `figures/people.json` says what each child and teen looks like, and grown people of
  the world in its list `adults`; `tools/validate_people.py` checks it. Players can never be one of them.
  `figures/creatures.json` says which creature is drawn as which figure, such as a rat, and
  `models3d/creatures.json` the same for 3D models; `tools/validate_creatures.py` checks both.
- `materials/kinds.json` says for each old wall, rock and roof picture which shape and
  material clients draw instead; `docs/WALL_KINDS.md` explains it and
  `tools/validate_wall_kinds.py`, part of the aggregate validator, checks it. A map that
  uses a new picture of a wall, rock or roof needs it in the table, as a shape or with
  the reason why it stays a picture. Take its sides from the picture, not from its number.
  `materials/ground-kinds.json` says the same for floors, with the pictures in
  `materials/ground/`; a floor that is not in it keeps its old picture.
  `docs/GROUND_MATERIALS.md` explains both. `materials/thing-kinds.json` says which plants,
  leaves and stones from `materials/things/` a floor gets; `docs/GROUND_THINGS.md` explains it.
  `materials/object-kinds.json` says which picture from `materials/objects/` stands for an old one
  of furniture, a plant, a rock, a lamp, a part of a ship, a cart, stairs and so on.
  `materials/object-mixes.json` says which old picture gets several new ones; the place decides which
  one is drawn (`docs/OBJECT_PICTURES.md`).
  `materials/items/` has the pictures of items that Classic does not have, and new icons for old
  items; `materials/item-kinds.json` says which old picture gets which
  (`docs/ITEM_PICTURES.md`). `materials/water/` has the pictures of water (`docs/WATER_PICTURES.md`),
  `materials/lava/` and `materials/slabs/` those of lava and loose slabs (`docs/LAVA_AND_SLABS.md`). Never put any of them into `arch/`.
- `models3d/` has 3D models of things and `models3d/models.tsv`, which says which pictures
  they stand for; `docs/MODELS.md` explains them. `tools/validate_models.py`, part of the
  aggregate validator, checks them. They come here finished: never edit the models or the
  table here. `tools/check_models.py` came with them at first and is our own now. Renaming a picture or an archetype that is in the
  table needs a new table.
- The `Map checker` CI job builds the classic runtime and runs the Qt map
  checker from the `atrinik/tools` revision pinned in `check.yml`. It fails on
  any finding (`--fail-on-findings`). It skips `maps/celestial-fixtures/`
  (`--exclude`), whose hash-pinned test maps are minimal on purpose. Fix new
  findings in the content (or the checker, for a false positive) rather than
  suppressing them.
- `tools/world_conversion` converts every map and definition into a Tilewright
  world until the one-time switch described in `docs/WORLD_CONVERSION.md`. The
  `World conversion` CI job runs it with the Tilewright release pinned in
  `check.yml`. A map that no longer converts fails the job: fix the map, or
  teach the converter about it, and never drop content to make it pass. A field
  that is new for a type of object needs a name in
  `tools/world_conversion/fields.json`, after what Classic's code does with it. A new
  kind of condition or effect in an interface file needs one in
  `tools/world_conversion/dialogue.py` and `docs/WORLD_DIALOGUE.md`. A new
  kind of item needs a group, a new container that players carry a place among the
  bags or not, and a new spell its values, in `tools/world_conversion/rules.json`
  (`docs/WORLD_RULES.md`). A look that only special items have needs a line in
  `tools/world_conversion/looks.json` (`docs/WORLD_LOOKS.md`). A new
  dye, look or item that can be worn needs its lines in `figures/dyes_kept.json`, from
  `python3 tools/validate_dyes.py --add` and never by hand (`docs/WORLD_DYES.md`). A new
  walk-in shop needs a
  character who gets its goods, in `tools/world_conversion/trade.json`, and new words of a
  merchant or priest in Python the same ones in `services.xml` or `characters.xml` beside
  it (`docs/WORLD_TRADE.md`).
  Something new on a map around Brynknot that stands where plants for dyes lie fails the
  conversion: move the plant in `tools/world_conversion/newcomers.json` (`docs/WORLD_DYES.md`).
  The same goes for the places of teens, and for the names of people who became one, in
  `tools/world_conversion/young.json` (`docs/WORLD_AGES.md`), and for those of thelra and
  of guards with a name in `tools/world_conversion/faces.json`. A new name of a guard goes there too
  (`docs/WORLD_LOOKS.md`).
  A new script needs an owner, and a changed script of a trigger the same change, in
  `tools/world_conversion/triggers.json` (`docs/WORLD_TRIGGERS.md`). A new region under the
  open sky, floor, clothing material, fire or lamp needs a line in
  `tools/world_conversion/weather.json` (`docs/WORLD_WEATHER.md`). New open water needs a
  line in `tools/world_conversion/water.json`, and a river that ends in the sea its place there
  (`docs/WORLD_WATER.md`). Whoever is a child or a teen
  needs a line in `tools/world_conversion/ages.json` and a look in `figures/people.json`
  (`docs/WORLD_AGES.md`). The
  authored files stay the source; do not commit converted output.
- `tools/old_pictures.tsv` lists the old pictures that players of the new game still see. The
  `World conversion` job fails if a change brings one that is not in it, or gets rid of one.
  Change the lines that it prints, and use a picture from the list where one will do
  (`docs/OLD_PICTURES.md`).
- Implementing agents must read the latest dependency review job summary for the
  current PR head even when a bot comment exists; comments may be stale. Fix
  actionable introduced findings or record explicit maintainer acceptance of
  existing risk before merging. Findings are advisory and require no additional
  human approval. License metadata reporting does not automate compatibility
  decisions; existing repository license policies remain authoritative.
- Commits and pull-request titles use Conventional Commits. Every squash merge
  is released by semantic-release. Use full GitHub issue URLs for nonclosing
  cross-repository linkage in pull-request bodies; `owner/repository#number`
  shorthand is reserved for explicit closing lines because release notes list
  leftover shorthand against the commit, and breaking-change notes link it to
  this repository. The check applies to bodies that reach the release notes:
  `feat`, `feature`, `fix`, `perf` and `revert` titles, and any commit marked
  breaking or carrying a `Release-As:` line. Hidden types such as Dependabot's
  `chore(deps)` are not rendered, so their quoted upstream changelogs pass
  unchanged.
- Historical `1.x` releases remain immutable. Live ruleset removal and exact
  branch deletion belong only to the separately authorized governance gate.
- Preserve unrelated work and finish with `git diff --check`.
- Update this and any nested `AGENTS.md` in the same change when major rework
  alters content ownership, layout, identities, collection, or validation.
