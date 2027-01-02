import assert from 'node:assert/strict'
import {profiles,base,contrast,project,blend,walsh} from './contrast-fit.mjs'
import {estimate} from './allocate-fit.mjs'
import {dot,softmax} from './retain-fit.mjs'
import {panel} from './retain-data.mjs'
import {load} from './fusion-study.mjs'
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-10)
const rows=[{bits:[1,1,0]},{bits:[1,1,1]}]
near(walsh(rows,[]),0)
near(walsh(rows,[1]),0)
near(walsh(rows,[1,2]),1)
near(walsh(rows,[1,-2]),-1)
near(walsh(rows,[1,2,-3]),1/3)
const q=[4,6,2], z=project([0,1,2],(a,b)=>[q[a]-q[b]],[1])
assert.deepEqual(z,[0,2,-2])
assert.deepEqual(blend(q,z),z)
for (const split of ['original','reverse']) {
  const {data:{model,priors},ref,vector,ids}=panel(split)
  const fit=load('contrast/'+split+'-fit.json')
  const coef=load('allocation/'+split+'.json').fit.full
  const views=[1,2,3].map(k=>load('allocation/view'+k+'.json').f32le.map(s=>{
    const b=Buffer.from(s,'base64')
    return Float32Array.from({length:1024},(_,i)=>b.readFloatLE(4*i))
  }))
  const {query,catalog}=profiles(ref,views,model)
  for (const c of catalog) {
    assert.equal(c.children.reduce((s,[id,n])=>s+(id.startsWith(c.major)?n:0),0),c.n)
    assert.equal(new Set([...c.high,...c.optional,...c.low]).size,76)
  }
  const item=query(vector(ids[0]),priors[0])
  for (const h of [[],[-76,5],[-12,5,21,-60,1]]) {
    const X=base(item,h),p=estimate(item,h,coef),pair=contrast(item,h,X)
    softmax(X.map(x=>dot(x,coef))).forEach((v,c)=>near(v,p[c]))
    const x=pair(0,1),y=pair(1,0)
    assert.equal(x.length,fit.names.length)
    x.forEach((v,j)=>near(v,-y[j]))
    // Mask every undisclosed class rate at the reader boundary.
    const rates=model.rates.map((r,j)=>h.some(id=>Math.abs(id)===j+1)?r:null)
    assert.deepEqual(contrast({...item,model:{...model,rates}},h)(0,1),x)
    const d=project([0,1,2],pair,fit.full)
    const reversed=project([2,1,0],pair,fit.full)
    d.forEach((v,j)=>near(v,reversed[2-j]))
  }
}
console.log('Q34 projection, Walsh, hierarchy, masked inputs, reversal and Q33 equivalence passed')
