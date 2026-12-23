import assert from 'node:assert/strict'
import {range,dot} from './retain-fit.mjs'
import {cells,kernels,degrees,vectorFit,history,build} from './four-kernel.mjs'

const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-8,[a,b].join(' vs '))
const words=range(64).map(i=>[i%4,(i>>2)%4,i>>4])
const r=Math.exp(-.7),D=(x,y)=>x.filter((v,i)=>v!==y[i]).length
for (const x of words) {
  const n=D(x,words[0])
  const [k1,k2]=degrees(3,n)
  const chars=x.map(v=>v===0?1:-1/3)
  near(k1,(chars[0]+chars[1]+chars[2])/3)
  near(k2,(chars[0]*chars[1]+chars[1]*chars[2]+chars[2]*chars[0])/3)
  for (let k=0;k<=3;k++) {
    const f=y=>y.slice(0,k).reduce((s,v)=>s*(v===0?3:-1),1)
    const v=words.reduce((s,y)=>s+r**D(x,y)*f(y),0)
    near(v,(1+3*r)**(3-k)*(1-r)**k*f(x))
  }
}
const K=[[1,.3,.2],[.3,1,.4],[.2,.4,1]],axis=[-1,0,1]
const W=vectorFit(K,[0,1,2],3,axis)
for (let i=0;i<3;i++) {
  near(W[i].reduce((s,x)=>s+x),0)
  for (let c=0;c<3;c++) {
    const kw=dot(K[i],W.map(v=>v[c]))
    near(kw+.1*(W[i][c]-.25*dot(W[i],axis)*axis[c]),+(i===c)-1/3)
  }
}
const tab=range(4).map(i=>[[i&2?1:0],[i&1?1:0],[.5]])
assert.deepEqual(cells(tab,[-1,-2,-3,-4].map(id=>[id,0]),0,1,false),[1,1,1,1])
assert.deepEqual(cells(tab,[[-1,-1],[-2,-2]],0,1,false),[0,0,0,0])
const rows=range(4).map(i=>({bits:range(76).map(()=>i>>1),level:range(76).map(()=>i&1),label:i>>1}))
const f=build(rows,[0,1]),h=history(rows[0])
const all=f([.6,.4],h)
near(all[0].anisotropic+all[1].anisotropic,0)
near(kernels(h,rows[0])[0],1)
near(kernels(h,rows[1])[0],Math.exp(-1))
near(kernels(h,rows[2])[0],Math.exp(-2))
near(kernels(h,rows[2])[1],kernels(h,rows[1])[1])
const changed=f([.6,.4],history(rows[1]))
assert.deepEqual(changed[0].two,all[0].two)
near(changed[0].binary,all[0].binary)
assert.deepEqual(f([.6,.4],h.slice(0,1)),f([.6,.4],[[-1,0]]))
console.log('Q37 H(3,4) eigenvalues, Krawtchouk, centered coupled solve, cell and masking tests passed')
