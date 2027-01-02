// Only disclosed histories enter. The buyer and Q35 proposal stream are frozen.
import {tracker} from './memory-policy.mjs'
import {estimate} from './allocate-fit.mjs'
import {inputs} from './rely-features.mjs'
import {predict} from './rely-fit.mjs'

export const accept=p=>p[0]>p[1]
export function gate(incumbent,proposal,p) {
  if (incumbent[0]===proposal[0]) return incumbent
  return accept(p)?proposal:incumbent
}
const round=p=>p.map(x=>+x.toFixed(9))
export function session(item,coef,fits) {
  const t=tracker(item,coef),h=[],visits=[t.q35[0]],names=Object.keys(fits)
  let previous=estimate(item,h,coef)
  const held=Object.fromEntries(names.map(k=>[k,t.q35]))
  return id=>{
    t.reveal(id)
    h.push(id)
    const proposal=t.q35, b=proposal[0], last=visits.at(-1)
    const current=estimate(item,h,coef),cache=new Map()
    function compare(a,k) {
      if (!cache.has(a)) cache.set(a,inputs(item,h,a,b,previous,current,visits))
      return predict(fits[k],cache.get(a)[k])
    }
    const fixed={},rolling={}
    for (const k of names) {
      if (b!==last) {
        const p=compare(last,k)
        fixed[k]=[...round(p),+accept(p)]
      }
      const a=held[k][0], p=a===b?null:compare(a,k)
      held[k]=gate(held[k],proposal,p)
      rolling[k]=[...held[k],p?round(p):null]
    }
    visits.push(b)
    previous=current
    return {proposal,fixed,rolling}
  }
}
