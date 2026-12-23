// Secondary diagnostics. Restrict evaluation labels to this audit.
import {start, observe, decide, winner} from './adaptive.mjs'
import {run, arms} from './adaptive-study.mjs'

export function auditStarts(data, traces, occupations) {
  const {model, ids, priors} = data
  // Distinguish a zero-gain choice from a state where every field has zero gain.
  const maximum = priors.map(p => decide(start(model,p),1,0,'one').gain)
  const out = {}
  for (const mode of ['two','long']) {
    const {paths, final} = traces[mode]
    const rows = ids.map((id,i) => {
      const first = paths[i][0]
      const initial = traces.stop.final[i]
      const gold = occupations.rows[id][0].slice(0,2)
      const changed = final[i] !== initial
      const outcome = !changed ? 'same' : gold === initial ? 'harm' :
        gold === final[i] ? 'repair' : 'wrongSwitch'
      return {i, first, length:paths[i].length, outcome, maximum:maximum[i]}
    })
    const detail = {}
    for (const [name,filter] of Object.entries({
      allZero:r => r.maximum <= 1e-12,
      chosenZero:r => r.first?.[2] === 0,
      belowPrice:r => r.first?.[2] === 1,
      greedyStopped:r => traces.greedy.paths[r.i].length === 0,
      stopped:r => !r.length
    })) {
      const group = rows.filter(filter)
      const bought = group.filter(r => r.length)
      const get = outcome => bought.filter(r => r.outcome === outcome).map(r => r.i)
      detail[name] = {eligible:group.length, bought:bought.length,
        spend:bought.reduce((s,r) => s+r.length,0), repairs:get('repair'), harms:get('harm'),
        wrongSwitches:get('wrongSwitch').length}
    }
    out[mode] = detail
  }
  return out
}

export function refresh(data, answer, traces, occupations, vectors, meta, repeat) {
  if (meta.model !== '@cf/baai/bge-m3' || meta.pooling !== 'cls' ||
      repeat.length !== 15*1024 || new Set(meta.ids).size !== 15 || meta.ids.length !== 15)
    throw Error('unexpected refresh')
  const priors = meta.ids.map((i,k) => {
    if (occupations.rows[data.ids[i]][1] !== meta.titles[k]) throw Error('refresh join')
    return data.model.prior(repeat.subarray(k*1024,(k+1)*1024))
  })
  const fresh = run({...data,priors},(k,j) => answer(meta.ids[k],j),arms.long)
  return meta.ids.map((i,k) => {
    const a = vectors.subarray(1024*data.ids[i],1024*(1+data.ids[i]))
    const b = repeat.subarray(1024*k,1024*(1+k))
    const dot = (x,y) => x.reduce((s,v,j) => s+v*y[j],0)
    return {id:i,title:meta.titles[k],cosine:+(dot(a,b)/Math.sqrt(dot(a,a)*dot(b,b))).toFixed(8),
      initial:data.model.classes[winner(priors[k])],sameInitial:traces.stop.final[i]===data.model.classes[winner(priors[k])],
      samePath:JSON.stringify(fresh.paths[k])===JSON.stringify(traces.long.paths[i]),
      final:fresh.final[k],sameFinal:fresh.final[k]===traces.long.final[i],answers:fresh.paths[k].length}
  })
}

// With labels revealed, was the correct destination ever visited on this path?
export function prefixAudit(data,traces,occ,mixed=[]) {
  const out = {}
  for (const name of ['greedy','two','long']) {
    const trace = traces[name]
    const first = [], lost = [], histories = []
    for (const [i,path] of trace.paths.entries()) {
      const gold = occ.rows[data.ids[i]][0].slice(0,2)
      let s = start(data.model,data.priors[i])
      const labels = [data.model.classes[winner(s.p)]]
      for (const [signed] of path) {
        s = observe(s,Math.abs(signed)-1,signed>0)
        labels.push(data.model.classes[winner(s.p)])
      }
      if (labels.at(-1)!==trace.final[i]) throw Error('final class mismatch')
      const hit = labels.indexOf(gold)
      if (hit>0) {
        first.push(i)
        if (labels.at(-1)!==gold) lost.push(i)
      }
      if (mixed.includes(i) || (name==='long' && [177,193,236,86].includes(i)))
        histories.push({i,labels,gold})
    }
    out[name] = {first,lost,mixedVisited:first.filter(i => mixed.includes(i)),histories}
  }
  return out
}
