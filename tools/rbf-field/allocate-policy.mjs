// No filesystem, answer table, occupational codes or gold outcomes.
import {start,observe,winner} from './adaptive.mjs'
import {field,range,prob} from './retain-fit.mjs'
import {state,vote,candidates} from './retain.mjs'
import {estimate} from './allocate-fit.mjs'

const deficit=(p,t)=>Math.log(Math.max(...p)/p[t])
const info=x=>x>0&&x<1?-x*Math.log(x)-(1-x)*Math.log(1-x):0
// Negative log probability is a smooth surrogate for the largest rival gap.
// Two greedy walks give legal, possibly different, seeds for a challenger.
export function approach(item,h,t) {
  let best={s:start(item.model,item.p),path:[],d:deficit(item.p,t)}
  for (const smooth of [true,false]) {
    let s=start(item.model,item.p), path=[]
    while (path.length<h.length && best.d>0) {
      let step=null,top=smooth?-Math.log(s.p[t]):deficit(s.p,t)
      for (const id of h) if (s.rates[field(id)]) {
        const u=observe(s,field(id),id>0)
        const d=deficit(u.p,t),score=smooth?-Math.log(u.p[t]):d
        if (d<best.d-1e-12) best={s:u,path:[...path,id],d}
        if (score<top-1e-12) { step={u,id};top=score }
      }
      if (!step) break
      s=step.u
      path.push(step.id)
    }
  }
  return best
}

export function choose(item,h,q,previous=[]) {
  const all=state(item,h)
  const map=h.length<=22?candidates(item,h,previous):new Map([[winner(item.p),[]]])
  if (!map.has(winner(all.p))) map.set(winner(all.p),h)
  const order=range(q.length).sort((a,b)=>q[b]-q[a])
  const near=[]
  for (const t of order) {
    if (map.has(t)) {
      if (h.length>22||near.length>=3) break
      continue
    }
    const z=approach(item,h,t)
    if (winner(z.s.p)===t) {
      const w=h.filter(id=>z.path.includes(id))
      if (vote(item,w)===t) map.set(t,w)
    } else if (z.d>0 && near.length<3) near.push({t,...z})
    if (h.length<=22 && near.length===3) break
  }
  const a=order.find(t=>map.has(t))
  return {all,map,near,a,q,keep:map.get(a)}
}

// Immediate expected gain plus a bounded fraction of the still unrealized
// gain for a plausible class that needs more than the next field.
export function offer(item,r,directed=true,collect=null) {
  const {q,a,all,map,near}=r
  const bases=[start(item.model,item.p),all,state(item,r.keep)]
  let best=null
  for (const [j,rate] of all.rates.entries()) if (rate) {
    let gain=-q[a],extra=0,yes=0,noise=0
    for (let c=0;c<q.length;c++) {
      yes+=q[c]*rate[c]
      noise+=q[c]*info(rate[c])
    }
    for (const bit of [false,true]) {
      const mass=c=>q[c]*(bit?rate[c]:1-rate[c])
      let hi=mass(a)
      for (const c of map.keys()) hi=Math.max(hi,mass(c))
      for (const s of bases) hi=Math.max(hi,mass(winner(observe(s,j,bit).p)))
      let partial=0
      for (const {s,t,d} of near) {
        const next=observe(s,j,bit)
        if (winner(next.p)===t) hi=Math.max(hi,mass(t))
        else if (directed) {
          const progress=Math.max(0,1-deficit(next.p,t)/d)
          partial=Math.max(partial,progress*Math.max(0,mass(t)-hi))
        }
      }
      gain+=hi
      extra+=partial
    }
    const mi=info(yes)-noise, score=gain+.5*extra
    collect?.push({j,score,mi,gain,extra})
    if (!best||score>best.score+1e-12||Math.abs(score-best.score)<=1e-12&&mi>best.mi+1e-12)
      best={j,score,mi,gain,extra}
  }
  return best
}

export function session(item,coef,{directed=true,rotate=false}={}) {
  const h=[]
  let r=choose(item,h,estimate(item,h,coef,rotate))
  let next=offer(item,r,directed)
  return {
    get next(){return next},
    get result(){return r},
    get history(){return h.slice()},
    buy(bit) {
      if (!next||typeof bit!=='boolean') throw Error('fresh Boolean required')
      const id=(next.j+1)*(bit?1:-1)
      h.push(id)
      r=choose(item,h,estimate(item,h,coef,rotate),r.map.values())
      next=h.length<22?offer(item,r,directed):null
      return [id,r.a,r.keep]
    }
  }
}

export function run(items,coef,answer,budget=705,options={}) {
  if (!Number.isInteger(budget)||budget<0||budget>items.length*22) throw Error('invalid budget')
  const queue=items.map(item=>session(item,coef,options)),trace=[]
  while (trace.length<budget) {
    let target=-1, best=null
    for (const [i,s] of queue.entries()) {
      const o=s.next
      if (o&&(!best||o.score>best.score+1e-12||
        Math.abs(o.score-best.score)<=1e-12&&o.mi>best.mi+1e-12)) {target=i;best=o}
    }
    const bought=queue[target].buy(answer(target,best.j))
    trace.push([target,...bought,+(best.extra>1e-12),+(best.gain<=1e-12)])
  }
  return trace
}

export function allFields(items,coef,answer) {
  return items.map((item,i)=>{
    const h=range(item.model.rates.length).map(j=>{
      const z=answer(i,j)
      if (typeof z!=='boolean') throw Error('missing answer')
      return (j+1)*(z?1:-1)
    })
    const q=estimate(item,h,coef),r=choose(item,h,q)
    return [r.a,r.keep,winner(r.all.p),winner(q)]
  })
}
