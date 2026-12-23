// Q37. A field is [signed one-based Importance ID, Level bit or -1].
import {range,dot,solve,field} from './retain-fit.mjs'

export function distance(h,row) {
  let im=0,lv=0,iso=0,m=0,d=0
  for (const [id,l] of h) {
    const j=field(id), a=row.bits[j]!==+(id>0), b=l!==row.level[j]
    im+=a
    lv+=b
    iso+=a||b
    if (l>=0&&row.level[j]>=0) {m++; d+=a||b}
  }
  return {im,lv,iso,m,d}
}
// Unasked is a separate symbol. Suppressed Level has its own missing code.
export function kernels(h,row) {
  const {im,lv,iso,m,d}=distance(h,row),hidden=76-h.length
  return [Math.exp(-(2*im+lv+3*hidden)/76),Math.exp(-3*(iso+hidden)/76),
    Math.exp(-3*(im+hidden)/76),m,d,im]
}
export function degrees(n,d,q=4) {
  const u=q-1,s=u*n-q*d
  return [n?s/(n*u):0,n>=2?(s*s-u*u*(n-d)-d)/(n*(n-1)*u*u):0]
}
export function vectorFit(K,labels,C,axis) {
  // B=P+vv^T. Eigenvalues on centered outputs are 1 and 2.
  const mean=axis.reduce((s,x)=>s+x,0)/C
  const delta=axis.map(t=>t-mean),norm=Math.sqrt(dot(delta,delta))
  const v=delta.map(t=>norm?t/norm:0)
  const ridge=lambda=>K.map((r,i)=>r.map((x,j)=>x+lambda*(i===j)))
  const A=solve(ridge(.1),labels.map(y=>range(C).map(c=>+(y===c)-1/C)))
  const D=solve(ridge(.05),labels.map(y=>[v[y]]))
  return A.map((r,i)=>{
    const adjust=D[i][0]-dot(r,v)
    return r.map((x,c)=>x+adjust*v[c])
  })
}
export function history(row) {
  return row.bits.map((b,j)=>[(j+1)*(b?1:-1),row.level[j]])
}
const symbol=(bit,l)=>2*bit+l
function counts(rows,labels,C,binary) {
  const q=binary?2:4
  const table=range(76).map(()=>range(C+1).map(()=>Array(q).fill(1)))
  rows.forEach((r,i)=>r.bits.forEach((b,j)=>{
    if (binary||r.level[j]>=0) {
      const x=binary?b:symbol(b,r.level[j])
      table[j][labels[i]][x]++
      table[j][C][x]++
    }
  }))
  return table.map(t=>t.map(row=>{
    const n=row.reduce((a,b)=>a+b)
    return row.map(x=>x/n)
  }))
}
export function cells(table,h,c,rival,binary) {
  const out=[0,0,0,0]
  for (const [id,l] of h) {
    if (l<0&&!binary) continue
    const t=table[field(id)], x=binary?+(id>0):symbol(+(id>0),l)
    const supports=k=>+(t[k][x]>t.at(-1)[x])
    out[2*supports(c)+supports(rival)]++
  }
  return out
}

export function build(rows,classes) {
  const C=classes.length, labels=rows.map(r=>classes.indexOf(r.label))
  const size=range(C).map(c=>labels.filter(k=>k===c).length)
  if (size.includes(0)||labels.includes(-1)) throw Error('missing class')
  const axis=range(C).map(c=>rows.reduce((s,r,i)=>s+(labels[i]===c?r.bits.reduce((a,b)=>a+b):0),0)/size[c])
  const gram=rows.map(row=>{
    const h=history(row)
    return rows.map(other=>kernels(h,other))
  })
  const W=range(3).map(k=>vectorFit(gram.map(r=>r.map(x=>x[k])),labels,C,axis))
  const tables=[false,true].map(b=>counts(rows,labels,C,b))
  return (p,h)=>{
    const lead=range(C).sort((a,b)=>p[b]-p[a])
    const sums=range(C).map(()=>Array(7).fill(0))
    for (let i=0;i<rows.length;i++) {
      const k=kernels(h,rows[i]),c=labels[i]
      for (let a=0;a<C;a++)
        for (let t=0;t<3;t++) sums[a][t]+=k[t]*W[t][i][a]
      const scores=[...degrees(k[3],k[4]),...degrees(h.length,k[5],2)]
      scores.forEach((x,j)=>sums[c][3+j]+=x/size[c])
    }
    return sums.map((v,c)=>{
      const rival=lead[0]===c?lead[1]:lead[0]
      const four=cells(tables[0],h,c,rival,false),two=cells(tables[1],h,c,rival,true)
      const scale=Math.sqrt(h.length||1)
      return {four:[...four.map(x=>x/scale),10*v[3],10*v[4]],two:[...two.map(x=>x/scale),10*v[5],10*v[6]],
        anisotropic:10*v[0],hamming:10*v[1],binary:10*v[2]}
    })
  }
}
