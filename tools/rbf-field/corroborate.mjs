// Q42. The reader accepts one Boolean at a time and sees no outcome tables.
import { start, observe, winner } from './adaptive.mjs'
import { choose, offer } from './allocate-policy.mjs'
import { beliefs } from './attain-policy.mjs'
import { state } from './retain.mjs'
import { probability } from './attain-fit.mjs'

export const price = 0.05
const sum = (a) => a.reduce((s, x) => s + x, 0)
const better = (a, b) =>
  !b ||
  a.score > b.score + 1e-12 ||
  (Math.abs(a.score - b.score) <= 1e-12 && a.tie > b.tie + 1e-12)
const order = (a, b) => b.score - a.score || b.mi - a.mi || a.j - b.j
const mass = (p, r, z) => p.map((x, c) => x * (z ? r[c] : 1 - r[c]))
function best(p, possible) {
  let a = -1
  for (const c of possible) if (a < 0 || p[c] > p[a]) a = c
  return a
}
function extend(bases, old, j, bit) {
  const states = bases.map((s) => observe(s, j, bit))
  return {
    states,
    available: new Set([...old, ...states.map((s) => winner(s.p))]),
  }
}
function menu(item, r) {
  const list = []
  offer(item, r, true, list)
  const pick = new Set()
  for (const skill of [true, false]) {
    const candidates = list.filter((o) => o.j < 35 === skill)
    for (const o of candidates.sort(order).slice(0, 2)) pick.add(o.j)
    if (candidates.length)
      pick.add(candidates.sort((a, b) => b.mi - a.mi || a.j - b.j)[0].j)
  }
  return list.filter((o) => pick.has(o.j))
}
export function plan(item, h, r, mass0, fit, mode = 'pair', cost = 0) {
  if (h.length >= 22) return null
  const base = [
    start(item.model, item.p),
    state(item, r.keep),
    r.all,
    ...r.near.map((z) => z.s),
  ]
  const known = new Set(r.map.keys())
  const stop = mass0[best(mass0, known)]
  const learn = (history, s) => {
    const features = item.context(history, s)
    return (j) => mass0.map((_, c) => probability(features(c, j), fit.w))
  }
  const rate = learn(h, r.all)
  const candidates = menu(item, r).map((o) => ({
    ...o,
    rate: rate(o.j),
    children: [false, true].map((z) => extend(base, known, o.j, z)),
  }))
  let bestPlan = null
  for (const opt of candidates) {
    const { j, children } = opt
    let gain = -stop,
      spend = 1,
      opening = 0
    const next = [null, null]
    for (const z of [0, 1]) {
      const p = mass(mass0, opt.rate, z),
        b = children[z],
        before = p[best(p, b.available)]
      gain += before
      if (mode === 'single' || h.length >= 21) continue
      const conditional =
        mode === 'marginal'
          ? null
          : learn([...h, (j + 1) * (z ? 1 : -1)], observe(r.all, j, !!z))
      const fee = cost * sum(p)
      let branch = null
      for (const other of candidates) {
        const k = other.j
        if (k < 35 === j < 35 || item.model.mate[j] === k) continue
        const rates = conditional ? conditional(k) : other.rate
        let value = -before,
          prob = 0
        for (const bit of [0, 1]) {
          const joint = mass(p, rates, bit)
          // Either field, both in paid order, or neither. Count only openings absent in both singles.
          const alone = other.children[bit].available
          const u = extend(
            b.states,
            new Set([...b.available, ...alone]),
            k,
            !!bit,
          )
          value += joint[best(joint, u.available)]
          for (const c of u.available)
            if (!b.available.has(c) && !alone.has(c)) prob += joint[c]
        }
        if (value > fee + 1e-12 && (!branch || value > branch.value + 1e-12))
          branch = { k, value, prob }
      }
      if (branch) {
        gain += branch.value
        spend += sum(p)
        opening += branch.prob
        next[z] = branch.k
      }
    }
    const proposal = {
      j,
      gain,
      spend,
      next,
      opening,
      score: gain / spend,
      tie: opt.score + 0.001 * opt.mi,
    }
    if (better(proposal, bestPlan)) bestPlan = proposal
  }
  return bestPlan
}

export function session(item, fit, mode = 'pair', cost = 0) {
  if (
    !['pair', 'marginal', 'single'].includes(mode) ||
    !Number.isFinite(cost) ||
    cost < 0
  )
    throw Error('bad configuration')
  const h = []
  let r, next, rival
  function update() {
    const { q, mass } = beliefs(item, h, fit)
    r = choose(item, h, q, r?.map.values() ?? [])
    rival = winner(q.map((x, c) => (c === r.a ? -1 : x)))
    next = plan(item, h, r, mass, fit, mode, cost)
  }
  update()
  return {
    get next() {
      return next
    },
    get decision() {
      return { a: r.a, rival, keep: r.keep.slice(), h: h.slice() }
    },
    buy(j, bit) {
      if (!next || next.j !== j || typeof bit !== 'boolean' || !r.all.rates[j])
        throw Error('expected requested fresh Boolean')
      h.push((j + 1) * (bit ? 1 : -1))
      update()
    },
  }
}
const round = (x) => +x.toFixed(8)
export function schedule(
  items,
  fit,
  answer,
  mode = 'pair',
  budget = 705,
  cost = 0,
) {
  if (!Number.isInteger(budget) || budget < 0 || budget > 22 * items.length)
    throw Error('invalid budget')
  const queue = items.map((item) => session(item, fit, mode, cost)),
    trace = []
  while (trace.length < budget) {
    let best = null,
      i = -1
    for (const [index, s] of queue.entries())
      if (s.next && better(s.next, best)) {
        best = s.next
        i = index
      }
    if (!best || (cost > 0 && best.score <= cost + 1e-12)) break
    const { j, gain, spend, next, opening } = best
    const bit = answer(i, j)
    queue[i].buy(j, bit)
    const { a, rival, keep } = queue[i].decision
    trace.push([
      i,
      (j + 1) * (bit ? 1 : -1),
      a,
      keep,
      rival,
      round(gain),
      round(spend),
      next,
      round(opening),
    ])
  }
  return trace
}
