// Only this stage joins evaluation outcomes to locked decisions.
import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {load} from './fusion-study.mjs'
import {specs,arms} from './switch.mjs'
const rows = load('repair/occupations.json').rows
const mean = x=>x.reduce((a,b)=>a+b,0)/x.length
const ci = x=>{
  const a = x.filter(Number.isFinite).sort((a,b)=>a-b)
  assert.ok(a.length>=9900)
  return [.025,.975].map(p=>a[Math.floor(p*(a.length-1))])
}
// Scores sorted once. Count positive/negative pairs with half credit for ties.
function auc(sorted,w) {
  let pos = 0, neg = 0, area = 0, tied = 0, last
  for (const [score,y,i] of sorted) {
    if (score!==last) tied = 0
    last = score
    if (y) {
      area+=w[i]*(neg-tied/2)
      pos+=w[i]
    } else {
      neg+=w[i]
      tied+=w[i]
    }
  }
  return area/(pos*neg)
}
assert.equal(auc([[0,0,0],[1,0,1],[1,1,2]],[1,1,1]),.75)
assert.equal(auc([[0,0,1],[0,1,0]],[2,1]),.5)

function score(split,mode) {
  const run = load('switch/'+split+'.json'), ref = load('fusion/'+split+'.json')
  const {events,leaders,actions} = run[mode], paths = ref[mode].sphere.paths
  const ids = rows.flatMap((r,i)=>(r[2]<0)===(split==='original')?[i]:[])
  const truth = ids.map(i=>ref.classes.indexOf(rows[i][0].slice(0,2)))
  const init = ref.baseline.map(c=>ref.classes.indexOf(c))
  const families = [...new Set(ids.map(i=>rows[i][0].slice(0,6)))]
  const group = ids.map(i=>families.indexOf(rows[i][0].slice(0,6)))
  const base = truth.filter((g,i)=>g===init[i]).length
  const n = ids.length
  assert.deepEqual(arms,run.arms)
  const checks = paths.reduce((z,p)=>z+p.length,0)
  if (mode==='pool') assert.equal(checks,705)
  const votes = {}, hits = {}
  for (const [k,arm] of arms.entries()) {
    const v = {correct:0,repairs:0,harms:0,otherChanges:0,lost:0,switches:0}
    hits[arm] = leaders.map((seq,i)=>{
      assert.equal(seq.length,paths[i].length)
      const a = init[i], g = truth[i], path = seq.map(t=>t.charCodeAt(k)-65)
      const b = path.at(-1)??a
      if (!k) assert.equal(ref.classes[b],ref[mode].sphere.final[i])
      v.switches+=path.filter((c,j)=>c!==(j?path[j-1]:a)).length
      v.correct+=+(b===g)
      v.repairs+=+(a!==g && b===g)
      v.harms+=+(a===g && b!==g)
      v.otherChanges+=+(a!==b && a!==g && b!==g)
      v.lost+=+(a!==g && b!==g && path.includes(g))
      return +(b===g)
    })
    assert.equal(v.correct,base+v.repairs-v.harms)
    votes[arm]=v
  }
  assert.equal(votes.raw.switches,events.length)
  const eligible = events.filter(([i,,a,b])=>truth[i]===a || truth[i]===b)
  const repair = eligible.filter(([i,,,b])=>truth[i]===b).length
  const diagnostic = {}, sorted = {}, draws = {}, delta = {}
  const keys = Object.keys(specs)
  for (const [k,key] of keys.entries()) {
    const cases = eligible.map(([i,,,b,...weights])=>[weights[k],+(truth[i]===b),group[i]])
    sorted[key] = cases.sort((a,b)=>a[0]-b[0] || a[1]-b[1])
    diagnostic[key] = {auc:auc(cases,families.map(()=>1)),brier:mean(cases.map(([w,y])=>(y-w)**2)),
      aboveHalf:cases.filter(([w])=>w>.5).length,aboveHalfRepair:cases.filter(([w,y])=>w>.5&&y).length}
    draws[key] = []
  }
  const changes = {}
  for (const k of arms) {
    delta[k]=[]
    changes[k]=hits[k].map((v,i)=>v-hits.raw[i])
    votes[k].wins = changes[k].filter(x=>x>0).length
    votes[k].losses = changes[k].filter(x=>x<0).length
  }
  let seed = 310342
  for (let t=0;t<9999;t++) {
    const w = families.map(()=>0)
    for (let j=0;j<w.length;j++) {
      seed = (Math.imul(1664525,seed)+1013904223)>>>0
      w[Math.floor(w.length*seed/4294967296)]++
    }
    for (const k of keys) draws[k].push(auc(sorted[k],w))
    const size = group.reduce((z,g)=>z+w[g],0)
    for (const k of arms) delta[k].push(changes[k].reduce((s,x,i)=>s+x*w[group[i]],0)/size)
  }
  for (const k of keys) {
    diagnostic[k].ci = ci(draws[k])
    diagnostic[k].vsFull = ci(draws[k].map((v,i)=>v-draws.full[i]))
  }
  for (const k of arms) votes[k].vsRaw = ci(delta[k])
  const counts = {repair:0,harm:0,other:0}, held = {...counts}
  const stale = {...counts}, staleHeld = {...counts}, seen = new Set()
  for (const [i,seq] of actions.entries()) for (const [step,,take] of seq) {
    const a = step===1 ? init[i] : leaders[i][step-2].charCodeAt(arms.indexOf('full'))-65
    const b = paths[i][step-1][2]
    assert.notEqual(a,b)
    const type = truth[i]===b?'repair':truth[i]===a?'harm':'other'
    if (step>1 && a!==paths[i][step-2][2]) {
      seen.add(i)
      stale[type]++
      if (!take) staleHeld[type]++
    }
    counts[type]++
    if (!take) held[type]++
  }
  return {n,families:families.length,base,checks,rawChanges:{repair,harm:eligible.length-repair,
    other:events.length-eligible.length},diagnostic,votes,fullConflicts:counts,fullHeld:held,stale,staleHeld,staleTitles:seen.size}
}
const results = {}
for (const split of ['original','reverse']) {
  results[split] = {}
  for (const mode of ['priced','pool']) results[split][mode] = score(split,mode)
}
const rounded = JSON.parse(JSON.stringify(results,(_,v)=>typeof v==='number'?+v.toFixed(6):v))
if (process.argv[2]==='check') assert.deepEqual(rounded,load('switch/results.json'))
else if (process.argv[2]==='score') writeFileSync(process.argv[3],JSON.stringify(rounded,null,2)+'\n',{flag:'wx'})
else throw Error('score NEW.json | check')
console.log('Q31 scored both panels at both costs')
