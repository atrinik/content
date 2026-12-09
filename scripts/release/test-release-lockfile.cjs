"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

// The npm CLI bundles dependencies that `overrides` cannot patch. It came only
// with the semantic-release wrapper, which .npmrc keeps out as the plugins'
// peer; see scripts/release/semantic.mjs.
const lock = JSON.parse(fs.readFileSync(path.resolve(__dirname, "../../package-lock.json"), "utf8"));
const unwanted = Object.keys(lock.packages).filter((key) => /(^|\/)node_modules\/(npm|semantic-release)$/.test(key));
assert.deepEqual(unwanted, [], "Regenerate package-lock.json with the legacy-peer-deps setting in .npmrc");
// Core loads plugins from its own node_modules first, so a copy nested there
// would silently replace the plugin pinned in package.json.
const {devDependencies} = require("../../package.json");
const shadowing = Object.keys(devDependencies)
  .filter((name) => name.startsWith("@semantic-release/") && name !== "@semantic-release/core")
  .filter((name) => `node_modules/@semantic-release/core/node_modules/${name}` in lock.packages);
assert.deepEqual(shadowing, [], "Keep the pinned @semantic-release plugins within @semantic-release/core's ranges");
console.log("release lockfile: no npm CLI, semantic-release wrapper or shadowed plugin");
