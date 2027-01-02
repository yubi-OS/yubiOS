import assert from 'node:assert/strict'
import {answerLaw} from './adaptive.mjs'
import {blocks,evidence,inputs,columns} from './rely-features.mjs'
import {fitOne,predict} from './rely-fit.mjs'
import {gate,accept} from './rely-policy.mjs'
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-8)
const m=answerLaw([[[0,0],[0,0],[0,0],[1,1]],[[1,1],[1,1],[1,1],[0,0]]])
assert.equal(m.mate[0],1)
assert.equal(blocks(m,[1,2],0,1).length,1)
const d=blocks(m,[1,2],0,1)[0]
near(d,Math.log(m.joint[0][1]/m.joint[0][0]))
near(d,blocks(m,[2,1],0,1)[0])
near(d,-blocks(m,[1,2],1,0)[0])
const e=evidence(m,[1,2],0,1)
near(e[columns.evidence.indexOf('withoutNewest')],Math.log(m.rates[0][1]/m.rates[0][0])/Math.sqrt(2))
assert.throws(()=>blocks(m,[1,-1],0,1))
const item={model:m,base:[[1,2,3,4],[4,3,2,1]],hints:[[1,1,1],[1,2,3]]}
const a=inputs(item,[1,2],0,1,[.6,.4],[.3,.7],[0,0])
const b=inputs({...item,base:item.base.slice().reverse(),hints:item.hints.slice().reverse()},
  [1,2],0,1,[.1,.9],[.9,.1],[1,0])
assert.deepEqual(a.evidence,b.evidence)
assert.notDeepEqual(a.context,b.context)
for (const k of Object.keys(a)) assert.equal(a[k].length,columns[k].length)
const rows=[1,-1,0].map((x,y)=>({x:[x],y,weight:1}))
const fit=fitOne(rows)
const replicated=fitOne([...rows.slice(1),...Array(4).fill({...rows[0],weight:.25})])
assert.ok(accept(predict(fit,[1])))
assert.ok(!accept(predict(fit,[-1])))
predict(fit,[1]).forEach((v,i)=>near(v,predict(replicated,[1])[i]))
const start=[0,[]],offer=[1,[2]]
assert.equal(gate(start,offer,[.3,.3,.4]),start)
assert.equal(gate(start,offer,[.6,.1,.3]),offer)
assert.equal(gate(start,offer,[.2,.3,.5]),start)
assert.equal(gate(offer,[1,[2,3]],null),offer)
console.log('Q36b passed paired likelihood, withdrawal, feature isolation, weight, tie and witness checks')
