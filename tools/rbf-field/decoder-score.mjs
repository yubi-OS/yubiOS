export const WRITER = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";
export function writerInput(outline, maxTokens=90) {
  if (!Number.isSafeInteger(maxTokens) || maxTokens < 1) throw Error("writer token budget must be a positive integer");
  return {temperature:0,max_tokens:maxTokens,messages:[
    {role:"system",content:"Write one short dictionary definition based only on the ordered keyword groups. The words are noisy predictions. Use coherent meanings and avoid unsupported specifics. Return only the definition."},
    {role:"user",content:JSON.stringify({opening:outline[0],middle:outline[1],closing:outline[2]})}
  ]};
}

export function scoreDecoder(rows, embeddings, referenceTexts) {
  const tokens=s=>(s.toLowerCase().match(/[a-z0-9]+/g)||[]);
  const df=new Map();
  for(const s of referenceTexts) for(const w of new Set(tokens(s))) df.set(w,1+(df.get(w)||0));
  function cosine(a,b) {
    let dot=0,aa=0,bb=0;
    for(let i=0;i<a.length;i++){dot+=a[i]*b[i];aa+=a[i]*a[i];bb+=b[i]*b[i];}
    return dot/Math.sqrt(aa*bb);
  }
  function lexical(source,pred) {
    const a=tokens(source),b=tokens(pred), counts=new Map();
    for(const w of a)counts.set(w,(counts.get(w)||0)+1);
    let hits=0;
    for(const w of b)if(counts.get(w)>0){hits++;counts.set(w,counts.get(w)-1);}
    const row=Array(b.length+1).fill(0);
    for(const w of a){let prev=0;for(let j=1;j<=b.length;j++){
      const old=row[j]; row[j]=w===b[j-1]?prev+1:Math.max(old,row[j-1]); prev=old;
    }}
    const recall=(keys)=>keys.length?keys.filter(w=>b.includes(w)).length/keys.length:null;
    const rare=[...new Set(a.filter(w=>w.length>3&&(df.get(w)||0)<=4))];
    const identifiers=[...new Set((source.match(/\b[A-Za-z]*[a-z][A-Z][A-Za-z]*\b|\b[A-Z]{2,}\b/g)||[]).map(w=>w.toLowerCase()))];
    return {tokenF1:2*hits/(a.length+b.length),orderF1:2*row[b.length]/(a.length+b.length),
      rareRecall:recall(rare),identifierRecall:recall(identifiers),lengthError:Math.abs(a.length-b.length),
      exact:Number(source===pred)};
  }
  const trainingStrings=new Set(referenceTexts.map(t=>tokens(t).join(" ")));
  const metrics={};
  for(const mode of ["direct","compressed","realized"])for(const shift of [0,1]){
    const scores=rows.map((r,i)=>{
      const j=(i+shift)%rows.length;
      return {...lexical(r.gold,rows[j][mode]),trainingCopy:Number(trainingStrings.has(tokens(rows[j][mode]).join(" "))),cosine:cosine(embeddings.gold[i],embeddings[mode][j])};
    });
    metrics[mode+(shift?"_shuffled":"")]=Object.fromEntries(Object.keys(scores[0]).map(k=>{
      const v=scores.map(s=>s[k]).filter(Number.isFinite);
      return [k,{n:v.length,mean:v.length?v.reduce((a,b)=>a+b,0)/v.length:null}];
    }));
  }
  return metrics;
}

// Join the frozen Q9 catalogue only after text generation and scoring.
export function attachReadout(predictions, patterns) {
  const byTerm = new Map();
  for (const pattern of patterns) {
    for (const member of pattern.field) {
      if (byTerm.has(member.term)) throw Error("duplicate Q9 field term: " + member.term);
      byTerm.set(member.term, {
        source_path: member.source_path,
        lensed_coarse: pattern.coarse,
        lensed_fine: pattern.fine,
        reference_voted_family: pattern.label,
      });
    }
  }
  return predictions.map(prediction => {
    const readout = byTerm.get(prediction.term);
    if (!readout) throw Error("missing Q9 field term: " + prediction.term);
    return {...prediction, q9_readout: readout};
  });
}
