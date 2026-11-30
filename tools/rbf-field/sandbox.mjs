#!/usr/bin/env node
// Emit one self-contained async arrow function that runs the live data flow inside the
// Cloudflare API sandbox (the Cloudflare MCP `execute` tool): Browser Rendering fetches the
// public sources, Workers AI embeds them, analyze() measures, and only the report is returned.
// The sandbox forbids eval, so the function sources are pasted verbatim. The report carries a
// SHA-256 of every function's source text; `--hashes` prints the same digests from this
// checkout, so a reader can confirm the sandbox ran exactly this commit's code.
//   node tools/rbf-field/sandbox.mjs schema|onto|both [B] > /tmp/sandbox.js
//   node tools/rbf-field/sandbox.mjs --hashes
import fs from "node:fs";

const strip = (f) => fs.readFileSync(new URL(f, import.meta.url), "utf8")
  .replace(/^import .*$/gm, "").replace(/^export (?=(async )?function|const)/gm, "");
const body = strip("core.mjs") + "\n" + strip("sources.mjs");
const fns = [...body.matchAll(/^(?:async )?function (\w+)/gm)].map((m) => m[1]);

if (process.argv[2] === "--hashes") {
  const path = "/tmp/rbf-field-hashes-" + process.pid + ".mjs";
  fs.writeFileSync(path, body + `\nexport const fns = { ${fns.join(", ")} };\nexport { sha256 };\n`);
  const m = await import(path);
  fs.unlinkSync(path);
  const out = {};
  for (const [k, f] of Object.entries(m.fns)) out[k] = (await m.sha256(String(f))).slice(0, 16);
  out.all = await m.sha256(Object.values(m.fns).map(String).join("\n"));
  process.stdout.write(JSON.stringify(out, null, 1) + "\n");
  process.exit(0);
}

const which = process.argv[2], B = Number(process.argv[3] || 999);
if (!["schema", "onto", "both"].includes(which)) { console.error("usage: sandbox.mjs schema|onto|both [B] | --hashes"); process.exit(2); }
const banks = which === "both" ? ["schema", "onto"] : [which];
process.stdout.write(`async () => {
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
const out = { function_sha256 };
for (const which of ${JSON.stringify(banks)}) {
  const started = new Date().toISOString();
  const bank = which === "schema" ? await schemaBank(getText) : await ontoBank(getText);
  const { X, meta } = await embedAll(bank.texts, embedBatch);
  const spec = which === "schema" ? schemaSpec(bank, X) : ontoSpec(bank, X);
  spec.B = ${B};
  const report = analyze(spec);
  delete report.kernel_names;
  report.bank = bank.name;
  report.provenance = { ...bank.provenance, model: MODEL, embedded_utc: started, batches: meta, texts_sha256: await sha256(JSON.stringify(bank.texts)) };
  // Drift probes against any earlier bank: each row's first coordinate and each adjacent-row cosine.
  if (which === "schema") report.drift_probe = { first_coordinate: X.map((x) => +x[0].toFixed(6)),
    adjacent_cosine: X.slice(1).map((x, i) => +(dot(x, X[i]) / Math.sqrt(dot(x, x) * dot(X[i], X[i]))).toFixed(6)) };
  out[which] = summarize(report);
}
return out;
}
`);
