# Reviewed archetype plural vocabulary

Every canonical `archetype:<Object ID>` has one explicit, non-empty `name_pl`.
The authored vocabulary is
[`tools/archetype-plurals-v1.json`](../tools/archetype-plurals-v1.json), keyed
by stable archetype ID rather than display text or source position. Its reviewed
SHA-256 is
`8d8f68c7e46787f5142f54d83afab77f10b5e1119ca71080031ce6eeabd7fe67`.

The manifest records the expected effective singular, object type, approved
plural, and review classification for all 3,579 definitions. It includes the
53 definitions that use their Object ID as the effective singular. The reviewed
baseline has 3,526 explicit singular names, 1,086 distinct effective singulars,
1,356 archetype files, 225 multipart continuations, and nine nested objects.
Multipart continuations and nested objects are deliberately excluded.

`tools/archetype_plurals.py` resolves definitions through the content catalog
and parses them with the lossless content core. `propose` is only a review aid;
it does not authorize a migration. The committed manifest records the completed
per-ID review, including irregular and compound nouns, already-plural and mass
nouns, proper names, spell/action labels, all internal controllers, and every
Object-ID fallback.

The migration is bound to the reviewed `main` and `1.x` baseline SHAs. It
pins the reviewed manifest digest and rejects source-tree, catalog, singular,
type, duplicate, partial, or existing-value drift. Every apply prepares and
dry-runs all deterministic batches of at most 64 files before one
migration-wide publication; a failure in any later batch rolls back all prior
replacements. Migration and recovery previews are stdout-only: `--output`
requires `--apply`, preserving their zero-write guarantee. A fully satisfied
rerun is a no-op.

```sh
python3 tools/archetype_plurals.py inventory --root .
python3 tools/archetype_plurals.py migrate --root .
python3 tools/archetype_plurals.py migrate --root . --apply
python3 tools/archetype_plurals.py audit --root .
python3 tools/archetype_plurals.py audit-source-delta --root .
```

The source-delta audit proves that the archetype corpus differs from the
reviewed branch baseline only by its 3,559 approved `name_pl` additions. The
semantic audit permanently requires exactly one matching plural on every
reviewed canonical definition. New canonical archetypes must have exactly one
explicit, non-empty plural; their ordinary content review owns the vocabulary.
An archetype of the reviewed catalog that is deleted on purpose is named in `REMOVED` in
`tools/archetype_plurals.py`; any other that is missing fails the audit.
[`docs/DELETED_ARCHETYPES.md`](DELETED_ARCHETYPES.md) lists them for people with maps of their own.
The historical manifest and cross-line proof remain unchanged, and migration
and recovery continue to reject additions to their reviewed catalog. The audit
rejects plurals on excluded multipart or nested objects.
`python3 tools/validate.py` runs the permanent semantic audit
and verifies that runtime collection preserves every authored `name_pl` line
byte-for-byte. The baseline-bound source-delta audit above is separate one-time
delivery evidence so it does not reject legitimate future archetype edits.
Ordinary migration rejects a partial corpus. If a process or host terminates
outside the transaction rollback handler, `recover` first verifies that the
partial baseline diff contains only exact reviewed plural additions, then
removes those additions. A durable ignored journal also identifies transaction
stage/backup files created after publication began, so recovery removes only
migration-owned artifacts and preserves anything that predates or runs outside
the journal. Each operation is cross-process serialized, and its journal token
is embedded in every owned artifact name.
If the content core reports an incomplete rollback, both its remaining backup
artifacts and the ownership journal are retained for explicit recovery.
Recovery is dry-run-first and safely repeatable after another interruption;
rerun the migration only after recovery reaches the reviewed baseline.

```sh
python3 tools/archetype_plurals.py recover --root .
python3 tools/archetype_plurals.py recover --root . --apply
```

Cross-line review compares each branch's independently resolved inventory:

```sh
python3 tools/archetype_plurals.py compare --root . \
  --other-root /absolute/path/to/the/other/content/worktree \
  --output tools/archetype-plurals-cross-line-v1.json
```

At the reviewed baselines all 3,559 IDs, singulars, types, and approved plurals
are shared, with no branch-only rows or differences. The committed comparison
is machine-readable proof of that result. Comparison verifies the `main` and
`1.x` checkout identities and both baseline-bound source deltas before labelling
the result, so same-root or swapped inputs fail closed.

## Main-line consumer status

No integrated replacement runtime currently consumes this archetype display
contract. `main` therefore proves schema, catalog, lossless-core, provenance,
and isolated runtime-collection preservation without claiming in-game display
behavior or routing validation through Classic. Wrapper replacement build and
runtime integration remains bounded by
[`atrinik/atrinik#266`](https://github.com/atrinik/atrinik/issues/266),
[`#269`](https://github.com/atrinik/atrinik/issues/269), and
[`#270`](https://github.com/atrinik/atrinik/issues/270).
