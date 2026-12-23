import {winner} from './adaptive.mjs'
import {run,session} from './attain-policy.mjs'
import {run as baseline} from './allocate-policy.mjs'
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {load} from './fusion-study.mjs'
import {panel} from './retain-data.mjs'
import {train,neighborhood} from './attain-fit.mjs'
import {profiles} from './contrast-fit.mjs'

const [cmd,split,input]=process.argv.slice(2)
const {data:{model,priors,fields},ids,answer,ref,vector}=panel(split)
const file='attainment/'+split
const save=(name,x)=>writeFileSync(new URL('../../papers/data/rbf-field/'+file+name+'.json',import.meta.url),JSON.stringify(x)+'\n')
if (cmd==='train') {
  save('-fit',train(ref))
} else if (cmd==='freeze'||cmd==='request') {
  const q=load('allocation/'+split+'.json')
  const fit={q33:q.fit.full,q34:load('contrast/'+split+'-fit.json').full,w:load(file+'-fit.json').w}
  const views=[1,2,3].map(k=>{
    const a=load('allocation/view'+k+'.json')
    assert.equal(a.column,k)
    assert.equal(a.f32le.length,22)
    return a.f32le.map(s=>{
      const b=Buffer.from(s,'base64')
      assert.equal(b.length,4096)
      return Float32Array.from({length:1024},(_,i)=>b.readFloatLE(4*i))
    })
  })
  const {query}=profiles(ref,views,model), ctx=neighborhood(ref,model)
  if (cmd==='request') {
    const request=JSON.parse(readFileSync(input)), {vector:v,history=[]}=request
    if (!Array.isArray(v)||v.length!==1024||!v.every(Number.isFinite)||!Array.isArray(history)||
      Object.keys(request).some(k=>!['vector','history'].includes(k))) throw Error('expected vector and optional history')
    const x=Float32Array.from(v), item={...query(x),context:ctx(x)}
    const s=session(item,fit)
    let group=winner(item.p), kept=[]
    for (const entry of history) {
      if (!s.next||!Array.isArray(entry)||entry.length!==2||entry[0]!==fields[s.next.j][0])
        throw Error('history must follow Q35 field order')
      const [,a,w]=s.buy(entry[1])
      group=a
      kept=w
    }
    const o=s.next
    console.log(JSON.stringify({advisory:true,paid:history.length,group:model.classes[group],
      retained:kept.map(id=>[fields[Math.abs(id)-1][0],id>0]),next:o?fields[o.j]:null,
      priority:o?.score??0,forecast:o?.learned??0,nativeRateForecast:o?.native??0,
      partial:o?.partial??0,ifBelow:o?.hits[0].map(t=>model.classes[t])??[],
      ifAtOrAbove:o?.hits[1].map(t=>model.classes[t])??[]},null,2))
  } else {
    const items=ids.map((id,i)=>{
      const v=vector(id)
      return {...query(v,priors[i]),context:ctx(v)}
    })
    assert.deepEqual(baseline(items,fit.q33,answer,705),q.main.slice(0,705))
    const results={}
    for (const arm of ['main','rates','noPair']) {
      const requests=new Set()
      results[arm]=run(items,fit,(i,j)=>{
        const key=i+'-'+j
        assert.ok(!requests.has(key))
        requests.add(key)
        return answer(i,j)
      },arm)
      assert.equal(requests.size,705)
      console.log(split,arm,'locked',requests.size)
    }
    save('',results)
  }
} else throw Error('expected train, freeze or request')
