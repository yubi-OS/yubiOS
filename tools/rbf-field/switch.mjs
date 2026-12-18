// Q31. A readout, independent of the acquisition state and evaluation labels.
import {fit,winner} from './adaptive.mjs'
import {forecast} from './fusion.mjs'

const dot = (x,y) => x.reduce((s,t,i)=>s+t*y[i],0)
const unit = x => {
  const n = Math.sqrt(dot(x,x))
  if (!(n>0 && Number.isFinite(n))) throw Error('invalid direction')
  return Float64Array.from(x,t=>t/n)
}
export function dilation(x,p,s) {
  if (!(s>0 && Number.isFinite(s))) throw Error('invalid scale')
  const h = dot(x,p)
  // Cancel the chart denominator. The continuous extension fixes -p.
  const a = 1+h, b = s*s*(1-h)
  return x.map((t,i)=>(2*s*(t-h*p[i])+(a-b)*p[i])/(a+b))
}

export function powered(rows) {
  const norm = v=>unit(Float64Array.from(v,Math.fround))
  const bank = rows.map(r=>norm(r.vector))
  const pole = unit(bank.reduce((z,x)=>z.map((v,i)=>v+x[i]),new Float64Array(1024)))
  const rms2 = bank.reduce((z,x)=>{
    const t = dot(x,pole)
    return z+(1-t)/(1+t)
  },0)/bank.length
  const scale = 1/Math.sqrt(rms2)
  const map = x=>dilation(x,pole,scale)
  const kernel = fit(rows.map((r,i)=>({...r,vector:map(bank[i])})))
  return {scale,prior:v=>kernel.prior(map(norm(v)))}
}

const groups = {
  M:['oldMargin','newMargin'],
  D:['forecastRms','contrastGap'],
  A:['snapshotAngle','stepAngle','pairArc'],
  S:['run','churn','leadBalance','titleOdds'],
  L:['lensShift']
}
export const names = Object.values(groups).flat()
export const specs = {margin:'M',full:'MDAS',noD:'MAS',noA:'MDS',noS:'MDA',lens:'MDASL'}
export const arms = ['raw','half',...Object.keys(specs),'direct']
const odds = (p,a,b)=>Math.log(p[a])-Math.log(p[b])
const angle = (p,q)=>Math.acos(Math.min(1,p.reduce((s,x,i)=>s+Math.sqrt(x*q[i]),0)))
const bearing = (p,a,b)=>Math.atan2(Math.sqrt(p[b]),Math.sqrt(p[a]))

export function event(u,s,j,bit,v,history,lensed) {
  const a = winner(u), b = winner(v)
  if (a===b) return null
  const r = s.rates[j], t = forecast({...s,mode:'profile'},j)
  const rms = Math.sqrt(s.p.reduce((z,x,i)=>z+x*(Math.asin(Math.sqrt(r[i]))-
    Math.asin(Math.sqrt(t[i])))**2,0))
  const contrast = q=>Math.log(bit?q[b]:1-q[b])-Math.log(bit?q[a]:1-q[a])
  const leaders = history.map(winner)
  let run = 0
  for (let k=leaders.length-1;k>=0 && leaders[k]===a;k--) run++
  const churn = leaders.filter((c,k)=>k && leaders[k-1]!==c).length
  const balance = leaders.reduce((z,c)=>z+(c===b)-(c===a),0)/leaders.length
  const title = odds(history[0],b,a)
  const alpha = bearing(u,a,b), beta = bearing(v,a,b)
  const x = [odds(u,a,b),odds(v,b,a),rms,Math.abs(contrast(r)-contrast(t)),
    angle(u,v),angle(s.p,v),beta-alpha,Math.log1p(run),churn/leaders.length,balance,
    title,odds(lensed,b,a)-title]
  if (!x.every(Number.isFinite)) throw Error('invalid feature')
  return {a,b,x,alpha,beta}
}

const sigmoid = x=>1/(1+Math.exp(-x))
const transform = (m,x)=>[1,...m.idx.map((k,i)=>(x[k]-m.mean[i])/m.sd[i])]
export const weight = (m,e)=>sigmoid(dot(m.coef,transform(m,e.x)))
export const accept = (e,w)=>e.alpha+w*(e.beta-e.alpha)>Math.PI/4+1e-14

// Positive definite logistic Hessian. Solve by elimination.
function solve(H,g) {
  for (let i=0;i<g.length;i++) {
    const d = H[i][i]
    if (!(d>0)) throw Error('singular fit')
    for (let k=i;k<g.length;k++) H[i][k]/=d
    g[i]/=d
    for (let j=0;j<g.length;j++) if (j!==i) {
      const r = H[j][i]
      g[j]-=r*g[i]
      for (let k=i;k<g.length;k++) H[j][k]-=r*H[i][k]
    }
  }
  return g
}
export function train(examples,spec) {
  const idx = [...spec].flatMap(k=>groups[k].map(n=>names.indexOf(n)))
  const avg = f=>examples.reduce((s,e)=>s+f(e.x),0)/examples.length
  const mean = idx.map(k=>avg(x=>x[k]))
  const sd = idx.map((k,i)=>Math.sqrt(avg(x=>(x[k]-mean[i])**2))||1)
  const m = {idx,mean,sd,coef:Array(idx.length+1).fill(0)}
  const X = examples.map(e=>transform(m,e.x))
  for (let step=0;step<30;step++) {
    const g = m.coef.map((v,i)=>i?5*v:0)
    const H = g.map((_,i)=>g.map((_,k)=>i && i===k ? 5 : 0))
    X.forEach((x,j)=>{
      const p = sigmoid(dot(x,m.coef))
      x.forEach((v,i)=>{
        g[i]+=(p-examples[j].y)*v
        x.forEach((u,k)=>H[i][k]+=p*(1-p)*v*u)
      })
    })
    if (Math.max(...g.map(Math.abs))<1e-8) return m
    const delta = solve(H,g)
    m.coef = m.coef.map((t,i)=>t-delta[i])
  }
  throw Error('fit did not converge')
}

export function gate(models,prior,lensed) {
  const kept = Object.fromEntries(arms.map(k=>[k,prior]))
  const history = [prior]
  return (s,j,bit,v)=>{
    const decisions = {}, cache = new Map()
    for (const k of arms) {
      const u = kept[k]
      if (!cache.has(u)) cache.set(u,event(u,s,j,bit,v,history,lensed))
      const e = cache.get(u)
      const w = !e || k==='raw' ? 1 : k==='half' ? .5 : weight(models[k==='direct'?'full':k],e)
      const take = !e || k==='raw' || (k==='direct'? w>.5 : accept(e,w))
      if (take) kept[k] = v
      decisions[k] = {leader:winner(kept[k]),conflict:!!e,take,w}
    }
    history.push(v)
    return decisions
  }
}
