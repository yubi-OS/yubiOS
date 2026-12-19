// Run source acquisition before decoding and returned acquisition after generating.
import fs from "node:fs";
import path from "node:path";
import {createHash} from "node:crypto";
import {MODEL,embedAll} from "./sources.mjs";
const [mode,folder]=process.argv.slice(2);
if(!["source","returned"].includes(mode)||!folder)
  throw Error("usage: node reciprocal-acquire.mjs source|returned FOLDER");
const {CLOUDFLARE_ACCOUNT_ID:account,CLOUDFLARE_API_TOKEN:token}=process.env;
if(!account||!token) throw Error("Workers AI credentials required for acquisition");
const source=mode==="source";
const rows=JSON.parse(fs.readFileSync(path.join(folder,source?"input.json":"generations.json")));
const texts=(source?["reference","probe"]:["direct","profile"]).flatMap(k=>rows.map(r=>r[k]));
if(texts.length!==14||texts.some(t=>typeof t!=="string"||!t)) throw Error("expected fourteen nonempty texts");
const {X,meta}=await embedAll(texts,async text=>{
  const response=await fetch("https://api.cloudflare.com/client/v4/accounts/"+account+"/ai/run/"+MODEL,{
    method:"POST",headers:{authorization:"Bearer "+token,"content-type":"application/json"},
    body:JSON.stringify({text})});
  if(!response.ok)throw Error("Workers AI HTTP "+response.status);
  const envelope=await response.json();
  if(!envelope.success)throw Error("Workers AI inference failed");
  return envelope.result;
},14);
if(X.some(row=>row.length!==1024))throw Error("expected BGE-M3 width 1024");
const bytes=Buffer.alloc(4*1024*X.length);
X.forEach((row,i)=>row.forEach((x,j)=>bytes.writeFloatLE(x,4*(1024*i+j))));
const receipt={model:MODEL,texts,shape:[texts.length,1024],pooling:meta[0].pooling,
  sha256:createHash("sha256").update(bytes).digest("hex"),encoding:"row-major little-endian float32",
  service:"Cloudflare Workers AI"};
fs.writeFileSync(path.join(folder,mode+".f32"),bytes);
fs.writeFileSync(path.join(folder,mode+"-receipt.json"),JSON.stringify(receipt,null,2)+"\n");
