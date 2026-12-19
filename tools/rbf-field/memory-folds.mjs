import {range} from './retain-fit.mjs'
import {train} from './allocate-fit.mjs'

export function partition(ref) {
  const indices=new Map(),counts=new Map()
  for (const f of [...new Set(ref.map(r=>r.family))].sort()) {
    const c=f.slice(0,2),n=counts.get(c)??0
    indices.set(f,n%4)
    counts.set(c,n+1)
  }
  return range(4).map(k=>({
    bank:ref.filter(r=>indices.get(r.family)!==k),
    queries:ref.filter(r=>indices.get(r.family)===k)
  }))
}
export function nested(ref,views) {
  return partition(ref).map(({bank,queries},k)=>{
    const {full,folds}=train(bank,views,{keepSingletons:true})
    console.log('refit',k,bank.length,queries.length)
    return {full,folds}
  })
}
