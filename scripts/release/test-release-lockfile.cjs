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
console.log("release lockfile: no npm CLI or semantic-release wrapper");
