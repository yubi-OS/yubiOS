// Q36. Join correct groups only after the decisions are frozen.
import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {load,dataset} from './fusion-study.mjs'
import {winner} from './adaptive.mjs'
import {vote} from './retain.mjs'
import {random,field,range} from './retain-fit.mjs'
import {witness} from './paid-audit.mjs'

function audit(split) {
  const {data:{priors,model},ids,answer}=dataset(split)
  const rows=load('repair/occupations.json').rows
  const truth=ids.map(i=>model.classes.indexOf(rows[i][0].slice(0,2)))
  const families=ids.map(i=>rows[i][0].slice(0,6)),groups=[...new Set(families)]
  const original=priors.map(winner),items=priors.map(p=>({p,model})),paid=ids.map(()=>[])
  const names=['q35','main','without','frequent','broad','title']
  const series=Object.fromEntries(names.map(k=>[k,original.map(c=>[c])]))
  const base=load('attainment/'+split+'.json').main
  const locked=load('memory/'+split+'.json')
  assert.equal(locked.length,705)
  assert.equal(base.length,705)
  for (const [step,[i,id,choices]] of locked.entries()) {
    const [j,z,a,w]=base[step]
    assert.deepEqual([i,id],[j,z])
    const h=paid[i]
    assert.equal(id>0,answer(i,field(id)))
    assert.ok(h.length<22&&!h.some(x=>field(x)===field(id)))
    h.push(id)
    for (const [key,[c,path]] of Object.entries({q35:[a,w],...choices,title:[original[i],[]]})) {
      assert.deepEqual(path,h.filter(x=>path.includes(x)))
      assert.equal(vote(items[i],path),c)
      if (key!=='broad'&&key!=='q35') assert.ok(series.q35[i].includes(c))
      series[key][i].push(c)
    }
  }
  const indices=range(ids.length),pick=f=>indices.filter(i=>f(i,truth[i]))
  const before=series.q35.map(v=>v.at(-1))
  const lost=pick((i,t)=>original[i]!==t&&before[i]!==t&&series.q35[i].includes(t))
  const visited=pick((i,t)=>series.q35[i].includes(t))
  const possible=pick((i,t)=>witness(items[i],paid[i],t)!==null)
  assert.ok(visited.every(i=>possible.includes(i)))
  const old=load('attainment/results.json')[split].arms.main
  assert.deepEqual(lost,old.lost.slice().sort((a,b)=>a-b))
  assert.equal(possible.length,old.attainable)
  function summary(k) {
    const path=series[k], final=path.map(v=>v.at(-1))
    const wins=pick((i,t)=>before[i]!==t&&final[i]===t)
    const losses=pick((i,t)=>before[i]===t&&final[i]!==t)
    const savedInitial=wins.filter(i=>original[i]===truth[i])
    const rescued=wins.filter(i=>lost.includes(i))
    const newlyFound=wins.filter(i=>!visited.includes(i))
    assert.equal(wins.length,savedInitial.length+rescued.length+newlyFound.length)
    const correct=pick((i,t)=>final[i]===t)
    assert.equal(correct.length,old.correct+wins.length-losses.length)
    assert.ok(correct.every(i=>possible.includes(i)))
    const delta=groups.map(()=>0),size=delta.slice(),rng=random(360342)
    for (const [i,f] of families.entries()) {
      const j=groups.indexOf(f)
      size[j]++
      delta[j]+=+(truth[i]===final[i])-(truth[i]===before[i])
    }
    const sorted=range(9999).map(()=>{
      let d=0,n=0
      for (let j=0;j<groups.length;j++) {
        const g=Math.floor(rng()*groups.length)
        d+=delta[g];n+=size[g]
      }
      return d/n
    }).sort((a,b)=>a-b)
    let repairs=0,harms=0,lateral=0
    for (const [i,v] of path.entries()) {
      assert.equal(v.length,paid[i].length+1)
      for (let j=1;j<v.length;j++) if (v[j]!==v[j-1]) {
        if (truth[i]===v[j]) repairs++
        else if (truth[i]===v[j-1]) harms++
        else lateral++
      }
    }
    assert.equal(repairs-harms,correct.length-pick((i,t)=>original[i]===t).length)
    return {correct:correct.length,repairs:correct.filter(i=>original[i]!==truth[i]).length,
      harms:pick((i,t)=>original[i]===t&&final[i]!==t).length,
      wins,losses,savedInitial,rescued,newlyFound,
      blocked:losses.filter(i=>original[i]!==truth[i]),
      lateral:pick((i,t)=>before[i]!==t&&final[i]!==t&&before[i]!==final[i]),
      ci95pp:[249,9748].map(i=>+(100*sorted[i]).toFixed(5)),
      transitions:{repairs,harms,lateral}}
  }
  // Compare at identical steps, independently of each reader's previous vote.
  const switchAudit={harmful:0,correctAtHarm:0,repair:0,correctAtRepair:0,keptAtHarmThroughEnd:0}
  for (const [i,v] of series.q35.entries()) {
    const w=series.main[i],y=truth[i]
    for (let k=1;k<v.length;k++) if (v[k]!==v[k-1]) {
      if (v[k-1]===y) {
        switchAudit.harmful++
        if (w[k]===y) switchAudit.correctAtHarm++
        if (w.slice(k-1).every(c=>c===y)) switchAudit.keptAtHarmThroughEnd++
      } else if (v[k]===y) {
        switchAudit.repair++
        if (w[k]===y) switchAudit.correctAtRepair++
      }
    }
  }
  const cases=lost.map(i=>{
    const y=truth[i],first=series.q35[i].indexOf(y)
    const seq=series.main[i]
    const status=seq.slice(first).every(c=>c===y)?'continuous':
      seq.at(-1)!==y?'missed':seq[first]===y?'returned':'later'
    return {i,title:rows[ids[i]][1],group:model.classes[y],first,status,
      ...Object.fromEntries(names.slice(0,5).map(k=>[k,series[k][i].map(c=>model.classes[c])]))}
  })
  return {titles:ids.length,families:groups.length,checks:base.length,visited:visited.length,
    attainable:possible.length,switchAudit,cases,arms:Object.fromEntries(names.map(k=>[k,summary(k)]))}
}
const result={original:audit('original'),reverse:audit('reverse')}
result.pass=['original','reverse'].every(s=>result[s].arms.main.ci95pp[0]>0)
if (process.argv[2]==='save') writeFileSync(new URL('../../papers/data/rbf-field/memory/results.json',import.meta.url),JSON.stringify(result,null,2)+'\n')
else if (process.argv[2]==='check') assert.deepEqual(result,load('memory/results.json'))
else throw Error('expected save or check')
console.log('Q36 two-direction improvement criterion',result.pass)
