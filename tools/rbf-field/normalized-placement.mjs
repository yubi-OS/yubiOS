// Q6 follow-up. Reuse the primary-parent permutations and known-depth placement.
import fs from "node:fs";
import path from "node:path";
import {createHash} from "node:crypto";
import {unit} from "./core.mjs";
import {placementScorers,levelPlacement,greedyPaths} from "./placement.mjs";

const [bank,output]=process.argv.slice(2);
if(!bank||!output) throw Error("usage: normalized-placement.mjs BANK OUT.json");
const data=new URL("../../papers/data/rbf-field/",import.meta.url);
const json=name=>JSON.parse(fs.readFileSync(new URL(name,data)));
const receipt=json("width/archive-receipts.json").arms.ambient;
const hash=bytes=>createHash("sha256").update(bytes).digest("hex");
const bytes=fs.readFileSync(path.join(bank,"vectors.f32"));
const rowBytes=fs.readFileSync(path.join(bank,"rows.json"));
if(hash(bytes)!==receipt.bank_sha256||hash(rowBytes)!==receipt.rows_sha256) throw Error("expected Q13 bank");
const rows=JSON.parse(rowBytes);
const {paths,names,text_sha256}=json("live-schema-readout.json").readout;
if(rows.length!==names.length||rows.some((r,i)=>r.term!==names[i]||hash(r.text)!==text_sha256[i]))
  throw Error("Q9 identity mismatch");
const select=split=>rows.flatMap((r,i)=>r.split===split?[i]:[]);
const ref=select("reference"),field=select("field");
const x=rows.map((_,i)=>unit(Array.from({length:1024},(_,j)=>bytes.readFloatLE(4*(i*1024+j)))));
const fit=placementScorers(x,ref);
const scorers={"centroid cosine":fit.scorers["centroid cosine"]};
for(const name of ["rbf x4","lensed rbf x4"]){
  const mean=fit.scorers[name],kernel=fit.kernels[name],norms=new WeakMap();
  scorers[name]=mean;
  scorers[name+" normalized"]=(q,members)=>{
    if(!norms.has(members)){
      let total=0;
      for(const i of members) for(const j of members) total+=kernel[i][j];
      norms.set(members,Math.sqrt(total)/members.length);
    }
    return mean(q,members)/norms.get(members);
  };
}
const descent=greedyPaths(scorers,paths,ref,field);
const paired={};
for(const [name,predicted] of Object.entries(descent.predicted)){
  const counts={both_correct:0,centroid_only:0,candidate_only:0,both_wrong:0};
  descent.items.forEach((q,i)=>{
    const truth=paths[q].slice(1,-1).join(">");
    const a=descent.predicted["centroid cosine"][i]===truth;
    const b=predicted[i]===truth;
    counts[a?(b?"both_correct":"centroid_only"):(b?"candidate_only":"both_wrong")]++;
  });
  paired[name]=counts;
}
const result={bank_sha256:receipt.bank_sha256,seed:34215,draws:199,
  levels:[1,2,3,4].map(L=>levelPlacement(scorers,paths,ref,field,L,199,34215+L)),
  known_depth:descent.summary,paired_vs_centroid:paired};
fs.writeFileSync(output,JSON.stringify(result,null,2)+"\n");
