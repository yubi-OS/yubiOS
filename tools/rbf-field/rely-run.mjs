import {reader} from './allocate-fit.mjs'
import {vote} from './retain.mjs'
import {session} from './rely-policy.mjs'
import {train} from './rely-fit.mjs'
import {writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {panel} from './retain-data.mjs'
import {load} from './fusion-study.mjs'
import {partition} from './memory-folds.mjs'
const [cmd,split]=process.argv.slice(2)
const {data:{model,priors},ref,ids,vector}=panel(split)
const views=[1,2,3].map(k=>{
  const v=load('allocation/view'+k+'.json')
  assert.equal(v.column,k)
  return v.f32le.map(s=>{
    const b=Buffer.from(s,'base64')
    assert.equal(b.length,4096)
    return Float32Array.from({length:1024},(_,j)=>b.readFloatLE(4*j))
  })
})
const file='reliability/'+split
const save=(key,value)=>writeFileSync(new URL('../../papers/data/rbf-field/'+file+key+'.json',import.meta.url),JSON.stringify(value)+'\n')
if (cmd==='train') save('-fit',train(partition(ref),views,load('memory/'+split+'-nested.json')))
else if (cmd==='freeze') {
  const {fits}=load(file+'-fit.json')
  const coef=load('allocation/'+split+'.json').fit.full
  const {title}=reader(ref,views,model)
  const items=ids.map((id,i)=>title(vector(id),priors[i]))
  const sessions=items.map(item=>session(item,coef,fits))
  const traces=load('attainment/'+split+'.json').main
  const paid=ids.map(()=>[]),records=[]
  assert.equal(traces.length,705)
  for (const [i,id,c,w] of traces) {
    const {proposal,fixed,rolling}=sessions[i](id)
    assert.deepEqual(proposal,[c,w])
    const h=paid[i]
    h.push(id)
    for (const [a,path] of Object.values(rolling)) {
      assert.deepEqual(path,h.filter(x=>path.includes(x)))
      assert.equal(vote(items[i],path),a)
    }
    records.push([i,id,fixed,rolling])
  }
  save('',records)
} else throw Error('expected train or freeze')
