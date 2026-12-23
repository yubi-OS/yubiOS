// Q38. Fit a rating map and scale using the current reference fold alone.
import {range,dot,field} from './retain-fit.mjs'
import {vectorFit} from './four-kernel.mjs'

export const arms=['fixed','continuous','quantile','lee','linear','joint4','adaptive']
const projections=[[1,1],[2,1],[1,2],[1,-1],[1,0],[0,1]]
const sum=v=>v.reduce((a,b)=>a+b,0)
const mean=v=>sum(v)/v.length
function stats(values) {
  if (!values.length) return [0,1]
  const m=mean(values)
  return [m,Math.max(1,Math.sqrt(mean(values.map(x=>(x-m)**2))))]
}
export function cuts(values,q) {
  const sorted=values.slice().sort((a,b)=>a-b)
  return range(q-1).map(i=>sorted[Math.ceil((i+1)*values.length/q)-1])
}
export const bin=(x,edges)=>edges.reduce((s,t)=>s+ +(x>t),0)
export const lee=(a,b)=>Math.min(Math.abs(a-b),4-Math.abs(a-b))
const project=(x,z,w)=>x*w[0]+z*w[1]

// For two titles the binary reference anchor on all other fields is the
// mean product of their signed IM bits, excluding the candidate field.
function pairs(rows) {
  const out=[]
  for (let i=0;i<rows.length;i++) for (let j=0;j<i;j++) {
    const a=rows[i],b=rows[j]
    if (a.family===b.family) continue
    let anchor=0
    for (let k=0;k<76;k++) anchor+=a.bits[k]===b.bits[k]?1:-1
    out.push({i,j,anchor,same:a.label===b.label})
  }
  return out
}
function learnField(rows,edges,k,audit) {
  const x=rows.map(r=>r.raw[k][0]),z=rows.map(r=>r.raw[k][1])
  const [mx,sx]=stats(x),[mz,sz]=stats(z.filter(t=>t>=0))
  const valid=range(x.length).filter(i=>z[i]>=0)
  if (!valid.length) throw Error('no reference Level')
  const n=edges.length, left=new Int32Array(n),right=new Int32Array(n)
  const sign=new Float64Array(n),same=new Uint8Array(n)
  let m=0,positive=0
  for (const {i,j,anchor,same:hit} of edges) if (z[i]>=0&&z[j]>=0) {
    left[m]=i;right[m]=j;same[m]=+hit;positive+=+hit
    sign[m++]=1+.5*(anchor-(rows[i].bits[k]===rows[j].bits[k]?1:-1))/75
  }
  if (!positive||positive===m) throw Error('missing pair type')
  let joint4,adaptive,quartile
  for (const w of projections) {
    const scores=x.map((v,i)=>project((v-mx)/sx,(z[i]-mz)/sz,w))
    for (const q of [2,4,8]) {
      const thresholds=cuts(valid.map(i=>scores[i]),q)
      const symbols=scores.map(v=>bin(v,thresholds))
      let pos=0,neg=0,squares=0
      for (let t=0;t<m;t++) {
        const contrast=symbols[left[t]]===symbols[right[t]]?1:-1/(q-1)
        if (audit) squares+=(sign[t]*contrast)**2
        if (same[t]) pos+=sign[t]*contrast
        else neg+=sign[t]*contrast
      }
      const score=pos/positive-neg/(m-positive)
      const rule={w,q,thresholds,score,used:new Set(valid.map(i=>symbols[i])).size}
      if (audit) {
        const variance=squares/m-((pos+neg)/m)**2
        audit(k,rule,score/Math.sqrt(Math.max(1e-12,variance)))
      }
      if (!adaptive||score>adaptive.score+1e-12) adaptive=rule
      if (q===4) {
        if (!quartile) quartile=rule
        if (!joint4||score>joint4.score+1e-12) joint4=rule
      }
    }
  }
  return {mx,sx,mz,sz,imCuts:cuts(x,4),quartile,joint4,adaptive}
}
export function learn(rows,audit) {
  const edges=pairs(rows)
  return range(76).map(k=>learnField(rows,edges,k,audit))
}
export function encode([im,lv],rule) {
  const x=(im-rule.mx)/rule.sx, z=lv<0?0:(lv-rule.mz)/rule.sz
  const code=r=>lv<0?bin(im,rule.imCuts):bin(project(x,z,r.w),r.thresholds)
  return {x,z,status:lv<0?lv:0,im:+(im>=300),lv:lv<0?lv:+(lv>=400),
    q:code(rule.quartile),joint4:code(rule.joint4),adaptive:code(rule.adaptive)}
}
export function distance(a,b,name) {
  if (name==='fixed') return 2*(a.im!==b.im)+(a.lv!==b.lv)
  if (name==='continuous') return (a.x-b.x)**2+(a.z-b.z)**2+ +(a.status!==b.status)
  if (a.status!==b.status) return name==='linear'?3:name==='lee'?2:1
  if (name==='lee') return lee(a.q,b.q)
  if (name==='linear') return Math.abs(a.q-b.q)
  if (name==='quantile') return +(a.q!==b.q)
  return +(a[name]!==b[name])
}
export function build(rows,classes,rules=learn(rows)) {
  const C=classes.length,y=rows.map(r=>classes.indexOf(r.label))
  const axis=classes.map(c=>mean(rows.filter(r=>r.label===c).map(r=>sum(r.bits))))
  const data=rows.map(r=>r.raw.map((pair,k)=>encode(pair,rules[k])))
  const N=rows.length,weights={},scale={}
  for (const name of arms) {
    const D=range(N).map(()=>new Float64Array(N))
    let total=0
    for (let i=0;i<N;i++) for (let j=0;j<i;j++) {
      let d=0
      for (let k=0;k<76;k++) d+=distance(data[i][k],data[j][k],name)
      total+=d
      D[i][j]=D[j][i]=d
    }
    const width=scale[name]=total*2/(N*(N-1))
    if (!(width>0)) throw Error('constant representation')
    const K=D.map(r=>Array.from(r,d=>Math.exp(-d/width)))
    weights[name]=vectorFit(K,y,C,axis)
  }
  // An unasked field contributes the same log penalty across representations.
  function query(h) {
    const input=h.map(([id,im,lv])=>{
      const j=field(id)
      if (!Number.isInteger(id)||!rules[j]||im<100||im>500||!Number.isFinite(im)||
        (id>0)!==(im>=300)||!Number.isFinite(lv)||lv>700||(lv<0&&lv!==-1&&lv!==-2))
        throw Error('invalid rating')
      return [j,encode([im,lv],rules[j])]
    })
    if (new Set(input.map(v=>v[0])).size!==h.length) throw Error('duplicate field')
    const out={}
    for (const name of arms) {
      const v=Array(C).fill(0)
      for (let i=0;i<N;i++) {
        let d=0
        for (const [j,t] of input) d+=distance(t,data[i][j],name)
        const k=10*Math.exp(-d/scale[name]-(76-h.length)/76)
        for (let c=0;c<C;c++) v[c]+=k*weights[name][i][c]
      }
      out[name]=v
    }
    return out
  }
  return {rules,scale,query}
}
