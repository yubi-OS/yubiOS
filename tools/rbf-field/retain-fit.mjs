// Q32. All labels used here belong to reference families.
import {fit, start, observe, decide} from './adaptive.mjs'

export const range = n=>Array.from({length:n},(_,i)=>i)
export const features = ['native','ridge','nearest','size','skills','activities','pair',
  'skillsDamped','activitiesDamped']
export const dot = (x,y)=>x.reduce((s,v,k)=>s+v*y[k],0)
export const softmax = v=>{
  const top = Math.max(...v), x = v.map(t=>Math.exp(t-top)), z = x.reduce((s,t)=>s+t,0)
  return x.map(t=>t/z)
}
export function random(seed) {
  return ()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296)
}

// Positive definite system with one or several right sides.
export function solve(A,B) {
  for (let i=0;i<A.length;i++) {
    const d = A[i][i]
    if (!(d>0)) throw Error('singular system')
    for (let k=i;k<A.length;k++) A[i][k]/=d
    for (let k=0;k<B[i].length;k++) B[i][k]/=d
    for (let j=0;j<A.length;j++) if (j!==i) {
      const r = A[j][i]
      for (let k=i;k<A.length;k++) A[j][k]-=r*A[i][k]
      for (let k=0;k<B[j].length;k++) B[j][k]-=r*B[i][k]
    }
  }
  return B
}
function unit(x) {
  const n = Math.sqrt(dot(x,x))
  if (x.length!==1024 || !Number.isFinite(n) || n===0) throw Error('invalid CLS')
  return Float64Array.from(x,t=>t/n)
}

export function bank(rows,model=fit(rows)) {
  const X = rows.map(r=>unit(r.vector)), C = model.classes
  const y = rows.map(r=>C.indexOf(r.label)), counts = C.map((_,c)=>y.filter(a=>a===c).length)
  const K = X.map((x,i)=>X.map((z,j)=>dot(x,z)+.1*(i===j)))
  const B = solve(K,y.map(a=>C.map((_,c)=>+(a===c))))
  function title(vector,p=model.prior(vector)) {
    const v = unit(vector), sims = X.map(x=>dot(x,v))
    const ridge = C.map(()=>0), best = C.map(()=>-Infinity)
    for (let i=0;i<X.length;i++) {
      best[y[i]]=Math.max(best[y[i]],sims[i])
      for (let c=0;c<C.length;c++) ridge[c]+=sims[i]*B[i][c]
    }
    const base = C.map((_,c)=>[Math.log(p[c]),10*ridge[c],20*best[c],Math.log(counts[c])])
    return {model,p,base}
  }
  return {title,model}
}

export const field = id=>Math.abs(id)-1
export const prob = (x,id)=>id>0?x:1-x
export function design(item,h) {
  const {model,base} = item
  const bits = new Map(h.map(id=>[field(id),id]))
  const shrink = 1/(1+.15*Math.max(0,h.length-1))
  return base.map((v,c)=>{
    let skill=0, activity=0, pair=0
    for (const id of h) {
      const j = field(id), k = model.mate[j]
      const r = Math.log(prob(model.rates[j][c],id))
      if (j<35) skill+=r
      else activity+=r
      if (k<j && bits.has(k))
        pair+=Math.log(prob(model.conditional[k][+(bits.get(k)>0)][c],id))-r
    }
    return [...v,skill,activity,pair,skill*shrink,activity*shrink]
  })
}
export function belief(item,h,coef) {
  return softmax(design(item,h).map(row=>dot(row,coef)))
}

export function fitSoftmax(examples) {
  const idx=range(examples[0].x[0].length), penalty=5
  let w=idx.map(()=>0)
  const objective = w=>{
    let value=penalty*dot(w,w)/2
    for (const {x,y} of examples) {
      const z=x.map(r=>dot(w,r)), a=Math.max(...z)
      value+=a-z[y]+Math.log(z.reduce((s,v)=>s+Math.exp(v-a),0))
    }
    return value
  }
  for (let iter=0;iter<40;iter++) {
    const g=w.map(t=>penalty*t)
    const H=idx.map(i=>idx.map(j=>i===j?penalty:0))
    for (const {x,y} of examples) {
      const p=softmax(x.map(r=>dot(w,r)))
      const mu=idx.map(i=>x.reduce((s,r,c)=>s+p[c]*r[i],0))
      for (let i=0;i<w.length;i++) {
        g[i]+=mu[i]-x[y][i]
        for (let c=0;c<x.length;c++) {
          const a=p[c]*(x[c][i]-mu[i])
          for (let j=0;j<w.length;j++) H[i][j]+=a*(x[c][j]-mu[j])
        }
      }
    }
    const step=solve(H,g.map(t=>[t])).map(t=>t[0])
    if (Math.max(...step.map(Math.abs))<1e-7) return w.map(t=>+t.toFixed(7))
    let scale=1
    const old=objective(w)
    while (objective(w.map((t,i)=>t-scale*step[i]))>old+1e-9) {
      scale/=2
      if (scale<1e-9) throw Error('line search')
    }
    w=w.map((t,i)=>t-scale*step[i])
  }
  throw Error('nonconvergence')
}

export function train(rows) {
  const examples=[],rand=random(3201), folds=[], families=new Map(), count=new Map()
  for (const f of [...new Set(rows.map(r=>r.family))].sort()) {
    const c=f.slice(0,2), n=count.get(c)??0
    families.set(f,n%4)
    count.set(c,n+1)
  }
  for (const fold of range(4)) {
    const ref=rows.filter(r=>families.get(r.family)!==fold)
    const test=rows.filter(r=>families.get(r.family)===fold)
    const {model,title}=bank(ref)
    if (model.classes.length!==22) throw Error('missing class')
    folds.push([ref.length,test.length])
    for (const r of test) {
      const item=title(r.vector), y=model.classes.indexOf(r.label)
      const add=h=>examples.push({x:design(item,h),y})
      add([])
      for (const greedy of [true,false]) {
        let state=start(model,item.p)
        const h=[]
        for (let t=1;t<=22;t++) {
          let j=greedy?decide(state,23-t,0,'one').j:null
          if (j===null) do { j=Math.floor(rand()*76) } while (!state.rates[j])
          const z=!!r.bits[j]
          h.push((j+1)*(z?1:-1))
          state=observe(state,j,z)
          if ([1,2,4,8,16,22].includes(t)) add(h)
        }
      }
    }
  }
  return {features,folds,n:examples.length,coef:fitSoftmax(examples)}
}
