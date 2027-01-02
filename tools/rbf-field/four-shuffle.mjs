// Exploratory diagnostic after the main Q37 outcome lock. Reassign only
// purchased valid Level bits within the same field, IM bit and panel.
import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {inflateSync} from 'node:zlib'
import {panel} from './retain-data.mjs'
import {profiles} from './contrast-fit.mjs'
import {estimate} from './allocate-fit.mjs'
import {choose} from './allocate-policy.mjs'
import {load} from './fusion-study.mjs'
import {range,random,dot,field} from './retain-fit.mjs'
import {design} from './four-fit.mjs'
import {build} from './four-kernel.mjs'
function audit(split) {
  const {data:{model,priors},ids,ref,vector}=panel(split)
  const old=inflateSync(Buffer.from(load('quaternary/reference.json').data,'base64'))
  const refs=range(872).filter(i=>!ids.includes(i))
  const kernel=build(ref.map((r,k)=>({...r,level:r.bits.map((_,j)=>{
    const v=old.readUInt16LE(304*refs[k]+4*j+2)
    return v===65535?-1:+(v>=400)
  })})),model.classes)
  const views=[1,2,3].map(k=>load('allocation/view'+k+'.json').f32le.map(s=>{
    const b=Buffer.from(s,'base64')
    return Float32Array.from({length:1024},(_,i)=>b.readFloatLE(4*i))
  }))
  const {query}=profiles(ref,views,model)
  const {eligible,paired:{history,choices}}=load('quaternary/'+split+'.json')
  const fit=load('quaternary/'+split+'-fit.json').fit.main
  const coef=load('allocation/'+split+'.json').fit.full
  const occ=load('repair/occupations.json').rows
  const pool=new Map(), work=eligible.map((idx,i)=>{
    const item=query(vector(ids[idx]),priors[idx])
    const signed=[]
    let r=choose(item,signed,estimate(item,signed,coef))
    for (const [k,[id,l]] of history[i].entries()) {
      signed.push(id)
      r=choose(item,signed,estimate(item,signed,coef),r.map.values())
      if (l<0) continue
      if (!pool.has(id)) pool.set(id,[])
      pool.get(id).push([i,k,l])
    }
    const predict=h=>{
      const z=design(item,h,kernel)('main').map(x=>dot(x,fit))
      return range(z.length).sort((a,b)=>z[b]-z[a]).find(c=>r.map.has(c))
    }
    assert.equal(predict(history[i]),choices[i].main[1])
    return {predict,y:model.classes.indexOf(occ[ids[idx]][0].slice(0,2))}
  })
  const rng=random(37101)
  const mixed=[...pool.values()].filter(t=>t.some(x=>x[2]!==t[0][2]))
  const trials=range(99).map(()=>{
    const h=history.map(v=>v.map(pair=>pair.slice()))
    const changed=new Set()
    let flips=0
    for (const group of mixed) {
      const bits=group.map(x=>x[2])
      for (const [i,k,l] of group) {
        const [a]=bits.splice(Math.floor(rng()*bits.length),1)
        h[i][k][1]=a
        if (l!==a) {changed.add(i);flips++}
      }
    }
    let moves=0,correct=0
    work.forEach(({predict,y},i)=>{
      const actual=choices[i].main[1],a=changed.has(i)?predict(h[i]):actual
      if (a!==actual) moves++
      if (a===y) correct++
    })
    return [flips,moves,correct]
  })
  const actual=load('quaternary/results.json')[split].paired.arms.main.correct
  return {actual,mixedGroups:mixed.length,eligibleBits:mixed.flat().length,
    atLeast:trials.filter(t=>t[2]>=actual).length,mean:trials.reduce((s,t)=>s+t[2],0)/99,trials}
}
const results={original:audit('original'),reverse:audit('reverse')}
if (process.argv[2]==='save') writeFileSync(new URL('../../papers/data/rbf-field/quaternary/shuffle.json',import.meta.url),JSON.stringify(results)+'\n')
else if (process.argv[2]==='check') assert.deepEqual(results,load('quaternary/shuffle.json'))
else throw Error('expected save or check')
for (const {trials,...s} of Object.values(results)) console.log(s)
