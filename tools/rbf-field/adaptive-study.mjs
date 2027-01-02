// No gold labels or hindsight routes are passed to the scheduler.
import {fit, start, observe, decide, winner} from './adaptive.mjs'

export function prepare(occupations, skills, vectors, reverse = false) {
  const rows = occupations.rows
  if (rows.length !== 872 || skills.rows.length !== rows.length ||
      vectors.length !== 1024*rows.length || skills.threshold !== 3 || occupations.threshold !== 3 ||
      skills.fields.length !== 35 || occupations.fields.length !== 41 ||
      rows.some(([code],i) => skills.rows[i][0] !== code)) throw Error('invalid panel join')
  const ref = [], test = [], seen = new Map()
  for (const [i,[code,,fold]] of rows.entries()) {
    const family = code.replace('-','').slice(0,5)
    const training = (fold >= 0) !== reverse
    if (seen.has(family) && seen.get(family) !== training) throw Error('split family')
    seen.set(family,training)
    const vector = vectors.subarray(1024*i,1024*(i+1))
    if (training) ref.push({label:code.slice(0,2),vector,bits:
      Array.from(skills.rows[i][1]+rows[i][3],Number)})
    else test.push({i,vector})
  }
  if (test.length !== (reverse ? 442 : 430)) throw Error('split size')
  const model = fit(ref)
  const priors = test.map(t => model.prior(t.vector))
  const fields = skills.fields.concat(occupations.fields)
  return {model,priors,fields,ids:test.map(t => t.i)}
}

export const arms = {
  stop: ['one',1,true],
  greedy: ['one',.005,true],
  two: ['two',.005,true],
  long: ['long',.005,true],
  iidGreedy: ['one',.005,false],
  iidTwo: ['two',.005,false],
  iidLong: ['long',.005,false],
  low: ['long',.001,true],
  high: ['long',.02,true],
  poolGreedy: ['one',0,true,860],
  poolTwo: ['two',0,true,860],
  poolLong: ['long',0,true,860],
  fixed: ['fixed',0,true]
}

export function run({model,priors}, answer, [mode,price,dependent,pool]) {
  const states = priors.map(p => start(model,p,dependent))
  const paths = priors.map(() => [])
  const order = []
  function ask(i,j,kind,gain) {
    const bit = answer(i,j)
    states[i] = observe(states[i],j,bit)
    paths[i].push([(bit ? 1 : -1)*(j+1),kind,gain === null ? null : Math.abs(gain)<1e-12 ? 0 : gain <= price+1e-12 ? 1 : 2])
    if (pool) order.push(i)
  }
  function offer(i) {
    return decide(states[i],22-paths[i].length,price,mode)
  }
  if (pool) {
    // Priority is the estimated improvement of the plan. Commit one field
    // at a time. The global cap can interrupt a local plan.
    const offers = states.map((_,i) => offer(i))
    while (order.length < pool) {
      let i = -1, best = 1e-12
      for (const [k,o] of offers.entries()) {
        const p = states[k].p
        const gain = o.value-p[winner(p)]
        if (o.j !== null && gain > best) { i = k; best = gain }
      }
      if (i < 0) break
      const o = offers[i]
      ask(i,o.j,o.kind,o.gain)
      offers[i] = offer(i)
    }
  } else {
    for (let i = 0; i < states.length; i++) {
      while (paths[i].length < 22) {
        const o = offer(i)
        if (o.j === null) break
        ask(i,o.j,o.kind,o.gain)
        if (mode === 'fixed') {
          // Second field is locked regardless of the first response.
          ask(i,o.k,'forced',null)
          break
        }
      }
    }
  }
  return {paths,order,final:states.map(s => model.classes[winner(s.p)])}
}

export function lock(data, answer) {
  return Object.fromEntries(Object.entries(arms).map(([name,arm]) =>
    [name,run(data,answer,arm)]))
}

// Replay a prefix exactly. Refuse unsolicited fields, nulls and answers after stop.
export function request({model,fields}, item, mode = 'long') {
  if (!['greedy','two','long'].includes(mode)) throw Error('expected greedy, two or long')
  if (!item || !Array.isArray(item.vector) ||
      Object.keys(item).some(k => !['vector','history'].includes(k)) ||
      ('history' in item && !Array.isArray(item.history))) throw Error('expected vector and optional history')
  let s = start(model,model.prior(item.vector))
  const initial = model.classes[winner(s.p)]
  const history = item.history ?? []
  for (let i = 0; ; i++) {
    const a = decide(s,22-i,.005,arms[mode][0])
    if (i === history.length) {
      return {advisory:true,policy:mode,initial,current:model.classes[winner(s.p)],paid:i,threshold:3,
        question:a.j === null ? null : fields[a.j],action:a.kind,
        immediate:a.gain,net:a.value-s.p[winner(s.p)],
        contingent:a.next?.map(j => j === null ? null : fields[j]),
        candidate:a.path?.map(([j,z]) => [fields[j],z])}
    }
    const pair = history[i]
    if (a.j === null || !Array.isArray(pair) || pair.length !== 2 || pair[0] !== fields[a.j][0])
      throw Error('history does not follow the selected fields')
    s = observe(s,a.j,pair[1])
  }
}
