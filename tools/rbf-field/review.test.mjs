import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { groupTest, rbf, sqdist, summarize } from "./core.mjs";
import { einstein } from "./graphdim.mjs";
import { scalingWindows, spectralFollowup, graphFromRanks } from "./scaling.mjs";
import { embedAll, readLiteral } from "./sources.mjs";
import { greedyPaths } from "./placement.mjs";

// The SSM stage map and runner must stand alone. Local numerical modules
// can have legacy filenames. Cloudflare's optional embedder is independent.
const tools = fileURLToPath(new URL("./", import.meta.url));
const data = fileURLToPath(new URL("../../papers/data/rbf-field/", import.meta.url));
const external = /\/jev\/|steady[._-]?orbit|\bsos[_-](?:api|mcp|url|client)|\b(?:mcp|sos)\.(?:call_?tool|execute|request)|\/mcp\b/i;
function checkIsolation(path) {
  const hit = external.exec(readFileSync(path, "utf8"));
  if (hit) assert.fail(`${path} contains an external service dependency: ${hit[0]}`);
}
for (const example of [
  ["", "api", "jev", "map", "embed"].join("/"),
  ["", "jev", "maps"].join("/"),
  ["", "jev", "corpus", "oracle"].join("/"),
  "https://steady-orbit.example",
  "mcp__steady_orbit_systems__invoke",
  "SOS_API_URL",
  "mcp.call_tool('map')",
]) assert.match(example, external);
for (const file of ["DATAFLOW.md", "MATH.md", "README.md"]) checkIsolation(join(data, file));
for (const file of readdirSync(tools)) {
  if (file === "review.test.mjs") continue;
  if (/\.(?:py|[cm]?js|ts|sh|md)$/.test(file)) checkIsolation(join(tools, file));
}

// Run the Q7 image measurement with both fetch and socket connections
// disabled, including during dynamic import. Compare all eight full records.
const rasters = join(data, "reciprocal", "oracle");
const scratch = mkdtempSync(join(tmpdir(), "ssm-oracle-"));
try {
  const output = join(scratch, "verdicts.json");
  execFileSync(process.execPath, [
    "--input-type=module", "--eval", `
      import { Socket } from "node:net";
      import { pathToFileURL } from "node:url";
      globalThis.fetch = Socket.prototype.connect = () => { throw Error("Network disabled"); };
      await import(pathToFileURL(process.argv[1]));
    `, join(tools, "local-oracle.mjs"), rasters, output,
  ]);
  assert.deepEqual(readFileSync(output), readFileSync(join(rasters, "verdicts.json")));
} finally {
  rmSync(scratch, { recursive: true, force: true });
}

const emitter = fileURLToPath(new URL("./sandbox.mjs", import.meta.url));
const emit = (B) => execFileSync(process.execPath, [emitter, "graph", String(B)], { encoding: "utf8" });
const payload = (s) => {
  const match = /^const payload = ([\s\S]+?)^};\nconst bytes = /m.exec(s);
  assert.ok(match, "inner payload source not found");
  return match[1] + "}";
};
const digest = (source) => createHash("sha256").update(source).digest("hex");
const original = payload(emit(19));
assert.notEqual(digest(original), digest(payload(emit(199))));
assert.match(original, /const MODEL = "@cf\/baai\/bge-m3"/);
assert.notEqual(digest(original), digest(original.replace("@cf/baai/bge-m3", "@cf/example/model")));

const X = Array.from({ length: 12 }, (_, i) => [i < 11 ? 1 : -1, 0]);
const T = groupTest([rbf(sqdist(X), 1)], [0, 0, ...Array(10).fill(1)], X.map((_, i) => i), 199, 20261130);
assert.ok(T.kernels[0].T < 0);
assert.equal(T.kernels[0].p, 1);
assert.equal(einstein(4, 4, 2, { d_s: NaN, d_l: 1, d_w: 1 }).verdict, "insufficient");

const g = greedyPaths({ example: () => 1 }, [["Thing", "A", "r"], ["Thing", "A", "q"]], [0], [1]);
assert.equal(g.summary.depth_input, "true ancestor depth");
assert.equal(g.summary.scorers.example.full_path_correct, 1);
assert.throws(() => readLiteral("const A = 'unfinished", "A"), /unterminated string/);
assert.throws(() => readLiteral("const A = // no newline", "A"), /unexpected token/);
await assert.rejects(embedAll(["x", "y"], async () => ({ data: [[1, 2], [3]] })), /invalid embedding vector/);
await assert.rejects(embedAll(["x"], async () => ({ data: [[0, 0]] })), /invalid embedding vector/);
await assert.rejects(embedAll(["x"], async () => ({ data: [[0, 1]], shape: [1, 7] })), /invalid embedding shape/);
assert.equal((await embedAll(["x"], async () => ({ data: [[0, 1]], shape: [1, 2] }))).X.length, 1);

const ring = Array.from({ length: 128 }, (_, i) => [(i + 127) % 128, (i + 1) % 128]);
const control = scalingWindows(ring);
assert.equal(control.diameter, 64);
assert.equal(summarize(20261130), 20261130);
assert.equal(scalingWindows([[1], [0]]).stationary_msd, 0.5);
assert.equal(control.mass.status, "fit");
assert.equal(control.walk.status, "fit");
assert.ok(Math.abs(control.mass.exponent - 1) < 0.12);
const h = spectralFollowup(ring, 20261130);
assert.equal(h.spectral.status, "fit");
assert.ok(Math.abs(h.spectral.exponent - 1) < 0.2);
const dense = Array.from({ length: 8 }, (_, i) => Array.from({ length: 8 }, (_, j) => j).filter((j) => i !== j));
assert.equal(scalingWindows(dense).mass.status, "insufficient_window");
assert.throws(() => scalingWindows([[1], [0], []]), /requires connected graph/);
assert.deepEqual(graphFromRanks([[1, 2], [0, 2], [0, 1]], 1, "mutual"), [[1], [0], []]);
console.log("Passed offline review regressions");
