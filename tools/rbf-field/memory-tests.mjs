import assert from 'node:assert/strict'
import {tracker,rank,decisions} from './memory-policy.mjs'
import {vote} from './retain.mjs'
import {partition} from './memory-folds.mjs'

const refs=Array.from({length:16},(_,i)=>({family:'11-'+Math.floor(i/2)}))
for (const {bank,queries} of partition(refs)) {
  assert.equal(queries.length,4)
  assert.ok(!bank.some(r=>queries.some(q=>q.family===r.family)))
}
const item={p:[.84,.16],base:[[Math.log(.84),0,0,0],[Math.log(.16),1,0,0]],
  hints:[[0,0,0],[0,0,0]],stats:{mean:[.5,.5,.5],cov:[[1,0,0],[0,1,0],[0,0,1]]},
  model:{classes:['a','b'],rates:[[.25,.75],[.25,.75],[.01,.99]],mate:[-1,-1,-1]}}
const coef=Array(13).fill(0)
coef[4]=1
const t=tracker(item,coef)
assert.deepEqual(t.q35,[0,[]])
assert.throws(()=>t.reveal(0))
assert.throws(()=>t.reveal(4))
t.reveal(1)
assert.throws(()=>t.reveal(-1))
assert.equal(t.q35[0],0)
t.reveal(2)
assert.deepEqual(t.q35,[1,[1,2]])
const prefix=t.options()
t.reveal(-3)
assert.equal(t.q35[0],0)
assert.deepEqual(t.options().ids,[0,1])
const weights=Array(22).fill(0)
weights[1]=10
const saved=decisions(t,{main:weights,without:weights,broad:weights}).main
assert.deepEqual(saved,[1,[1,2]])
assert.equal(vote(item,saved[1]),1)
const fresh=tracker(item,coef)
fresh.reveal(1)
fresh.reveal(2)
assert.deepEqual(fresh.options(),prefix)
assert.deepEqual(rank({ids:[3,0],x:[[0],[0]],logQ:[0,0],w:[[1],[]]},[1]),[3,[1]])
assert.throws(()=>rank(prefix,[NaN]))
console.log('Q36 family isolation, earlier witness, prefix stability, tie and invalid input tests passed')
