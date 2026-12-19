// Q34. This module has no access to the evaluation ledger or outcome table.
import {reader,discriminant} from './allocate-fit.mjs'
import {features,range,dot,design,field,prob,fitSoftmax,random} from './retain-fit.mjs'
import {start,observe,decide} from './adaptive.mjs'

const attributes=['bestChild','childJoint','rare','optional','distinct']
const geometry=['pole','walsh2','angle']
const names=[...features,'whitened','group','role','task',...attributes,...geometry]
const unit=v=>{const n=Math.sqrt(dot(v,v)); return Float64Array.from(v,t=>t/n)}
const sum=a=>a.reduce((s,x)=>s+x,0)
const odds=p=>Math.log(p/(1-p))
const child=r=>r.family.slice(0,5)
function center(rows) {
  const mu=new Float64Array(1024)
  for (const r of rows) unit(r.vector).forEach((t,j)=>mu[j]+=t)
  return unit(mu)
}
export function profiles(ref,views,fixed) {
  const {model,title}=reader(ref,views,fixed)
  const J=range(model.rates.length), C=model.classes
  const total=J.map(j=>sum(ref.map(r=>r.bits[j])))
  const groups=C.map((major,c)=>{
    const rows=ref.filter(r=>r.label===major), n=rows.length
    const count=J.map(j=>sum(rows.map(r=>r.bits[j])))
    const rates=J.map(j=>model.rates[j][c])
    const kind=J.map(j=>n<5?0:count[j]>=.9*n?1:count[j]<=.1*n?-1:0)
    const lift=J.map(j=>odds(rates[j])-odds((total[j]-count[j]+1)/(ref.length-n+2)))
    const children=[...new Set(rows.map(child))].sort().map(code=>{
      const sub=rows.filter(r=>child(r)===code)
      return {code,n:sub.length,mu:center(sub),
        rates:J.map(j=>(sum(sub.map(r=>r.bits[j]))+4*rates[j])/(sub.length+4))}
    })
    return {major,n,mu:center(rows),rows,rates,children,kind,lift}
  })
  const dist=groups.map(g=>groups.map(b=>Math.sqrt(Math.max(0,2-2*dot(g.mu,b.mu)))))
  const catalog=groups.map(({major,n,children,kind,lift},c)=>{
    const fields=k=>J.filter(j=>kind[j]===k).map(j=>j+1)
    return {major,n,children:children.map(({code,n})=>[code,n]),
      high:fields(1),optional:fields(0),low:fields(-1),
      defining:J.slice().sort((a,b)=>Math.abs(lift[b])-Math.abs(lift[a])).slice(0,6)
        .map(j=>[j+1,+lift[j].toFixed(5)]),
      rivals:range(C.length).filter(k=>k!==c).sort((a,b)=>dist[c][a]-dist[c][b]).slice(0,3).map(k=>C[k])}
  })
  function query(v,p) {
    const item=title(v,p), x=unit(v)
    return {...item,groups,dist,cos:groups.map(g=>dot(x,g.mu)),
      sub:groups.map(g=>g.children.map(b=>20*dot(x,b.mu)))}
  }
  return {query,catalog,model}
}

