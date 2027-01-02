// Acquire the frozen bank once. Re-embed generated texts only after fitting the decoder.
import fs from "node:fs";
import {widthReceipt} from "./width-receipt.mjs";
import path from "node:path";
import {MODEL, schemaTreeBank, embedAll} from "./sources.mjs";
const [work, results, width] = process.argv.slice(2);
const {CLOUDFLARE_ACCOUNT_ID: account, CLOUDFLARE_API_TOKEN: token} = process.env;
if (!work || !account || !token) throw Error("usage: full-circle.mjs WORK [RESULTS [WIDTH]]; provide Workers AI credentials");
async function saveVectors(texts, name) {
  const {X} = await embedAll(texts, async text => {
    const r = await fetch("https://api.cloudflare.com/client/v4/accounts/"+account+"/ai/run/"+MODEL, {
      method:"POST", headers:{authorization:"Bearer "+token,"content-type":"application/json"},
      body:JSON.stringify({text})});
    if (!r.ok) throw Error("Workers AI HTTP "+r.status);
    const envelope = await r.json();
    if (!envelope.success) throw Error("embedding failed");
    return envelope.result;
  },16);
  if (X.some(row=>row.length!==1024)) throw Error("unexpected BGE-M3 width");
  const data = Buffer.alloc(4096*X.length);
  X.forEach((row,i)=>row.forEach((v,j)=>data.writeFloatLE(v,4096*i+4*j)));
  fs.writeFileSync(path.join(work,name),data);
  return data;
}
fs.mkdirSync(work,{recursive:true});
if (results) {
  if (width && !["48","96","192","rank","ambient"].includes(width)) throw Error("unknown width");
  const predictions = width
    ? JSON.parse(fs.readFileSync(path.join(results, "width-"+width+".json")))
    : fs.readFileSync(path.join(results,"decoder-budget-outputs.jsonl"),"utf8").trim().split("\n").map(line=>JSON.parse(line));
  const rows = fs.readFileSync(path.join(work,"rows.json"));
  const bank = width ? fs.readFileSync(path.join(work,"vectors.f32")) : null;
  const field = JSON.parse(rows).filter(r=>r.split==="field");
  if (predictions.length!==field.length || predictions.some((r,i)=>r.term!==field[i].term)) throw Error("held-out order mismatch");
  const texts = predictions.map(r => width ? r.text : r["256"].text);
  const returned = await saveVectors(texts, width ? "returned-"+width+".f32" : "returned.f32");
  if (width) {
    const receipt = widthReceipt(width,predictions,bank,rows,returned);
    fs.writeFileSync(path.join(work,"returned-"+width+".receipt.json"),JSON.stringify(receipt,null,2)+"\n");
  }
} else {
  const bank = await schemaTreeBank(async url=>{
    const r=await fetch(url);
    if(!r.ok)throw Error("source HTTP "+r.status);
    return r.text();
  });
  const rows=bank.texts.map((text,i)=>({text,term:bank.names[i],family:bank.paths[i][1],split:bank.split[i]}));
  await saveVectors(bank.texts,"vectors.f32");
  fs.writeFileSync(path.join(work,"rows.json"),JSON.stringify(rows));
}
