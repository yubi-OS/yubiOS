// Q33 reference-side training. The held-out title is a vector, with no code or profile.
import {start,observe,decide} from './adaptive.mjs'
import {range,random,dot,bank,field,fitSoftmax,design,softmax,features} from './retain-fit.mjs'

function unit(v) {
  if (v.length!==1024||!v.every(Number.isFinite)) throw Error('expected a CLS vector')
  const n=Math.sqrt(dot(v,v))
  if (!(n>0 && Number.isFinite(n))) throw Error('invalid norm')
  return Float64Array.from(v,x=>x/n)
}

// Regularize pooled within-class covariance toward the global diagonal.
function scatter(ref,model) {
  const J=range(model.rates.length), C=model.classes
  const mean=J.map(j=>ref.reduce((s,r)=>s+r.bits[j],0)/ref.length)
  const diag=mean.map(x=>Math.max(.04,x*(1-x)))
  const centered=ref.map(r=>J.map(j=>r.bits[j]-model.rates[j][C.indexOf(r.label)]))
  const cov=J.map(j=>J.map(k=>.65*centered.reduce((s,r)=>s+r[j]*r[k],0)/ref.length+
    (j===k?.35*diag[j]:0)))
  return {cov,mean}
}

export function reader(ref,views,model) {
  const base=bank(ref,model)
  model=base.model
  const stats=scatter(ref,model)
  const center=new Float64Array(1024)
  for (const r of ref) unit(r.vector).forEach((v,j)=>center[j]+=v/ref.length)
  const vectors=views.map(view=>view.map(unit))
  function title(vector,prior) {
    const item=base.title(vector,prior)
    const x=unit(vector).map((t,j)=>t-center[j])
    const hints=model.classes.map((_,c)=>vectors.map(view=>20*dot(x,view[c])))
    return {...item,hints,stats}
  }
  return {title,model}
}

// Cholesky whitening of just the verified fields. No imputation from future bits.
export function discriminant(item,h) {
  const {model,stats:{cov,mean}}=item
  const cols=h.map(field), C=model.classes.length
  const L=[], whitened=[], score=Array(C).fill(0)
  for (const [i,j] of cols.entries()) {
    const row=[]
    for (let k=0;k<=i;k++) {
      let x=cov[j][cols[k]]
      for (let t=0;t<k;t++) x-=row[t]*(k===i?row[t]:L[k][t])
      row.push(k===i?Math.sqrt(x):x/L[k][k])
    }
    L.push(row)
    const v=model.rates[j].map(a=>a-mean[j])
    v.push(+(h[i]>0)-mean[j])
    for (let k=0;k<i;k++)
      for (let c=0;c<=C;c++) v[c]-=row[k]*whitened[k][c]
    for (let c=0;c<=C;c++) v[c]/=row[i]
    whitened.push(v)
    for (let c=0;c<C;c++) score[c]+=v[c]*(v[C]-.5*v[c])
  }
  return score
}

function inputs(item,h) {
  const d=discriminant(item,h)
  return design(item,h).map((x,c)=>[...x,d[c],...item.hints[c]])
}
export function estimate(item,h,coef,rotate=false) {
  const x=inputs(item,h)
  return softmax(x.map((r,c)=>{
    if (rotate) r.splice(features.length+1,3,...item.hints[(c+1)%x.length])
    return dot(coef,r)
  }))
}

export function train(ref,views,{keepSingletons=false}={}) {
  const groups=new Map(),counts=new Map(),examples=[],folds=[],rng=random(3301)
  for (const f of [...new Set(ref.map(r=>r.family))].sort()) {
    const c=f.slice(0,2),n=counts.get(c)??0
    groups.set(f,n%4)
    counts.set(c,n+1)
  }
  // Nested Q36 folds can leave one family in a major. Keep it as reference only.
  if (keepSingletons) for (const f of groups.keys()) if (counts.get(f.slice(0,2))===1) groups.set(f,-1)
  for (const f of range(4)) {
    const rows=ref.filter(r=>groups.get(r.family)!==f)
    const inner=ref.filter(r=>groups.get(r.family)===f)
    const {model,title}=reader(rows,views)
    if (model.classes.length!==22) throw Error('missing major group')
    folds.push([rows.length,inner.length])
    for (const r of inner) {
      const item=title(r.vector), y=model.classes.indexOf(r.label)
      const add=h=>examples.push({x:inputs(item,h),y})
      add([])
      for (const greedy of [true,false]) {
        const h=[]
        let s=start(model,item.p)
        for (let i=1;i<=76;i++) {
          let j=greedy&&i<=22?decide(s,23-i,0,'one').j:null
          if (j===null) do {j=Math.floor(rng()*76)} while (!s.rates[j])
          const bit=!!r.bits[j]
          h.push((j+1)*(bit?1:-1))
          s=observe(s,j,bit)
          if ([1,2,4,8,16,22,40].includes(i)||(i===76&&greedy)) add(h)
        }
      }
    }
  }
  return {folds,n:examples.length,features:[...features,'whitened','group','role','task'],
    plain:fitSoftmax(examples.map(({x,y})=>({x:x.map(r=>r.slice(0,-3)),y}))),
    full:fitSoftmax(examples)}
}
