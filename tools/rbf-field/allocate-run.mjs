import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {load,dataset} from './fusion-study.mjs'
import {panel} from './retain-data.mjs'
import {estimate,reader,train} from './allocate-fit.mjs'
import {choose,run,session,allFields} from './allocate-policy.mjs'
import {vote} from './retain.mjs'

const [cmd,split,out]=process.argv.slice(2)
const {data,answer,ids,ref,vector}=panel(split)
const descriptions=load('allocation/anchors.json')
assert.deepEqual(descriptions.map(x=>x[0]),data.model.classes)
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
const {title}=reader(ref,views,data.model)
const file='allocation/'+split+'.json'
if (cmd==='request') {
  const input=JSON.parse(readFileSync(out))
  if (!Array.isArray(input.vector)||input.vector.length!==1024||!input.vector.every(Number.isFinite)||
      Object.keys(input).some(k=>!['vector','history'].includes(k))||
      ('history' in input&&!Array.isArray(input.history))) throw Error('expected vector and optional history')
  const s=session(title(Float32Array.from(input.vector)),load(file).fit.full)
  for (const entry of input.history??[]) {
    if (!s.next||!Array.isArray(entry)||entry.length!==2||entry[0]!==data.fields[s.next.j][0])
      throw Error('history does not follow this reader')
    s.buy(entry[1])
  }
  console.log(JSON.stringify({advisory:true,paid:s.history.length,group:data.model.classes[s.result.a],
    retained:s.result.keep.map(id=>[data.fields[Math.abs(id)-1][0],id>0]),
    next:s.next?data.fields[s.next.j]:null,priority:s.next?.score??0,
    immediate:s.next?.gain??0},null,2))
} else if (['check','freeze'].includes(cmd)) {
  const masked=dataset(split,true).data
  assert.deepEqual(data.priors,masked.priors)
  for (const k of ['classes','rates','mate','conditional','joint']) assert.deepEqual(data.model[k],masked.model[k])
  const items=ids.map((j,i)=>title(vector(j),data.priors[i]))
  const fit=train(ref,views)
  console.log(split,'training',fit)
  const main=run(items,fit.full,answer,3000)
  const plain=run(items,fit.plain,answer)
  const immediate=run(items,fit.full,answer,705,{directed:false})
  const rotated=run(items,fit.full,answer,705,{rotate:true})
  const q32=load('retention/'+split+'.json').main
  const histories=items.map(()=>[]), prev=items.map(()=>[])
  const rerank=q32.map(([i,id])=>{
    assert.equal(id>0,answer(i,Math.abs(id)-1))
    const h=histories[i]
    h.push(id)
    const r=choose(items[i],h,estimate(items[i],h,fit.full),prev[i])
    prev[i]=[...r.map.values()]
    return [i,id,r.a,r.keep]
  })
  const full=allFields(items,fit.full,answer)
  const fullPlain=allFields(items,fit.plain,answer)
  for (const all of [full,fullPlain])
    all.forEach(([a,w],i)=>assert.equal(a,vote(items[i],w)))
  const result={fit,main,plain,immediate,rotated,rerank,full,fullPlain}
  if (cmd==='freeze') writeFileSync(out,JSON.stringify(result)+'\n',{flag:'wx'})
  else assert.deepEqual(result,load(file))
  console.log(split,cmd,'complete')
} else throw Error('request SPLIT FILE | freeze SPLIT NEW.json | check SPLIT')
