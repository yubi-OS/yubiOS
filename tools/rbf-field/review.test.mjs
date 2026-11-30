import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";
import { groupTest, rbf, sqdist } from "./core.mjs";
import { einstein } from "./graphdim.mjs";
import { greedyPaths } from "./placement.mjs";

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
console.log("Passed offline review regressions");
