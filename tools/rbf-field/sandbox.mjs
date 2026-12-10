#!/usr/bin/env node
// Emit one self-contained async arrow function that runs the live data flow inside the
// Cloudflare API sandbox (the Cloudflare MCP `execute` tool): Browser Rendering fetches the
// public sources, Workers AI embeds them, the analysis runs, and only the report is returned.
// The sandbox forbids eval, so the function sources are pasted verbatim, and only the top-level
// declarations a mode needs are emitted. The report carries a SHA-256 of every emitted
// function's source text; `--hashes MODE` prints the same digests from this checkout, so a
// reader can confirm the sandbox ran exactly this commit's code.
//   node tools/rbf-field/sandbox.mjs schema|onto|both|tree|place|pack|graph|scale [B] > /tmp/sandbox.js
//   node tools/rbf-field/sandbox.mjs --hashes schema|onto|both|tree|place|pack|graph|scale
import fs from "node:fs";

const read = (f) => fs.readFileSync(new URL(f, import.meta.url), "utf8")
  .replace(/^import [\s\S]*?;\n/gm, "").replace(/^export (?=(async )?function|const)/gm, "");
// Top-level chunks: a blank line followed by an unindented line starts a new chunk.
const chunks = [];
for (const f of ["core.mjs", "hierarchy.mjs", "placement.mjs", "packing.mjs", "graphdim.mjs", "scaling.mjs", "readout.mjs", "sources.mjs"]) {
  for (const part of read(f).split(/\n\n(?=\S)/)) {
    const decls = [...part.matchAll(/^(?:async )?function (\w+)|^const (\w+)/gm)];
    if (decls.length) chunks.push({ names: decls.map((m) => m[1] || m[2]), fns: decls.filter((m) => m[1]).map((m) => m[1]), text: part.trimEnd() });
  }
}
const byName = new Map(chunks.flatMap((c) => c.names.map((n) => [n, c])));
// Close the dependency set over identifiers that name another chunk.
function closure(roots) {
  const keep = new Set(), stack = [...roots];
  while (stack.length) {
    const n = stack.pop();
    if (keep.has(n) || !byName.has(n)) continue;
    for (const m of byName.get(n).names) keep.add(m);
    for (const id of byName.get(n).text.match(/[A-Za-z_$][\w$]*/g)) if (byName.has(id) && !keep.has(id)) stack.push(id);
  }
  return chunks.filter((c) => c.names.some((m) => keep.has(m)));
}
const ROOTS = {
  readout: ["analyzeReadout", "summarize", "schemaTreeBank", "treeSpec", "embedAll", "sha256", "MODEL"],
  schema: ["analyze", "summarize", "schemaBank", "schemaSpec", "embedAll", "sha256", "MODEL"],
  onto: ["analyze", "summarize", "ontoBank", "ontoSpec", "embedAll", "sha256", "MODEL"],
  both: ["analyze", "summarize", "schemaBank", "schemaSpec", "ontoBank", "ontoSpec", "embedAll", "sha256", "MODEL"],
  tree: ["analyzeTree", "summarize", "schemaTreeBank", "treeSpec", "embedAll", "sha256", "MODEL"],
  scale: ["analyzeScaling", "summarize", "schemaTreeBank", "treeSpec", "embedAll", "sha256", "MODEL"],
  graph: ["analyzeGraphDim", "summarize", "schemaTreeBank", "treeSpec", "embedAll", "sha256", "MODEL"],
  pack: ["analyzePacking", "summarize", "schemaTreeBank", "treeSpec", "embedAll", "sha256", "MODEL"],
  place: ["analyzePlacement", "summarize", "schemaTreeBank", "treeSpec", "embedAll", "sha256", "MODEL"],
};
const mode = process.argv[2] === "--hashes" ? process.argv[3] : process.argv[2];
if (!ROOTS[mode]) { console.error("usage: sandbox.mjs schema|onto|both|tree|place|pack|graph|scale [B] | --hashes MODE"); process.exit(2); }
const kept = closure(ROOTS[mode]);
const body = kept.map((c) => c.text).join("\n\n");
const fns = kept.flatMap((c) => c.fns);

