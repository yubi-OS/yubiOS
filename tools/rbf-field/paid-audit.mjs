// Post-lock audit shared by Q32 and Q33. Never imported by a decision reader.
import {winner,start,observe} from './adaptive.mjs'
import {field,prob} from './retain-fit.mjs'

// Each future field contributes either nothing, a marginal likelihood,
// or a likelihood conditional on its purchased mate. Bound every rival
// separately. Relaxing joint feasibility can only loosen this upper bound.
export function witness(item,h,y) {
  const {model:m,p}=item
  const bounds=[p.map(()=>0)]
  for (const id of h.slice().reverse()) {
    const j=field(id), k=m.mate[j], mate=h.find(t=>field(t)===k)
    const options=[m.rates[j]]
    if (mate) options.push(m.conditional[k][+(mate>0)])
    bounds.unshift(bounds[0].map((v,c)=>v+Math.max(0,...options.map(r=>
      Math.log(prob(r[y],id)/prob(r[c],id))))))
  }
  function search(s,i,path) {
    if (winner(s.p)===y) return path
    if (i===h.length || s.p.some((x,c)=>Math.log(s.p[y]/x)+bounds[i][c]<-1e-9)) return null
    const id=h[i]
    return search(s,i+1,path)??search(observe(s,field(id),id>0),i+1,[...path,id])
  }
  return search(start(m,p),0,[])
}

