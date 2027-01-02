// Q29 evaluation only. Run after committing the policy traces.
import {start, observe, winner} from './adaptive.mjs'
import {arms} from './adaptive-study.mjs'

function requireThat(ok, message) {
  if (!ok) throw Error(message)
}

function validate(data,answer,traces) {
  const {model,priors} = data
  for (const [name,[mode,,dependent,pool]] of Object.entries(arms)) {
    const {final,paths,order} = traces[name]
    requireThat(final.length === priors.length && paths.length === priors.length,'row count')
    const counts = priors.map(() => 0)
    for (const i of order) counts[i]++
    requireThat(order.length <= (pool ?? 0),'pool overflow')
    paths.forEach((path,i) => {
      requireThat(path.length <= 22 && (!pool || counts[i] === path.length) &&
        (mode !== 'fixed' || path.length === 2),'budget')
      let state = start(model,priors[i],dependent)
      for (const [signed] of path) {
        const j = Math.abs(signed)-1
        requireThat(answer(i,j) === (signed>0),'wrong bit')
        state = observe(state,j,signed>0)
      }
      requireThat(model.classes[winner(state.p)] === final[i],'trace winner')
    })
  }
}

function audit(data,answer,baseline,gold,rows,witnesses) {
  const errors = gold.flatMap((c,i) => c !== baseline[i] ? [i] : [])
  requireThat(errors.length === 151 && errors.join() === witnesses.map(w => w.id).join(),'Q28 initial errors')
  const mixed = []
  let unreachable = 0
  for (const {id,title,indices,separate,cost} of witnesses) {
    requireThat(rows[id][1] === title,'title mismatch')
    if (cost === null) {
      requireThat(indices === null,'missing witness')
      unreachable++
      continue
    }
    let s = start(data.model,data.priors[id],false)
    for (const j of indices) s = observe(s,j,answer(id,j))
    requireThat(indices.length === cost && data.model.classes[winner(s.p)] === gold[id],'Q28 route')
    if (separate.every(x => x === null)) mixed.push(id)
  }
  requireThat(mixed.length === 14 && unreachable === 11,'Q28 counts')
  return mixed
}

function interval(rows,deltas) {
  const totals = new Map()
  rows.forEach(([code],i) => {
    const g = code.replace('-','').slice(0,5)
    const t = totals.get(g) ?? [0,0]
    totals.set(g,[t[0]+deltas[i],t[1]+1])
  })
  const pairs = [...totals.values()]
  let seed = 34229
  const draws = []
  for (let b=0;b<9999;b++) {
    let net = 0, n = 0
    for (let i=0;i<pairs.length;i++) {
      seed = (Math.imul(1664525,seed)+1013904223) >>> 0
      const a = pairs[Math.floor(pairs.length*seed/4294967296)]
      net += a[0]
      n += a[1]
    }
    draws.push(net/n*rows.length)
  }
  draws.sort((a,b) => a-b)
  return {groups:pairs.length,delta:+deltas.reduce((s,v) => s+v,0).toFixed(4),
    interval:[draws[249],draws[9749]].map(x => +x.toFixed(4))}
}

function truncate(data,trace,n) {
  const count = data.ids.map(() => 0)
  for (const i of trace.order.slice(0,n)) count[i]++
  const paths = trace.paths.map((p,i) => p.slice(0,count[i]))
  const final = paths.map((p,i) => {
    let state = start(data.model,data.priors[i])
    for (const [j] of p) state = observe(state,Math.abs(j)-1,j>0)
    return data.model.classes[winner(state.p)]
  })
  return {paths,final}
}

export function score(data,answer,traces,occupations,witnesses) {
  validate(data,answer,traces)
  const rows = data.ids.map(i => occupations.rows[i])
  const gold = rows.map(([code]) => code.slice(0,2))
  const base = traces.stop.final
  const mixed = witnesses ? audit(data,answer,base,gold,rows,witnesses) : null
  const metrics = {}
  function tally(name,{paths,final},price) {
    const m = {correct:0,repairs:0,harms:0,wrongSwitches:0,untouched:0,one:0,
      spend:0,max:0,atCap:0,both:0,zeroStarts:0,zeroRepairs:0,zeroHarms:0,
      zeroSteps:0,chainSteps:0,chainMax:0,sevenPlus:0}
    for (const [i,path] of paths.entries()) {
      const before = gold[i] === base[i], after = gold[i] === final[i]
      const zero = path[0]?.[2] === 0
      m.correct += +after
      m.repairs += +(!before && after)
      m.harms += +(before && !after)
      m.wrongSwitches += +(!after && !before && final[i] !== base[i])
      m.untouched += +(path.length === 0)
      m.one += +(path.length === 1)
      m.spend += path.length
      m.max = Math.max(m.max,path.length)
      m.atCap += +(path.length === 22)
      m.sevenPlus += +(path.length >= 7)
      m.both += +(path.some(([j]) => Math.abs(j)<=35) && path.some(([j]) => Math.abs(j)>35))
      m.zeroStarts += +zero
      m.zeroRepairs += +(zero && !before && after)
      m.zeroHarms += +(zero && before && !after)
      m.zeroSteps += path.filter(a => a[2] === 0).length
      const chains = path.filter(a => a[1] === 'chain').length
      m.chainSteps += chains
      m.chainMax = Math.max(m.chainMax,chains)
    }
    if (mixed) {
      m.mixedCorrect = mixed.filter(i => final[i] === gold[i])
      m.mixedSpend = mixed.reduce((s,i) => s+paths[i].length,0)
      m.mixedEnough = mixed.filter(i => paths[i].length >= witnesses.find(w => w.id === i).cost).length
    }
    m.utility = +(m.correct-price*m.spend).toFixed(4)
    metrics[name] = m
  }
  for (const [name,arm] of Object.entries(arms)) tally(name,traces[name],arm[1])
  const pool = ['poolGreedy','poolTwo','poolLong']
  const matched = Math.min(...pool.map(k => traces[k].order.length))
  for (const k of pool) tally(k+'Matched',truncate(data,traces[k],matched),0)
  const utility = (k,i) => +(traces[k].final[i] === gold[i])-.005*traces[k].paths[i].length
  const comparison = interval(rows,gold.map((_,i) => utility('long',i)-utility('greedy',i)))
  // Only the original split has Q28 witnesses. Omit the absent key just as JSON does.
  if (mixed === null) return {n:gold.length,comparison,metrics}
  const mixedDetail = mixed.map(i => ({id:i,title:rows[i][1],min:witnesses.find(w => w.id===i).cost,
    initial:base[i],gold:gold[i],long:traces.long.final[i],length:traces.long.paths[i].length,
    iidLong:traces.iidLong.final[i],iidLength:traces.iidLong.paths[i].length}))
  return {n:gold.length,comparison,metrics,mixedDetail}
}