if (process.argv[2] === "--hashes") {
  const path = "/tmp/rbf-field-hashes-" + process.pid + ".mjs";
  fs.writeFileSync(path, body + `\nexport const fns = { ${fns.join(", ")} };\n`);
  const m = await import(path);
  fs.unlinkSync(path);
  const out = {};
  for (const [k, f] of Object.entries(m.fns)) out[k] = (await m.fns.sha256(String(f))).slice(0, 16);
  out.all = await m.fns.sha256(Object.values(m.fns).map(String).join("\n"));
  process.stdout.write(JSON.stringify(out, null, 1) + "\n");
  process.exit(0);
}

const B = Number(process.argv[3] || (mode === "tree" ? 499 : mode === "place" || mode === "pack" ? 199 : (mode === "graph" || mode === "scale") ? 19 : 999));
const banks = mode === "both" ? ["schema", "onto"] : [mode];
if (!Number.isSafeInteger(B) || B < 2) throw new RangeError("B must be an integer >= 2");
process.stdout.write(`async () => {
const payload = async () => {
${body}

const getText = async (url) => {
  const r = await cloudflare.request({ method: "POST", path: \`/accounts/\${accountId}/browser-rendering/content\`, body: { url } });
  if (!r.success) throw new Error("browser rendering failed for " + url);
  return r.result;
};
const embedBatch = async (text) => (await cloudflare.request({ method: "POST", path: \`/accounts/\${accountId}/ai/run/\${MODEL}\`, body: { text } })).result;
const fns = { ${fns.join(", ")} };
const function_sha256 = {};
for (const [k, f] of Object.entries(fns)) function_sha256[k] = (await sha256(String(f))).slice(0, 16);
function_sha256.all = await sha256(Object.values(fns).map(String).join("\\n"));
const out = { function_sha256, run_config: { mode: ${JSON.stringify(mode)}, B: ${mode === "scale" ? "null" : B}, default_seed: 20261130 } };
for (const which of ${JSON.stringify(banks)}) {
  const started = new Date().toISOString();
  ${mode === "readout" || mode === "tree" || mode === "place" || mode === "pack" || mode === "graph" || mode === "scale" ? `const bank = await schemaTreeBank(getText);
  const { X, meta } = await embedAll(bank.texts, embedBatch);
  const spec = treeSpec(bank, X);
  spec.B = ${B};
  const report = ${mode === "readout" ? "analyzeReadout" : mode === "tree" ? "analyzeTree" : mode === "pack" ? "analyzePacking" : mode === "graph" ? "analyzeGraphDim" : mode === "scale" ? "analyzeScaling" : "analyzePlacement"}(spec);` : `const bank = which === "schema" ? await schemaBank(getText) : await ontoBank(getText);
  const { X, meta } = await embedAll(bank.texts, embedBatch);
  const spec = which === "schema" ? schemaSpec(bank, X) : ontoSpec(bank, X);
  spec.B = ${B};
  const report = analyze(spec);
  delete report.kernel_names;`}
  if (which === "readout") report.text_sha256 = await Promise.all(bank.texts.map(sha256));
  report.bank = bank.name;
  report.provenance = { ...bank.provenance, model: MODEL, embedded_utc: started, batches: meta.length, pooling: [...new Set(meta.map((b) => b.pooling))], texts_sha256: await sha256(JSON.stringify(bank.texts)) };
  out[which] = summarize(report);
}
return out;
};
const bytes = new TextEncoder().encode(String(payload));
const hash = await crypto.subtle.digest("SHA-256", bytes);
const payload_sha256 = Array.from(new Uint8Array(hash), (x) => x.toString(16).padStart(2, "0")).join("");
return { ...await payload(), payload_sha256 };
}
`);
