// Matched Q35 frozen queue. Change only the terminal readout, never repurchase.
import {panel} from './retain-data.mjs'
import {load} from './fusion-study.mjs'
import {profiles} from './contrast-fit.mjs'
import {beliefs} from './attain-policy.mjs'
import {choose} from './allocate-policy.mjs'
import {winner} from './adaptive.mjs'

function run(split) {
  const {data:{model},ref,ids,vector,answer}=panel(split)
  const views=[1,2,3].map(k=>load('allocation/view'+k+'.json').f32le.map(s=>{
    const b=Buffer.from(s,'base64')
    return Float32Array.from({length:1024},(_,j)=>b.readFloatLE(4*j))
  }))
  const {query}=profiles(ref,views,model)
  const fit={q33:load('allocation/'+split+'.json').fit.full}
  const states=ids.map(i=>({item:query(vector(i)),h:[]}))
  const saved=load('attainment/'+split+'.json').main
  if(saved.length!==705)throw Error('budget')
  for (const [i,id,a] of saved){
    const row=states[i],j=Math.abs(id)-1
    if (answer(i,j)!==(id>0)||row.h.some(k=>Math.abs(k)===Math.abs(id))) throw Error('answer')
    row.h.push(id)
    const {q}=beliefs(row.item,row.h,fit,false)
    row.r=choose(row.item,row.h,q,row.r?.map.values()??[])
    if(row.r.a!==a)throw Error('baseline drift')
  }
  const results={}
  for(const mode of ['baseline','mdl','omitted','full']){
    const y=states.map(({item,h,r})=>{
      if(!h.length)return winner(item.p)
      if(mode==='full')return winner(r.all.p)
      const penalty=k=>mode==='mdl'?(k?0.25*k*Math.log(Math.E*h.length/k):0):mode==='omitted'?0.25*(h.length-k):0
      const score=a=>Math.log(r.q[a])-penalty(r.map.get(a).length)
      return [...r.map.keys()].sort((a,b)=>score(b)-score(a)||a-b)[0]
    })
    results[mode]=y
  }
  const gold=load('repair/occupations.json').rows
  const hit=(a,i)=>model.classes[a]===gold[ids[i]][0].slice(0,2)
  return Object.fromEntries(Object.entries(results).map(([k,y])=>[k,{
    correct:y.filter(hit).length,changed:y.filter((a,i)=>a!==results.baseline[i]).length,
    repaired:y.filter((a,i)=>hit(a,i)&&!hit(results.baseline[i],i)).length,
    lost:y.filter((a,i)=>!hit(a,i)&&hit(results.baseline[i],i)).length
  }]))
}
console.log(JSON.stringify({original:run('original'),reverse:run('reverse')},null,2))
