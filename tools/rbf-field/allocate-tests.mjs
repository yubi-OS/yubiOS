import assert from 'node:assert/strict'
import {discriminant,estimate} from './allocate-fit.mjs'
import {session,run,approach,choose,offer,allFields} from './allocate-policy.mjs'
import {vote} from './retain.mjs'
const item={p:[.84,.16],base:[[Math.log(.84),0,0,0],[Math.log(.16),1,0,0]],
  hints:[[1,0,0],[0,1,0]],stats:{mean:[.5,.5,.5],cov:[[1,.1,0],[.1,1,0],[0,0,1]]},
  model:{classes:['a','b'],rates:[[.25,.75],[.25,.75],[.25,.75]],mate:[-1,-1,-1]}}
const coef=[0,2,0,0,0,0,0,0,0,0,0,0,0]
const q=estimate(item,[],coef)
const r=choose(item,[],q)
assert.equal(r.a,0)
assert.ok(Math.abs(offer(item,r,false).score)<1e-12)
assert.ok(offer(item,r).score>0)
assert.equal(approach(item,[1],1).d>0,true)
assert.equal(approach(item,[1,2],1).d,0)
const d=discriminant(item,[1,2])
assert.ok(Math.abs(d[1]-d[0]-.5/1.1)<1e-10)
assert.deepEqual(discriminant(item,[1,2]),discriminant(item,[2,1]))
const s=session(item,coef)
assert.throws(()=>s.buy(null))
s.buy(true)
assert.equal(s.result.a,0)
s.buy(true)
assert.equal(s.result.a,1)
assert.equal(vote(item,s.result.keep),1)
const history=[]
const a=run([item],coef,(i,j)=>{history.push(j);return true},2)
assert.equal(a[1][2],1)
assert.deepEqual(history,[0,1])
assert.deepEqual(run([item],coef,()=>{throw Error('unpaid answer')},0),[])
assert.throws(()=>allFields([item],coef,()=>undefined))
const ordered=allFields([item],coef,(_,j)=>j!==0)
assert.equal(ordered[0][0],1)
assert.deepEqual(ordered[0][1],[2,3])
assert.equal(ordered[0][2],0)
console.log('Q33 zero-gain bridge, legal witnesses, masked covariance, access and non-prefix tests passed')
