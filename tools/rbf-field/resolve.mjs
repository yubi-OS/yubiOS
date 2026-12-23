// Inspect the published pattern lists or recover attributed source text by ID.
import fs from "node:fs";
import { schemaTreeBank, sha256 } from "./sources.mjs";

const [file, term] = process.argv.slice(2);
const report = JSON.parse(fs.readFileSync(file,"utf8")).readout;
const {names,paths,charts,field,reference} = report;
const known = new Set(reference);
const lookup = {};
for (const [chart,data] of Object.entries(charts)) {
  const cells = new Map();
  for (const [pattern,g] of Object.entries(data.patterns)) {
    for (const i of [...g.reference,...g.field]) {
      if (cells.has(i)) throw Error("duplicate pattern membership");
      cells.set(i,{pattern,label:g.label});
    }
  }
  if (cells.size !== names.length) throw Error("incomplete inventory");
  lookup[chart]=cells;
}
if (term==="--patterns") {
  for (const [key,g] of Object.entries(charts.lensed.patterns)) {
    const [coarse,fine]=key.split("/").map(Number);
    console.log(JSON.stringify({coarse:names[coarse],fine:names[fine],label:g.label,
      reference_votes:g.votes,reference:g.reference.map(i=>names[i]),
      field:g.field.map(i=>({term:names[i],source_path:paths[i],native_pattern:lookup.native.get(i).pattern}))}));
  }
} else if (!term) {
  const families = {};
  const transitions = {};
  field.forEach(i=>{
    const pre=lookup.native.get(i), post=lookup.lensed.get(i), truth=paths[i][1];
    const f=families[truth] ||= {field:0,nativeCorrect:0,lensedCorrect:0,gained:[],lost:[]};
    f.field++;
    f.nativeCorrect+=Number(pre.label===truth);
    f.lensedCorrect+=Number(post.label===truth);
    if (pre.label!==truth && post.label===truth) f.gained.push(names[i]);
    if (pre.label===truth && post.label!==truth) f.lost.push(names[i]);
    const targets=transitions[pre.pattern] ||= {};
    (targets[post.pattern] ||= []).push(names[i]);
  });
  console.log(JSON.stringify({families,field_pattern_crosswalk:transitions},null,2));
} else {
  const i=names.indexOf(term), j=field.indexOf(i);
  if (j<0 && term!=="--verify-sources") throw Error("select a held-out term from the report");
  const bank=await schemaTreeBank(async url=>{
    const r=await fetch(url); if(!r.ok) throw Error("source fetch failed: "+r.status); return r.text();
  });
  async function source(k) {
    const row=bank.names.indexOf(names[k]);
    if(row<0 || await sha256(bank.texts[row])!==report.text_sha256[k] ||
      JSON.stringify(bank.paths[row])!==JSON.stringify(paths[k])) throw Error("source identity mismatch");
    return {term:names[k],path:paths[k],definition:bank.texts[row]};
  }
  if (term==="--verify-sources") {
    for(let k=0;k<names.length;k++) await source(k);
    console.log("Verified",names.length,"source IDs, cleaned definition hashes and paths.");
    process.exit(0);
  }
  const [exact,approx]=charts.lensed.neighbors[j];
  if(!known.has(exact)||!known.has(approx)) throw Error("neighbour outside reference bank");
  console.log(JSON.stringify({source_by_id:await source(i),lensed_pattern:lookup.lensed.get(i),
    exact_chart_neighbor:await source(exact),profile_neighbor:await source(approx)},null,2));
}