export function base(item,h) {
  const d=discriminant(item,h)
  return design(item,h).map((v,c)=>[...v,d[c],...item.hints[c]])
}
export function walsh(rows,h) {
  const k=h.length
  if (k<2) return 0
  let s=0
  for (const r of rows) {
    let a=0
    for (const id of h) a+=r.bits[field(id)]===+(id>0)?1:-1
    s+=a*a-k
  }
  return s/(k*(k-1)*rows.length)
}
export function contrast(item,h,X=base(item,h)) {
  const cache=[], scale=Math.sqrt(h.length||1)
  function extra(c) {
    if (cache[c]) return cache[c]
    const g=item.groups[c], sub=item.sub[c]
    let rare=0, optional=0
    for (const id of h) {
      const j=field(id)
      if (g.kind[j]===-Math.sign(id)) rare++
      if (!g.kind[j]) optional+=Math.log(prob(g.rates[j],id))
    }
    const z=g.children.map((b,i)=>{
      let ll=0
      for (const id of h) ll+=Math.log(prob(b.rates[field(id)],id))
      return sub[i]+ll/scale
    })
    const m=Math.max(...z), joint=m+Math.log(sum(z.map(v=>Math.exp(v-m)))/z.length)
    return cache[c]=[Math.max(...sub),joint,rare/scale,optional/scale,
      20*item.cos[c],walsh(g.rows,h)]
  }
  return (a,b)=>{
    if (a===b) throw Error('expected distinct classes')
    const va=extra(a), vb=extra(b), diff=va.map((x,j)=>x-vb[j])
    let distinct=0
    for (const id of h) {
      const r=item.model.rates[field(id)]
      if (Math.abs(r[a]-r[b])>=.25) distinct+=Math.log(prob(r[a],id))-Math.log(prob(r[b],id))
    }
    const sine=(item.cos[a]-item.cos[b])/Math.max(1e-12,item.dist[a][b])
    const angle=Math.asin(Math.max(-1,Math.min(1,sine)))
    return [...X[a].map((x,j)=>x-X[b][j]),...diff.slice(0,4),distinct/scale,...diff.slice(4),angle]
  }
}

// Project three signed comparisons onto centered utilities, then mix with Q33.
export function project(trio,pair,w) {
  const s=[0,0,0]
  for (const [i,j] of [[0,1],[0,2],[1,2]]) {
    const d=dot(pair(trio[i],trio[j]),w)/3
    s[i]+=d
    s[j]-=d
  }
  return s
}
export const blend=(q,s)=>s.map((v,i)=>(v+q[i]-sum(q)/3)/2)
export function train(ref,views) {
  const folds=[], fold=new Map(), count=new Map(), examples=[], rng=random(3401)
  for (const f of [...new Set(ref.map(r=>r.family))].sort()) {
    const c=f.slice(0,2), i=count.get(c)??0
    fold.set(f,i%4)
    count.set(c,i+1)
  }
  for (const f of range(4)) {
    const rows=ref.filter(r=>fold.get(r.family)!==f)
    const {query,model}=profiles(rows,views)
    if (model.classes.length!==22) throw Error('missing major')
    folds.push([rows.length,ref.length-rows.length])
    for (const r of ref) if (fold.get(r.family)===f) {
      const item=query(r.vector), y=model.classes.indexOf(r.label)
      const add=h=>{
        const X=base(item,h), pair=contrast(item,h,X)
        // Fixed rival miner. No fitted outer reader coefficients in the inner folds.
        const z=X.map(v=>.25*v[0]+.4*v[1]+.7*(v[11]+v[12])+.4*(v[7]+v[8]))
        const rivals=range(z.length).filter(c=>c!==y).sort((a,b)=>z[b]-z[a]).slice(0,3)
        for (const c of rivals) examples.push(pair(y,c))
      }
      const h=[]
      add(h)
      let state=start(model,item.p)
      for (let i=1;i<=10;i++) {
        let j=decide(state,23-i,0,'one').j
        if (j===null) do {j=Math.floor(rng()*76)} while (!state.rates[j])
        const bit=!!r.bits[j]
        h.push((j+1)*(bit?1:-1))
        state=observe(state,j,bit)
        if ([2,5,10].includes(i)) add(h)
      }
      add(r.bits.map((bit,j)=>(j+1)*(bit?1:-1)))
    }
  }
  const fit=drop=>{
    const keep=names.map(t=>!drop.includes(t))
    const zero=names.map(()=>0)
    return fitSoftmax(examples.map(v=>({x:[v.map((a,j)=>keep[j]?a:0),zero],y:0})))
  }
  return {folds,n:examples.length,names,full:fit([]),noProfile:fit(attributes),noGeometry:fit(geometry)}
}
