import {tracker} from './memory-policy.mjs'
import {reader,estimate} from './allocate-fit.mjs'
import {columns,inputs} from './rely-features.mjs'
import {range,dot,softmax} from './retain-fit.mjs'

export function examples(folds,views,nested) {
  const data=[],counts=[]
  for (const [i,{bank,queries}] of folds.entries()) {
    const families=new Set(bank.map(r=>r.family))
    if (queries.some(r=>families.has(r.family))) throw Error('overlap')
    const {title,model}=reader(bank,views),coef=nested[i].full
    const events=[],outcomes=[0,0,0]
    let titles=0
    for (const r of queries) {
      const item=title(r.vector),t=tracker(item,coef),h=[],visits=[t.q35[0]],local=[]
      const y=model.classes.indexOf(r.label)
      if (y<0) throw Error('missing class')
      let previous=estimate(item,h,coef)
      for (let j=0;j<10;j++) {
        const k=t.question, id=(k+1)*(r.bits[k]?1:-1)
        h.push(id)
        t.reveal(id)
        const current=estimate(item,h,coef),a=visits.at(-1),b=t.q35[0]
        if (a!==b) {
          const outcome=y===b?0:y===a?1:2
          outcomes[outcome]++
          local.push({x:inputs(item,h,a,b,previous,current,visits),y:outcome})
        }
        visits.push(b)
        previous=current
      }
      if (local.length) titles++
      for (const row of local) events.push({...row,weight:1/local.length})
    }
    counts.push({bank:bank.length,queries:queries.length,titles,events:events.length,outcomes})
    data.push(...events)
    console.log('reference fold',i,events.length)
  }
  return {counts,data}
}
const standardized=(x,mu,sd)=>[1,...x.map((v,j)=>(v-mu[j])/sd[j])]
export function predict(fit,x) {
  const z=standardized(x,fit.mu,fit.sd)
  if (z.length!==fit.w[0].length||!z.every(Number.isFinite)) throw Error('invalid features')
  return softmax(fit.w.map(row=>dot(row,z)))
}

// Three-class ridge logistic likelihood. A fixed Lipschitz bound follows
// from the categorical covariance operator norm being at most 1/2.
export function fitOne(rows) {
  const p=rows[0].x.length, J=range(p), K=[0,1,2],ridge=2
  const total=rows.reduce((s,r)=>s+r.weight,0)
  const avg=f=>rows.reduce((s,r)=>s+f(r.x)*r.weight,0)/total
  const mu=J.map(j=>avg(x=>x[j]))
  const sd=J.map(j=>Math.max(.1,Math.sqrt(avg(x=>(x[j]-mu[j])**2))))
  const data=rows.map(({x,y,weight})=>({z:standardized(x,mu,sd),y,weight}))
  const L=ridge+data.reduce((s,r)=>s+.5*r.weight*dot(r.z,r.z),0)
  const beta=(Math.sqrt(L)-Math.sqrt(ridge))/(Math.sqrt(L)+Math.sqrt(ridge))
  let w=K.map(()=>Array(p+1).fill(0)),v=w
  for (let it=0;it<3000;it++) {
    const grad=v.map(r=>r.map(x=>ridge*x))
    for (const {z,y,weight} of data) {
      const prob=softmax(v.map(r=>dot(r,z)))
      for (const k of K) {
        const d=weight*(prob[k]- +(k===y))
        for (let j=0;j<=p;j++) grad[k][j]+=d*z[j]
      }
    }
    if (Math.max(...grad.flat().map(Math.abs))<1e-7)
      return {mu:mu.map(round),sd:sd.map(round),w:v.map(r=>r.map(round))}
    const next=v.map((r,k)=>r.map((x,j)=>x-grad[k][j]/L))
    v=next.map((r,k)=>r.map((x,j)=>x+beta*(x-w[k][j])))
    w=next
  }
  throw Error('nonconvergence')
}
const round=x=>+x.toFixed(9)
export function train(folds,views,nested) {
  const {counts,data}=examples(folds,views,nested)
  const fits={}
  for (const name of Object.keys(columns))
    fits[name]=fitOne(data.map(({x,y,weight})=>({x:x[name],y,weight})))
  return {counts,columns,fits}
}
