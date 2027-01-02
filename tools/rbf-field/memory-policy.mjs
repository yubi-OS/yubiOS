// Q36. Input is a title plus an ordered stream of verified fields.
import {winner} from './adaptive.mjs'
import {base} from './contrast-fit.mjs'
import {dot,softmax,field,features,fitSoftmax} from './retain-fit.mjs'
import {state} from './retain.mjs'
import {choose,offer} from './allocate-policy.mjs'

const current=[...features,'whitened','group','role','task']
const history=['titleLog','peakLog','meanLog','recentLog','frequency','lastWinner',
  'everChosen','witnessSize','witnessMargin']
const names=[...current,...history]
const log=x=>Math.log(Math.max(1e-12,x))

// Memory includes the empty vote. Each candidate keeps its shortest known
// witness, including any that the current bounded Q33 menu no longer finds.
export function tracker(item,coef) {
  const h=[], visits=[], logs=[], archive=new Map(), seen=new Set()
  let r,X
  function update() {
    X=base(item,h)
    const q=softmax(X.map(x=>dot(x,coef)))
    r=choose(item,h,q,r?.map.values()??[])
    for (const [c,w] of r.map)
      if (!archive.has(c)||archive.get(c).length>w.length) archive.set(c,w)
    seen.add(r.a)
    visits.push(r.a)
    logs.push(q.map(log))
  }
  function options(broad=false) {
    const ids=[r.a,...[...(broad?archive.keys():seen)].filter(c=>c!==r.a)]
    const x=ids.map(c=>{
      const v=logs.map(z=>z[c]), n=v.length, w=archive.get(c)
      const p=state(item,w).p
      if (winner(p)!==c) throw Error('invalid witness')
      const rival=Math.max(...p.filter((_,k)=>k!==c))
      const recent=v.slice(-3)
      return [...X[c],v[0],Math.max(...v),v.reduce((s,t)=>s+t,0)/n,
        recent.reduce((s,t)=>s+t,0)/recent.length,visits.filter(t=>t===c).length/n,
        +(visits.at(-2)===c),+seen.has(c),w.length/Math.sqrt(n),log(p[c])-log(rival)]
    })
    return {ids,x,w:ids.map(c=>archive.get(c)),logQ:ids.map(c=>logs.at(-1)[c])}
  }
  update()
  return {
    get q35(){return [r.a,r.keep]},
    get question(){return h.length<22?offer(item,r).j:null},
    options,
    reveal(id) {
      if (h.length>=22||!Number.isInteger(id)||!id||!r.all.rates[field(id)]) throw Error('expected fresh signed field')
      h.push(id)
      update()
    }
  }
}

export function rank(menu,w) {
  const scores=menu.x.map((v,i)=>(dot(w,v)+menu.logQ[i])/2)
  if (!scores.every(Number.isFinite)) throw Error('nonfinite logit')
  const k=winner(scores)
  return [menu.ids[k],menu.w[k]]
}
export function decisions(t,fit) {
  const narrow=t.options(),wide=t.options(true)
  const k=winner(narrow.x.map(v=>v[names.indexOf('frequency')]))
  return {main:rank(narrow,fit.main),without:rank(narrow,fit.without),broad:rank(wide,fit.broad),
    frequent:[narrow.ids[k],narrow.w[k]]}
}

export function train(folds,views,nested,reader) {
  const narrow=[],broad=[],counts=[]
  for (const [i,{bank,queries}] of folds.entries()) {
    const {model,title}=reader(bank,views)
    const families=new Set(bank.map(r=>r.family))
    if (queries.some(r=>families.has(r.family))) throw Error('overlapping families')
    const add=(dest,menu,c)=>{
      const y=menu.ids.indexOf(c)
      if (menu.ids.length>1&&y>=0) dest.push({x:menu.x,y})
    }
    for (const r of queries) {
      const t=tracker(title(r.vector),nested[i].full),c=model.classes.indexOf(r.label)
      if (c<0) throw Error('missing group')
      for (let j=0;j<10;j++) {
        const k=t.question
        t.reveal((k+1)*(r.bits[k]?1:-1))
        add(narrow,t.options(),c)
        add(broad,t.options(true),c)
      }
    }
    counts.push([bank.length,queries.length,narrow.length,broad.length])
  }
  const reduced=fitSoftmax(narrow.map(({x,y})=>({x:x.map(v=>v.slice(0,current.length)),y})))
  return {names,counts,main:fitSoftmax(narrow),without:[...reduced,...history.map(()=>0)],broad:fitSoftmax(broad)}
}
