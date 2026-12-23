import {tracker,decisions,train} from './memory-policy.mjs'
import {reader} from './allocate-fit.mjs'
import {vote} from './retain.mjs'
import {field} from './retain-fit.mjs'
import {writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {panel} from './retain-data.mjs'
import {load} from './fusion-study.mjs'
import {nested,partition} from './memory-folds.mjs'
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
const file='memory/'+split
const save=(key,value)=>writeFileSync(new URL('../../papers/data/rbf-field/'+file+key+'.json',import.meta.url),JSON.stringify(value)+'\n')
if (cmd==='nested') save('-nested',nested(ref,views))
else if (cmd==='train') save('-fit',train(partition(ref),views,load(file+'-nested.json'),reader))
else if (cmd==='freeze') {
  const fit=load(file+'-fit.json'),coef=load('allocation/'+split+'.json').fit.full
  const {title}=reader(ref,views,model)
  const traces=load('attainment/'+split+'.json').main
  assert.equal(traces.length,705)
  const items=ids.map((id,i)=>title(vector(id),priors[i]))
  const sessions=items.map(item=>tracker(item,coef))
  const paid=ids.map(()=>[]), records=[]
  for (const [i,id,c,w] of traces) {
    const t=sessions[i],h=paid[i]
    assert.ok(!h.some(x=>field(x)===field(id)))
    h.push(id)
    t.reveal(id)
    assert.deepEqual(t.q35,[c,w])
    const choices=decisions(t,fit)
    for (const [a,path] of Object.values(choices)) {
      assert.deepEqual(path,h.filter(x=>path.includes(x)))
      assert.equal(vote(items[i],path),a)
    }
    records.push([i,id,choices])
  }
  save('',records)
} else throw Error('expected nested, train or freeze')
