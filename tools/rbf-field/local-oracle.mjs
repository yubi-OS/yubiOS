// In-process Q7 measurement. The repository handler only needs a body reader.
import fs from "node:fs";
import path from "node:path";
import {createHash} from "node:crypto";
import {handleOracleRequest} from "../spectral-standard/jev-spectral.js";
import {standardize,measure} from "../edge-standard/jev-edge-standard.js";
import * as tasteMath from "../edge-standard/jev-taste-math.js";
import {walkCentroidMode} from "../spectral-standard/jev-spectral-centroid.js";

const [source,output]=process.argv.slice(2);
if(!source||!output)throw Error("usage: local-oracle.mjs IMAGE_FOLDER OUTPUT.json");
const digest=bytes=>createHash("sha256").update(bytes).digest("hex");
const inputs=JSON.parse(fs.readFileSync(path.join(source,"inputs.json")));
const walkers=64,seed=42;
const runs=[];
for(const input of inputs.images){
  const gray=fs.readFileSync(path.join(source,input.file));
  if(gray.length!==input.width*input.height||digest(gray)!==input.sha256)throw Error("oracle raster mismatch");
  const payload={gray_b64:gray.toString("base64"),width:input.width,height:input.height,walkers,seed};
  const response=await handleOracleRequest({text:async()=>JSON.stringify(payload)},{
    edgeStandardize:standardize,edgeMeasure:measure,tasteMath,canonicalJson:JSON.stringify,sha256hex:digest,
    recordRun:async()=>({run_id:"local-"+input.sha256}),
  });
  const {status,body}=response;
  if(status===200){
    runs.push({file:input.file,sha256:input.sha256,status,verdict:body.einstein.verdict,
               traced_components:body.edge_standard.meta.n_components_traced,
               walk_graph_components:body.spectral.n_components,measurement:body});
  }else if(status===422&&body.code==="INSUFFICIENT"){
    const {grid,meta}=standardize(gray,input.width,input.height);
    const walk=walkCentroidMode(grid,{walkers,seed});
    runs.push({file:input.file,sha256:input.sha256,status,verdict:"insufficient",
               traced_components:meta.n_components_traced,walk_centroid_count:walk.centroids.length,measurement:body,edge:{...measure(grid),meta}});
  }else throw Error("local oracle failed: "+JSON.stringify(response));
}
fs.writeFileSync(output,JSON.stringify({implementation:"tools/spectral-standard/jev-spectral.js#handleOracleRequest",
  mode:"local grayscale",bank_sha256:inputs.bank_sha256,walkers,seed,runs},null,2)+"\n");
