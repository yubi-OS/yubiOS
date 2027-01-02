// Re-run the frozen Q33 and Q35 policies. Only held-out title vectors change.
import {readFileSync} from 'node:fs'
import {load} from './fusion-study.mjs'
import {winner} from './adaptive.mjs'
import {panel} from './retain-data.mjs'
import {profiles} from './contrast-fit.mjs'
import {neighborhood} from './attain-fit.mjs'
import {run as allocate} from './allocate-policy.mjs'
import {run as attain} from './attain-policy.mjs'
const [split,...paths]=process.argv.slice(2)
const {data:{model},ids,answer,ref}=panel(split)
const views=[1,2,3].map(k=>load('allocation/view'+k+'.json').f32le.map(s=>{
  const b=Buffer.from(s,'base64')
  return Float32Array.from({length:1024},(_,j)=>b.readFloatLE(4*j))
}))
const {query}=profiles(ref,views,model), ctx=neighborhood(ref,model)
const fit={q33:load('allocation/'+split+'.json').fit.full,
  q34:load('contrast/'+split+'-fit.json').full,w:load('attainment/'+split+'-fit.json').w}
const truth=load('repair/occupations.json').rows
const scores=[]
const baseline={}
for(const path of paths) {
  const b=readFileSync(path)
  if(b.length!==4096*ids.length) throw Error('wrong evaluation width')
  const items=ids.map((_,i)=>{
    const v=Float32Array.from({length:1024},(_,j)=>b.readFloatLE(4096*i+4*j))
    return {...query(v),context:ctx(v)}
  })
  const count=(key,trace)=>{
    if(trace.length!==705) throw Error('wrong budget')
    const y=items.map(x=>winner(x.p))
    for (const [i,,a] of trace) y[i]=a
    baseline[key] ??= y.slice()
    const accepted=i=>model.classes[y[i]]===truth[ids[i]][0].slice(0,2)
    const was=i=>model.classes[baseline[key][i]]===truth[ids[i]][0].slice(0,2)
    const total=f=>ids.filter((_,i)=>f(i)).length
    return {[key]:total(accepted),[key+'Changed']:total(i=>y[i]!==baseline[key][i]),
      [key+'Lost']:total(i=>was(i)&&!accepted(i)),[key+'Fixed']:total(i=>!was(i)&&accepted(i))}
  }
  scores.push({...count('q33',allocate(items,fit.q33,answer)),...count('q35',attain(items,fit,answer))})
}
console.log(JSON.stringify(scores))
