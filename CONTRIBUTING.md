# Contributing

`main` is the sole authored and released content source. The `1.x` line is
immutable rollback and migration evidence at its final Semantic Release
coordinate; it is not a supported delivery target. Historical tags, releases, assets,
checksums, licenses, attribution, and parity records remain preserved. Do not
recreate a maintenance line or change its governance without a new explicit
organization-owner decision. Release ownership and recovery boundaries are in
[`docs/RELEASE_LINES.md`](docs/RELEASE_LINES.md).

Open changes through a pull request whose title uses Conventional Commits
style. Use a full GitHub issue URL for nonclosing cross-repository references;
reserve `owner/repository#number` shorthand for explicit closing lines so
Semantic Release does not attach an unrelated issue to the release notes. The
rule covers pull requests whose body reaches those notes (`feat`, `feature`,
`fix`, `perf`, `revert`, and anything breaking or carrying `Release-As:`);
hidden types such as `chore` are exempt. Preserve nearby
`LICENSE` files and update attribution whenever an asset is added, replaced,
renamed, or moved. Do not assume a neighboring asset's license applies without
evidence.

Run `python3 tools/validate.py` before submitting a change. Generated collection
output is ignored and must not be committed.

Release automation installs the development dependencies from `package-lock.json`
with `npm ci` and runs `npm run release`, which starts semantic-release's engine,
`@semantic-release/core`, through `scripts/release/run.mjs` with only the plugins
in `.releaserc.json`. Use the Node.js version in the release workflow when
changing this tooling, and run `node scripts/release/test-release-policy.cjs`,
`node scripts/release/test-release-safety.cjs` and
`node scripts/release/test-release-lockfile.cjs` to check release behavior.
Preserve the ordinary npm lockfile so dependency review and Dependabot can
inspect updates.

The `semantic-release` wrapper package is not installed. Its default npm plugin,
unused here, brought the whole npm CLI, whose bundled dependencies (`tar`,
`glob`, `minimatch`, `undici` and others) `overrides` cannot patch. The plugins
still declare `semantic-release` as a peer, so `.npmrc` sets `legacy-peer-deps`
to keep npm from installing it. `test-release-lockfile.cjs` fails if the
lockfile installs npm or the wrapper again, or nests a pinned plugin under
core, which would load that copy instead of the pin.
