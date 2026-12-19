import assert from 'node:assert/strict'
import {answerLaw} from './adaptive.mjs'
import {belief} from './retain-fit.mjs'
import {state,vote,candidates,read,plan,run,session} from './retain.mjs'

const item={p:[.84,.16],base:[[Math.log(.84),0,0,0],[Math.log(.16),1,0,0]],
  model:{rates:[[.25,.75],[.25,.75],[.25,.75]],mate:[-1,-1,-1]}}
const coef=[1,0,0,0,1,1,1,0,0]
const init=read(item,[],coef)
assert.equal(plan(item,[],init,1).gain,0)
const pair=plan(item,[],init,2)
assert.equal(pair.k,1)
assert.ok(Math.abs(pair.gain-(.16*.75**2-.84*.25**2)/2)<1e-12)
assert.equal(plan(item,[],init,0),null)
assert.throws(()=>state(item,[1,-1]))
assert.throws(()=>state(item,[4]))
const favor=[0,1,0,0,0,0,0,0,0]
const r=read(item,[-1,2,3],favor)
assert.equal(r.prefix,0)
assert.equal(r.all,0)
assert.equal(r.a,1)
assert.deepEqual(r.keep,[2,3])
assert.equal(vote(item,r.keep),1)
const s=session(item,coef)
assert.throws(()=>s.ask('yes'))
s.ask(true)
assert.equal(s.result.a,0)
s.ask(true)
assert.equal(s.result.a,1)
const seen=[]
const trace=run([item],coef,(i,j)=>{seen.push(j); return true},2)
assert.deepEqual(seen,[0,1])
assert.equal(trace[1][3],1)
assert.equal(run([item],coef,()=>false,1)[0][2],0)
assert.equal(run([item],coef,()=>{throw Error('unpaid')},0).length,0)

const g=[[[1,1,0],[1,1,1],[0,0,1]],[[0,1,1],[1,0,1],[1,0,0]]]
const paired={...item,model:answerLaw(g)}
assert.ok(paired.model.mate.some(k=>k>=0))
for (let bits=0;bits<8;bits++) {
  const h=[1,2,3].map(j=>bits&(1<<(j-1))?j:-j)
  const options=candidates(paired,h)
  for (let mask=0;mask<8;mask++) {
    const sub=h.filter((_,j)=>mask&(1<<j)), a=vote(paired,sub)
    const p=state(paired,sub).p, q=belief(paired,sub,coef)
    assert.ok(Math.abs(p[0]-q[0])<1e-12)
    assert.equal(vote(paired,sub.slice().reverse()),a)
    assert.ok(options.has(a) && options.get(a).length<=sub.length)
  }
}
console.log('Q32 pair gain, non-prefix recovery, exact support, paired correction and paid access passed')
