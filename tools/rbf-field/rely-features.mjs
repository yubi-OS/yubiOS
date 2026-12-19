// Q36b. The evidence function has no vector, posterior, earlier votes or identifiers.
import {field,prob} from './retain-fit.mjs'

const log=Math.log
const ratio=(r,id,a,b)=>log(prob(r[b],id))-log(prob(r[a],id))
const simple=['size','marginal','positive','negative','rareA','rareB','surpriseA','surpriseB']
const extra=['pairedAdjustment','blocksForB','blocksForA','twoSources','weakestDeletion',
  'strongestDeletion','withoutNewest','newestEffect','reversal','hasMate']
const context=['readerNow','readerBefore','pairMass','frequency','titlePrior','ridge',
  'nearest','group','role','task']
export const columns={
  simple,evidence:[...simple,...extra],context,combined:[...simple,...extra,...context]
}

// Returns log likelihood of the observed blocks under b minus that under a.
// Marginalize the missing member of any block when an answer is withheld.
export function blocks({rates,mate,conditional},h,a,b) {
  const found=new Map(), values=[]
  for (const id of h) {
    const j=field(id), k=mate[j]
    if (found.has(j)||!rates[j]) throw Error('expected fresh field')
    const sibling=found.get(k)
    if (sibling) values[sibling.index]+=ratio(conditional[k][+sibling.bit],id,a,b)
    else values.push(ratio(rates[j],id,a,b))
    found.set(j,{bit:id>0,index:sibling?.index??values.length-1})
  }
  return values
}
const sum=v=>v.reduce((s,x)=>s+x,0)
export function evidence(model,h,a,b) {
  if (a===b||!h.length) throw Error('switch needs two groups and an answer')
  const raw=h.map(id=>ratio(model.rates[field(id)],id,a,b))
  const r=blocks(model,h,a,b), d=sum(r), n=Math.sqrt(h.length)
  const observed=c=>h.map(id=>prob(model.rates[field(id)][c],id))
  const rare=c=>observed(c).filter(p=>p<=.15).length/n
  const surprise=c=>-sum(observed(c).map(log))/h.length
  const deleted=sum(blocks(model,h.slice(0,-1),a,b))
  const changes=r.map(x=>d-x)
  const signPart=(v,s)=>sum(v.map(x=>Math.max(0,s*x)))/n
  return [n,sum(raw)/n,signPart(raw,1),signPart(raw,-1),rare(a),rare(b),surprise(a),surprise(b),
    (d-sum(raw))/n,r.filter(x=>x>.1).length/n,r.filter(x=>x<-.1).length/n,
    +(r.filter(x=>x>.1).length>=2)- +(r.filter(x=>x<-.1).length>=2),
    Math.min(...changes)/n,Math.max(...changes)/n,deleted/n,d-deleted,
    +(d*deleted<0),+(h.length!==r.length)]
}
export function inputs(item,h,a,b,previous,current,visits) {
  const e=evidence(item.model,h,a,b)
  const diff=v=>v[b].map((x,i)=>x-v[a][i])
  const margin=q=>log(q[b])-log(q[a])
  const ctx=[margin(current),margin(previous),current[a]+current[b],
    sum(visits.map(c=>+(c===b)- +(c===a)))/visits.length,
    ...diff(item.base).slice(0,3),...diff(item.hints)]
  return {simple:e.slice(0,simple.length),evidence:e,context:ctx,combined:[...e,...ctx]}
}
