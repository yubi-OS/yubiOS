// Optional outline realization. Only the predicted words enter the hosted writer.
import fs from "node:fs";
import {spawnSync} from "node:child_process";
import {fileURLToPath} from "node:url";
import {WRITER,writerInput} from "./decoder-score.mjs";
const [checkpoint,...flags]=process.argv.slice(2);
if(!checkpoint||flags.some(f=>!["--profile","--realize"].includes(f)))
  throw Error("usage: node decode-one.mjs CHECKPOINT [--profile] [--realize] < vector.json");
const p=spawnSync(process.env.PYTHON||"python3",[
  fileURLToPath(new URL("./decoder.py",import.meta.url)),flags.includes("--profile")?"decode-profile":"decode",checkpoint
],{input:fs.readFileSync(0),encoding:"utf8"});
if(p.status!==0)throw Error(p.stderr||"decoder failed");
const result=JSON.parse(p.stdout);
if(flags.includes("--realize")){
  const {CLOUDFLARE_ACCOUNT_ID:id,CLOUDFLARE_API_TOKEN:token}=process.env;
  if(!id||!token)throw Error("Workers AI credentials required for outline realization");
  const res=await fetch("https://api.cloudflare.com/client/v4/accounts/"+id+"/ai/run/"+WRITER,{
    method:"POST",headers:{authorization:"Bearer "+token,"content-type":"application/json"},
    body:JSON.stringify(writerInput(result.outline,Number(process.env.RBF_WRITER_MAX_TOKENS ?? 256)))
  });
  if(!res.ok)throw Error("Workers AI HTTP "+res.status);
  const envelope=await res.json();
  if(!envelope.success||!envelope.result?.response?.trim())throw Error("empty writer output");
  result.realized=envelope.result.response;
}
console.log(JSON.stringify(result,null,2));
