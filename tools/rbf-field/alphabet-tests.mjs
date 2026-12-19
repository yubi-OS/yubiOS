import assert from 'node:assert/strict'
import {range} from './retain-fit.mjs'
import {arms,bin,cuts,lee,encode,build,distance} from './alphabet-kernel.mjs'
assert.deepEqual(cuts([2,4,1,3,5,8,6,7],4),[2,4,6])
assert.deepEqual([1,2,3,4,5,6,7,8].map(x=>bin(x,[2,4,6])),[0,0,1,1,2,2,3,3])
assert.equal(bin(2,[2,2,2]),0)
const gray=['00','01','11','10']
for (const a of range(4)) for (const b of range(4))
  assert.equal(lee(a,b),range(2).filter(i=>gray[a][i]!==gray[b][i]).length)
const rows=range(12).map(i=>{
  const raw=range(76).map(j=>[150+24*i+j%8,(i+j)%6===0?-1:120+28*i])
  return {raw,bits:raw.map(([x])=>+(x>=300)),label:i<6?'a':'b',family:String(i>>1)}
})
const kernel=build(rows,['a','b'])
for (const r of kernel.rules) {
  assert.ok(r.adaptive.score>=r.joint4.score-1e-10)
  assert.equal(r.joint4.q,4)
  assert.ok(r.adaptive.used<=r.adaptive.q)
}
const e=v=>encode(v,kernel.rules[0])
const x=e([330,410]),y=e([355,435]),z=e([340,-1]),u=e([340,-2])
assert.equal(distance(x,y,'fixed'),0)
assert.ok(distance(x,y,'continuous')>0)
for (const name of arms) {
  assert.equal(distance(z,z,name),0)
  assert.ok(distance(z,u,name)>0)
  assert.equal(distance(x,z,name),distance(z,x,name))
  const [a,b]=kernel.query([[1,330,410],[-2,175,-2]])[name]
  assert.ok(Math.abs(a+b)<1e-8)
}
assert.throws(()=>kernel.query([[1,222,500]]))
assert.throws(()=>kernel.query([[-1,220,300],[-1,220,300]]))
assert.throws(()=>kernel.query([[1,305,-3]]))
console.log('Q38 quantiles, Lee isometry, masks, optimized partitions and sum-zero scores passed')
