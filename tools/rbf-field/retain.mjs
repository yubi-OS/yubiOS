// Q32 policy. No repository, evaluation labels or answer table in this module.
import {start,observe,winner} from './adaptive.mjs'
import {belief,field,prob,range} from './retain-fit.mjs'

export function state(item,h) {
  let s=start(item.model,item.p)
  for (const id of h) {
    if (!Number.isInteger(id) || !id) throw Error('invalid answer')
    s=observe(s,field(id),id>0)
  }
  return s
}
export const vote=(item,h)=>winner(state(item,h).p)

// Keep one shortest witness per attainable class, including the empty vote.
// Histories beyond ten use a bounded menu. A previous witness remains legal.
export function candidates(item,h,prior=[]) {
  const map=new Map(), offered=new Set()
  const record=sub=>{
    const key=sub.join(',')
    if (offered.has(key)) return
    offered.add(key)
    const a=vote(item,sub)
    if (!map.has(a)||map.get(a).length>sub.length) map.set(a,sub)
  }
  const extend=(sub,i)=>{
    record(sub)
    if (h.length>10 && sub.length>=3) return
    for (;i<h.length;i++) extend([...sub,h[i]],i+1)
  }
  extend([],0)
  if (h.length>10) {
    for (let i=4;i<=h.length;i++) record(h.slice(0,i))
    for (let i=0;i<h.length;i++) record(h.filter((_,k)=>k!==i))
    for (const sub of prior) {
      record(sub)
      record([...sub,h.at(-1)])
    }
  }
  return map
}

export function read(item,h,coef,prior=[]) {
  const votes=candidates(item,h,prior)
  const q=belief(item,h,coef), q0=belief(item,[],coef)
  const best=(w,m)=>[...m.keys()].reduce((a,b)=>w[b]>w[a]?b:a)
  const a=best(q,votes)
  const prefixes=new Map()
  for (let i=0;i<=h.length;i++) prefixes.set(vote(item,h.slice(0,i)),i)
  return {votes,q,a,keep:votes.get(a),all:vote(item,h),prefix:best(q,prefixes),title:best(q0,votes)}
}

const entropy=x=>x<=0||x>=1?0:-x*Math.log(x)-(1-x)*Math.log(1-x)
export function plan(item,h,r,left=22-h.length,pairs=true) {
  if (!Number.isInteger(left)||left<0||left>22-h.length) throw Error('budget')
  if (!left) return null
  const {model}=item, {q,a}=r
  const raw=state(item,h), kept=state(item,r.keep)
  const bases=[start(model,item.p)]
  if (h.length) bases.push(raw)
  if (r.keep.length && r.keep.length<h.length) bases.push(kept)
  const fields=range(model.rates.length).filter(j=>raw.rates[j])
  // Each branch can choose an old vote, or extend the empty, full or kept vote.
  function value(mass,j,z,k=-1,b=false) {
    let best=0
    for (const c of r.votes.keys()) best=Math.max(best,mass[c])
    for (const s of bases) {
      let t=observe(s,j,z)
      if (k>=0) t=observe(t,k,b)
      best=Math.max(best,mass[winner(t.p)])
    }
    return best
  }
  const single=fields.map(j=>{
    const rates=raw.rates[j], yes=q.map((t,c)=>t*rates[c]), no=q.map((t,c)=>t-yes[c])
    const mi=entropy(yes.reduce((s,t)=>s+t,0))-q.reduce((s,t,c)=>s+t*entropy(rates[c]),0)
    return {j,mi,gain:value(yes,j,true)+value(no,j,false)-q[a],yes,no}
  })
  single.sort((x,y)=>y.mi-x.mi||x.j-y.j)
  let best={j:single[0].j,k:null,gain:0,mi:single[0].mi}
  for (const {j,mi,gain} of single)
    if (gain>best.gain+1e-12) best={j,k:null,gain,mi}
  if (pairs && left>1) {
    const menu=single.slice(0,8)
    for (const [i,u] of menu.entries()) for (const v of menu.slice(i+1)) {
      const j=u.j,k=v.j
      let ev=0
      for (const z of [false,true]) {
        const mass=z?u.yes:u.no
        const cond=model.mate[j]===k?model.conditional[j][+z]:raw.rates[k]
        const yes=mass.map((t,c)=>t*cond[c])
        ev+=value(yes,j,z,k,true)+value(mass.map((t,c)=>t-yes[c]),j,z,k,false)
      }
      const gain=(ev-q[a])/2
      if (gain>best.gain+1e-12) best={j,k,gain,mi:u.mi}
    }
  }
  return best
}

export function session(item,coef,pairs=true) {
  let h=[],r=read(item,h,coef)
  let offer=plan(item,h,r,22,pairs)
  return {
    get offer(){return offer},
    get result(){return r},
    get history(){return h.slice()},
    ask(bit,remaining=Infinity) {
      if (typeof bit!=='boolean'||!offer) throw Error('fresh verified answer required')
      h=[...h,(offer.j+1)*(bit?1:-1)]
      r=read(item,h,coef,r.votes.values())
      offer=plan(item,h,r,Math.min(remaining,22-h.length),pairs)
      return r
    },
    one(){return plan(item,h,r,1,false)}
  }
}

// Maximize estimated gain per bit across titles. Use information only at zero gain.
export function run(items,coef,answer,budget,pairs=true) {
  if (!Number.isInteger(budget)||budget<0||budget>items.length*22) throw Error('budget')
  const queue=items.map(t=>session(t,coef,pairs)), trace=[]
  for (let step=0;step<budget;step++) {
    let best=null,i=-1
    for (const [idx,s] of queue.entries()) {
      let o=s.offer
      if (o?.k!=null && step===budget-1) o=s.one()
      if (o && (!best || o.gain>best.gain+1e-12 ||
        (Math.abs(o.gain-best.gain)<=1e-12 && o.mi>best.mi+1e-12))) {
        best=o
        i=idx
      }
    }
    const s=queue[i],bit=answer(i,best.j)
    // A truncated last action requires no successor state.
    const id=(best.j+1)*(bit?1:-1)
    const r=best===s.offer?s.ask(bit):read(items[i],[...s.history,id],coef,s.result.votes.values())
    trace.push([i,id,best.k===null?0:best.k+1,r.a,r.keep,r.all,r.prefix,r.title])
  }
  return trace
}
