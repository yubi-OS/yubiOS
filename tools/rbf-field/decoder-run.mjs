// End-to-end training, generation, independent re-embedding and scoring.
import fs from "node:fs";
import {createHash} from "node:crypto";
import {spawnSync} from "node:child_process";
import {fileURLToPath} from "node:url";
import {MODEL, schemaTreeBank, embedAll, sha256} from "./sources.mjs";
import {WRITER,writerInput,scoreDecoder,attachReadout} from "./decoder-score.mjs";
const [checkpoint,output,budget="256",coordinates="48"]=process.argv.slice(2);
if(!checkpoint||!output)throw Error("usage: node decoder-run.mjs CHECKPOINT REPORT [MAX_TOKENS] [PCA_COUNT|rank|ambient]");
const {CLOUDFLARE_API_TOKEN:token,CLOUDFLARE_ACCOUNT_ID:account}=process.env;
if(!token||!account)throw Error("Cloudflare Workers AI credentials required");
async function infer(model,body){
  const response=await fetch("https://api.cloudflare.com/client/v4/accounts/"+account+"/ai/run/"+model,
    {method:"POST",headers:{authorization:"Bearer "+token,"content-type":"application/json"},body:JSON.stringify(body)});
  if(!response.ok)throw Error("Workers AI HTTP "+response.status);
  const envelope=await response.json();if(!envelope.success)throw Error("Workers AI inference failed");
  return envelope.result;
}
const bank=await schemaTreeBank(async url=>{const r=await fetch(url);if(!r.ok)throw Error("source HTTP "+r.status);return r.text();});
const embed=texts=>embedAll(texts,text=>infer(MODEL,{text}));
const {X}=await embed(bank.texts);
const rows=bank.texts.map((text,i)=>({text,term:bank.names[i],family:bank.paths[i][1],split:bank.split[i]}));
const training=spawnSync(process.env.PYTHON||"python3",[fileURLToPath(new URL("./decoder.py",import.meta.url)),"train",checkpoint,"--max-tokens",budget,"--coordinates",coordinates],
  {input:JSON.stringify({rows,vectors:X}),encoding:"utf8",maxBuffer:64*1024*1024});
if(training.status!==0)throw Error(training.stderr||"training failed");
const samples=JSON.parse(training.stdout);
for(const row of samples){
  row.realized=(await infer(WRITER,writerInput(row.outline,Number(process.env.RBF_WRITER_MAX_TOKENS ?? budget)))).response;
  if(!row.realized?.trim())throw Error("empty definition");
}
const embeddings={};
for(const name of ["gold","direct","compressed","realized"])embeddings[name]=(await embed(samples.map(r=>r[name]))).X;
const metrics=scoreDecoder(samples,embeddings,rows.filter(r=>r.split==="reference").map(r=>r.text));
const predictions=await Promise.all(samples.map(async({gold,...r})=>({...r,gold_sha256:await sha256(gold)})));
const catalogue = new URL("../../papers/data/rbf-field/post-lens-patterns.jsonl", import.meta.url);
const patterns = fs.readFileSync(catalogue, "utf8").trim().split("\n").map(line => JSON.parse(line));
const report = {
  source_csv_sha256: bank.provenance.csv_sha256,
  encoder: MODEL,
  max_tokens: Number(budget),
  coordinates,
  writer: WRITER,
  writer_max_tokens: Number(process.env.RBF_WRITER_MAX_TOKENS ?? budget),
  train: rows.filter(r => r.split === "reference").length,
  holdout: rows.filter(r => r.split === "field").length,
  scored: predictions.length,
  checkpoint_sha256: createHash("sha256").update(fs.readFileSync(checkpoint)).digest("hex"),
  metrics,
  predictions: attachReadout(predictions, patterns),
};
fs.writeFileSync(output, JSON.stringify(report, null, 2) + "\n");
