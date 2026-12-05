// Score fresh matched texts in the same external model space for all three arms.
import fs from "node:fs";
import path from "node:path";
import {pathToFileURL} from "node:url";
import {MODEL} from "./sources.mjs";
import {mulberry32} from "./core.mjs";

export const arms = ["decoder48","PC1-3","PC4-6"];
export function aligned(work,out) {
  const gold=JSON.parse(fs.readFileSync(path.join(work,"rows.json"))).filter(r=>r.split==="field");
  const preds=fs.readFileSync(path.join(out,"decoder-chart-outputs.jsonl"),"utf8").trim().split("\n").map(s=>JSON.parse(s));
  if (gold.length!==254 || preds.length!==254 || gold.some((r,i)=>r.term!==preds[i].term)) throw Error("term alignment");
  return preds.map((r,i)=>({...r,gold:gold[i].text}));
}
export function similarities(vectors) {
  const dot=(a,b)=>a.reduce((s,x,j)=>s+x*b[j],0);
  const [gold,...preds]=vectors;
  return gold.map((g,i)=>preds.map(p=>dot(g,p[i])/Math.sqrt(dot(g,g)*dot(p[i],p[i]))));
}
export function finish(out,rows,scores) {
  if(scores.length!==rows.length || scores.some(r=>r.length!==3 || r.some(x=>!Number.isFinite(x)))) throw Error("cosine alignment");
  const mean=v=>v.reduce((s,x)=>s+x,0)/v.length;
  const summary={terms:rows.length,seed:34210,budget:40};
  for(const [j,arm] of arms.entries()) {
    const d=scores.map(r=>r[j]-r[0]),rng=mulberry32(34212);
    const draws=Array.from({length:10000},()=>mean(d.map(()=>d[Math.floor(rng()*d.length)]))).sort((a,b)=>a-b);
    summary[arm]={mean_cosine:mean(scores.map(r=>r[j])),difference_from_48:mean(d),ci95:[draws[249],draws[9749]]};
  }
  fs.writeFileSync(path.join(out,"decoder-chart-scores.json"),JSON.stringify({summary,
    rows:rows.map((r,i)=>({term:r.term,cosines:Object.fromEntries(arms.map((k,j)=>[k,scores[i][j]]))}))},null,2)+"\n");
}
if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const [work,out]=process.argv.slice(2), rows=aligned(work,out),scores=[];
  const {CLOUDFLARE_ACCOUNT_ID:id,CLOUDFLARE_API_TOKEN:token}=process.env;
  if(!id||!token)throw Error("Workers AI credentials required");
  for(let i=0;i<rows.length;i+=16) {
    const vectors=[];
    for(const k of ["gold",...arms]){
      const batch=rows.slice(i,i+16);
      const res=await fetch("https://api.cloudflare.com/client/v4/accounts/"+id+"/ai/run/"+MODEL,
        {method:"POST",headers:{authorization:"Bearer "+token,"content-type":"application/json"},
         body:JSON.stringify({text:batch.map(r=>r[k])})});
      if(!res.ok)throw Error("Workers AI HTTP "+res.status);
      const env=await res.json(),data=env.result?.data;
      if(!env.success||data?.length!==batch.length||data.some(v=>v.length!==1024))throw Error("invalid embedding response");
      vectors.push(data);
    }
    scores.push(...similarities(vectors));
  }
  finish(out,rows,scores);
}
