// Q35. No outcome table, occupational identifiers, file I/O or future answers.
import {start,observe,winner} from './adaptive.mjs'
import {range,field,dot,prob,softmax} from './retain-fit.mjs'
import {state} from './retain.mjs'
import {choose,offer,approach} from './allocate-policy.mjs'
import {base,contrast,project,blend} from './contrast-fit.mjs'
import {probability} from './attain-fit.mjs'

const gap=(p,t)=>Math.log(Math.max(...p)/p[t])
const better=(x,y)=>!y||x.score>y.score+1e-12||Math.abs(x.score-y.score)<=1e-12&&x.mi>y.mi+1e-12
export function beliefs(item,h,fit,paired=true) {
  const X=base(item,h), logits=X.map(v=>dot(v,fit.q33)), q=softmax(logits)
  const trio=range(q.length).sort((a,b)=>q[b]-q[a]).slice(0,3)
  const mass=q.slice()
  if (paired) {
    const z=project(trio,contrast(item,h,X),fit.q34)
    const local=softmax(blend(trio.map(c=>logits[c]),z))
    const total=trio.reduce((s,c)=>s+q[c],0)
    trio.forEach((c,i)=>mass[c]=total*local[i])
  }
  return {q,trio,mass}
}

// Check an arbitrary proposed rival against all paid subsets. The future
// likelihood-ratio envelope permits each field to use its best mate context.
export function already(item,h,t) {
  const {model:m,p}=item
  const bounds=[p.map(()=>0)]
  for (let i=h.length-1;i>=0;i--) {
    const id=h[i], j=field(id), mate=h.slice(0,i).find(x=>field(x)===m.mate[j])
    const rates=[m.rates[j]]
    if (mate) rates.push(m.conditional[field(mate)][+(mate>0)])
    bounds.unshift(p.map((_,c)=>bounds[0][c]+Math.max(0,...rates.map(v=>
      Math.log(prob(v[t],id)/prob(v[c],id))))))
  }
  function visit(s,i) {
    if (winner(s.p)===t) return true
    if (i===h.length||s.p.some((v,c)=>Math.log(v/s.p[t])>bounds[i][c]+1e-9)) return false
    return visit(observe(s,field(h[i]),h[i]>0),i+1)||visit(s,i+1)
  }
  return visit(start(m,p),0)
}

// Prospective search is complete through six previous answers. On long
// histories re-use the directed path, empty, retained and all-answer votes.
export function seeds(item,h,r,t) {
  if (h.length<=6) {
    const states=[start(item.model,item.p)]
    for (const id of h) states.push(...states.map(s=>observe(s,field(id),id>0)))
    return states
  }
  const path=approach(item,h,t).path
  return [start(item.model,item.p),r.all,state(item,r.keep),state(item,h.filter(id=>path.includes(id)))]
}
export function branch(states,t,j,bit,before) {
  let closest=before
  for (const s of states) {
    const next=observe(s,j,bit)
    if (winner(next.p)===t) return [1,0]
    closest=Math.min(closest,gap(next.p,t))
  }
  return [0,before>0?Math.max(0,1-closest/before):0]
}

export function propose(item,h,r,trio,mass,weights,arm) {
  const choices=[]
  offer(item,r,true,choices)
  const features=item.context(h,r.all)
  const targets=trio.filter(t=>!r.map.has(t)&&(h.length<=10||!already(item,h,t))).map(t=>{
    const states=seeds(item,h,r,t)
    return {t,states,before:Math.min(...states.map(s=>gap(s.p,t)))}
  })
  let best=null
  for (const {j,score,mi} of choices) {
    let learned=0,native=0,partial=0
    const hits=[[],[]]
    for (const {t,states,before} of targets) {
      const predicted=probability(features(t,j),weights), rate=r.all.rates[j][t]
      for (const bit of [false,true]) {
        const [win,progress]=branch(states,t,j,bit,before)
        const a=mass[t]*(bit?predicted:1-predicted), b=mass[t]*(bit?rate:1-rate)
        if (win) hits[+bit].push(t)
        learned+=a*win
        native+=b*win
        partial+=(arm==='rates'?b:a)*progress
      }
    }
    const opportunity=(arm==='rates'?native:learned)+.25*partial
    const o={j,score:score+.25*opportunity,mi,learned,native,partial,hits}
    if (better(o,best)) best=o
  }
  return best
}

export function session(item,fit,arm='main') {
  if (!['main','rates','noPair'].includes(arm)) throw Error('unknown arm')
  const h=[]
  let r,next
  function replan() {
    const {q,trio,mass}=beliefs(item,h,fit,arm!=='noPair')
    r=choose(item,h,q,r?.map.values()??[])
    next=h.length<22?propose(item,h,r,trio,mass,fit.w,arm):null
  }
  replan()
  return {
    get next(){return next},
    buy(bit) {
      if (!next||typeof bit!=='boolean') throw Error('fresh Boolean required')
      const id=(next.j+1)*(bit?1:-1)
      h.push(id)
      replan()
      return [id,r.a,r.keep]
    }
  }
}
export function run(items,fit,answer,arm='main',budget=705) {
  if (!Number.isInteger(budget)||budget<0||budget>22*items.length) throw Error('invalid budget')
  const queue=items.map(item=>session(item,fit,arm)), trace=[]
  const round=x=>{if (!Number.isFinite(x)) throw Error('invalid forecast');return +x.toFixed(8)}
  while (trace.length<budget) {
    let best=null,target=-1
    for (const [i,s] of queue.entries()) if (s.next&&better(s.next,best)) {best=s.next;target=i}
    const forecast=[round(best.learned),round(best.native),round(best.partial),...best.hits]
    const bit=answer(target,best.j)
    trace.push([target,...queue[target].buy(bit),...forecast])
  }
  return trace
}
