// Q30 outcomes only. Run after decisions have been archived.
import assert from 'node:assert/strict'
import {load,dataset} from './fusion-study.mjs'
import {modes} from './fusion.mjs'

function compare(rows,diffs) {
  const total = new Map()
  rows.forEach(([code],i)=>{
    const group = code.replace('-','').slice(0,5)
    const pair = total.get(group) ?? [0,0]
    pair[0] += diffs[i]
    pair[1]++
    total.set(group,pair)
  })
  const values = [...total.values()]
  let seed = 34230
  const draws = []
  for (let b=0;b<9999;b++) {
    let sum = 0, size = 0
    for (let k=0;k<values.length;k++) {
      seed = (Math.imul(seed,1664525)+1013904223)>>>0
      const [x,n] = values[Math.floor(seed*values.length/4294967296)]
      sum += x
      size += n
    }
    draws.push(sum*rows.length/size)
  }
  draws.sort((a,b)=>a-b)
  const round = x=>+x.toFixed(4)
  return {groups:total.size,delta:round(diffs.reduce((a,b)=>a+b,0)),
    ci95:[round(draws[249]),round(draws[9749])]}
}

function score(split) {
  const {data,ids,answer} = dataset(split)
  const {baseline,classes,priced,pool} = load('fusion/'+split+'.json')
  const rows = load('repair/occupations.json').rows
  const held = ids.map(i=>rows[i]), gold = held.map(r=>r[0].slice(0,2))
  const mixed = split==='original' ? load('reachability/paired.json').rows.filter(r=>r.oldMixedOnly).map(r=>r.id) : []
  const old = load('adaptive/'+split+'-primary.json')
  const saved = load('adaptive/results.json')[split]
  assert.deepEqual(classes,data.model.classes)
  assert.deepEqual(baseline,old.stop.final)
  assert.equal(mixed.length,split==='original'?14:0)
  const base = gold.reduce((n,g,i)=>n+(g===baseline[i]),0)
  const common = Math.min(...modes.map(k=>pool[k].order.length))
  const result = {n:held.length,base,common,priced:{},pool:{},contrasts:{}}
  for (const [kind,runs] of Object.entries({priced,pool})) {
    const values = {}
    const pooled = kind==='pool'
    for (const mode of modes) {
      const {paths,order,final,zero} = runs[mode]
      const full = paths.map(p=>p.length)
      const counts = full.map(()=>0)
      for (const i of order) counts[i]++
      if (pooled) assert.deepEqual(counts,full)
      assert.ok(order.length<=(pooled ? 705 : 0))
      const matched = full.map(()=>0)
      for (const i of order.slice(0,common)) matched[i]++
      const m = {correct:0,spend:0,repairs:0,harms:0,wrongSwitches:0,ever:0,lost:0,untouched:0,
        firstDepth:[0,0,0,0],planDepth:[0,0,0,0],continuations:0,usedBoth:0,atCap:0,
        combinationTitles:0,comboRepairs:0,comboHarms:0,zero:zero.length,zeroAsked:0,
        zeroRepairs:0,zeroHarms:0,mixed: mixed.length ? {spent:0,visited:[],recovered:[]} : null}
      values[mode] = gold.map((g,i)=>{
        const path = paths[i]
        assert.ok(path.length<=22 && new Set(path.map(x=>Math.abs(x[0]))).size===path.length)
        for (const [id,d,c] of path) {
          assert.ok(id && Math.abs(id)<=76 && classes[c] && d!==0 && Math.abs(d)<=3)
          assert.equal(answer(i,Math.abs(id)-1),id>0)
        }
        const label = seq => seq.length ? classes[seq.at(-1)[2]] : baseline[i]
        assert.equal(label(path),final[i])
        const seq = pooled ? path.slice(0,matched[i]) : path
        const after = label(seq), before = baseline[i]
        const repair = before!==g && after===g, harm = before===g && after!==g
        const visited = seq.some(x=>classes[x[2]]===g)
        const combo = seq.some(x=>x[1]>1)
        m.correct += +(after===g)
        m.spend += seq.length
        m.repairs += +repair
        m.harms += +harm
        m.wrongSwitches += +(after!==before && after!==g && before!==g)
        m.ever += +(before!==g && visited)
        m.lost += +(before!==g && visited && after!==g)
        m.untouched += +!seq.length
        m.firstDepth[seq[0]?.[1]??0]++
        for (const [,d] of seq) if (d>0) m.planDepth[d]++
          else m.continuations++
        m.atCap += +(seq.length===22)
        m.usedBoth += +(seq.some(x=>Math.abs(x[0])<=35) && seq.some(x=>Math.abs(x[0])>35))
        if (combo) {
          m.combinationTitles++
          m.comboRepairs += +repair
          m.comboHarms += +harm
        }
        if (zero.includes(i) && seq.length) {
          m.zeroAsked++
          m.zeroRepairs += +repair
          m.zeroHarms += +harm
        }
        if (mixed.includes(i)) {
          m.mixed.spent += seq.length
          if (visited) m.mixed.visited.push(i)
          if (repair) m.mixed.recovered.push(i)
        }
        return +(after===g)-(pooled?0:.005)*seq.length
      })
      assert.equal(m.correct,base+m.repairs-m.harms)
      assert.equal(m.ever,m.repairs+m.lost)
      if (pooled) {
        m.available = order.length
        assert.equal(m.spend,common)
      } else m.utility = +(m.correct-.005*m.spend).toFixed(4)
      result[kind][mode] = m
    }
    result.contrasts[kind] = {}
    for (const ref of modes.slice(1)) {
      result.contrasts[kind][ref] = compare(held,values.sphere.map((v,i)=>v-values[ref][i]))
    }
  }
  for (const key of ['spend','correct','repairs','harms','utility'])
    assert.equal(result.priced.greedy[key],saved.metrics.greedy[key])
  if (split==='original' && common===705) assert.equal(result.pool.greedy.correct,saved.metrics.poolGreedyMatched.correct)
  result.pass = ['mean','greedy'].every(k=>result.contrasts.priced[k].ci95[0]>0)
  return result
}
const results = {original:score('original'),reverse:score('reverse')}
if (process.argv[2]==='check') {
  assert.deepEqual(results,load('fusion/results.json'))
  console.log('Q30 grouped scores verified')
} else console.log(JSON.stringify(results,null,2))
