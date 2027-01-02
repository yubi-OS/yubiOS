// One live input bank, six matched fits, one embedding per distinct generated string.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {execFileSync} from "node:child_process";
import {MODEL, schemaTreeBank, embedAll} from "./sources.mjs";

const [output] = process.argv.slice(2);
const {CLOUDFLARE_ACCOUNT_ID: account, CLOUDFLARE_API_TOKEN: token} = process.env;
if (!output || !account || !token) {
  throw Error("Supply an output directory, CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN");
}
const endpoint = "https://api.cloudflare.com/client/v4/accounts/" + account + "/ai/run/" + MODEL;
async function embed(texts) {
  const bank = await embedAll(texts, async text => {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: {authorization: "Bearer " + token, "content-type": "application/json"},
      body: JSON.stringify({text}),
    });
    if (!response.ok) throw Error("Workers AI HTTP " + response.status);
    const envelope = await response.json();
    if (!envelope.success) throw Error("Workers AI embedding failed");
    return envelope.result;
  }, 16);
  return bank.X;
}

const work = fs.mkdtempSync(path.join(os.tmpdir(), "rbf-decoder-ablation-"));
const python = fileURLToPath(new URL("./decoder-ablation.py", import.meta.url));
function trainOrScore(...args) {
  execFileSync(process.env.PYTHON || "python3", [python, work, ...args], {
    stdio: "inherit", env: {...process.env, OPENBLAS_NUM_THREADS: "1", OMP_NUM_THREADS: "1"},
  });
}
function save(name, value) {
  fs.writeFileSync(path.join(work, name), JSON.stringify(value));
}
try {
  const bank = await schemaTreeBank(async url => {
    const res = await fetch(url);
    if (!res.ok) throw Error("source HTTP " + res.status);
    return res.text();
  });
  const rows = bank.texts.map((text, i) => ({
    text, term: bank.names[i], family: bank.paths[i][1], split: bank.split[i],
  }));
  save("source.json", bank.provenance);
  save("rows.json", rows);
  save("bank.json", await embed(bank.texts));
  const distinct = new Set();
  for (const seed of [34210, 34211, 34212]) {
    for (const arm of ["native", "lensed"]) {
      trainOrScore("train", arm, String(seed));
      const predictions = JSON.parse(fs.readFileSync(path.join(work, arm + "-" + seed + ".json")));
      for (const row of predictions) distinct.add(row.text);
    }
  }
  const texts = [...distinct];
  save("texts.json", texts);
  save("generated-vectors.json", await embed(texts));
  trainOrScore("score", path.resolve(output));
} finally {
  fs.rmSync(work, {recursive: true, force: true});
}
