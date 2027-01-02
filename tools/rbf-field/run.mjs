#!/usr/bin/env node
import { analyzeReadout } from "./readout.mjs";
// Live run: fetch the bank, embed it with Workers AI now, run the data flow, print the report.
//   CLOUDFLARE_ACCOUNT_ID=... CLOUDFLARE_API_TOKEN=... node tools/rbf-field/run.mjs schema|onto [--out report.json]
// This live runner emits a report. Other experiments keep separate vector fixtures for offline replay.
// --drift FILE.npy compares today's schema vectors with an existing float32 bank (e.g. PR #340's).
import fs from "node:fs";
import { analyze, summarize } from "./core.mjs";
import { analyzeTree } from "./hierarchy.mjs";
import { analyzePlacement } from "./placement.mjs";
import { analyzePacking } from "./packing.mjs";
import { analyzeScaling } from "./scaling.mjs";
import { analyzeGraphDim } from "./graphdim.mjs";
import { MODEL, embedAll, ontoBank, ontoSpec, schemaBank, schemaSpec, schemaTreeBank, sha256, treeSpec } from "./sources.mjs";

const args = process.argv.slice(2);
const which = args[0];
const opt = (k) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : null; };
if (!["schema", "onto", "tree", "place", "pack", "graph", "scale", "readout"].includes(which)) {
  console.error("usage: run.mjs schema|onto|tree|place|pack|graph|scale [--out FILE] [--drift FILE.npy] [--B N]");
  process.exit(2);
}
const account = process.env.CLOUDFLARE_ACCOUNT_ID, token = process.env.CLOUDFLARE_API_TOKEN;
if (!/^[a-f0-9]{32}$/i.test(account || "") || !token) {
  console.error("set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN: this tool only measures live embeddings");
  process.exit(2);
}

const getText = async (url) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + " -> HTTP " + r.status);
  return r.text();
};
const embedBatch = async (text) => {
  const r = await fetch(`https://api.cloudflare.com/client/v4/accounts/${account}/ai/run/${MODEL}`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  const env = await r.json();
  if (!env.success) throw new Error("Workers AI: " + JSON.stringify(env.errors));
  return env.result;
};

export function readNpyFloat32(path) {
  const buf = fs.readFileSync(path);
  const hlen = buf.readUInt16LE(8);
  const header = buf.slice(10, 10 + hlen).toString("latin1");
  if (!header.includes("'<f4'") || header.includes("True")) throw new Error("expected little-endian float32, C order");
  const [n, d] = header.match(/\((\d+),\s*(\d+)\)/).slice(1).map(Number);
  const f = new Float32Array(buf.buffer.slice(buf.byteOffset + 10 + hlen, buf.byteOffset + 10 + hlen + 4 * n * d));
  return Array.from({ length: n }, (_, i) => Array.from(f.subarray(i * d, (i + 1) * d)));
}

const started = new Date().toISOString();
const bank = which === "schema" ? await schemaBank(getText) : which === "onto" ? await ontoBank(getText) : await schemaTreeBank(getText);
const { X, meta } = await embedAll(bank.texts, embedBatch);
const spec = which === "schema" ? schemaSpec(bank, X) : which === "onto" ? ontoSpec(bank, X) : treeSpec(bank, X);
if (opt("--B")) spec.B = Number(opt("--B"));
const report = which === "readout" ? analyzeReadout(spec) : which === "tree" ? analyzeTree(spec) : which === "place" ? analyzePlacement(spec) : which === "pack" ? analyzePacking(spec) : which === "graph" ? analyzeGraphDim(spec) : which === "scale" ? analyzeScaling(spec) : analyze(spec);
if (which === "readout") report.text_sha256 = await Promise.all(bank.texts.map(sha256));
report.bank = bank.name;
report.provenance = { ...bank.provenance, model: MODEL, embedded_utc: started, batches: meta, texts_sha256: await sha256(JSON.stringify(bank.texts)) };
if (opt("--drift")) {
  const old = readNpyFloat32(opt("--drift"));
  const cos = X.map((x, i) => {
    let a = 0, b = 0, c = 0;
    for (let j = 0; j < x.length; j++) { a += x[j] * old[i][j]; b += x[j] * x[j]; c += old[i][j] * old[i][j]; }
    return a / Math.sqrt(b * c);
  });
  report.drift = { rows: cos.length, min_cosine: Math.min(...cos), mean_cosine: cos.reduce((s, v) => s + v, 0) / cos.length };
}
const out = JSON.stringify(summarize(report), null, 1) + "\n";
if (opt("--out")) fs.writeFileSync(opt("--out"), out); else process.stdout.write(out);
