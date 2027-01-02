// A feasible vote, statistical corroboration and factual truth are different tests.
import { vote } from './retain.mjs'
import { field, prob } from './retain-fit.mjs'

export function blocks(m, h) {
  const seen = new Set(),
    groups = new Map()
  for (const id of h) {
    const j = field(id),
      k = m.mate[j]
    if (!Number.isInteger(id) || !id || !m.rates[j] || seen.has(j))
      throw Error('invalid or repeated paid field')
    seen.add(j)
    const key = k >= 0 ? Math.min(k, j) : j
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(id)
  }
  return [...groups.values()]
}
function logs(m, block) {
  const [x, y] = block,
    j = field(x)
  return m.rates[j].map(
    (p, c) =>
      Math.log(prob(p, x)) +
      (y ? Math.log(prob(m.conditional[j][+(x > 0)][c], y)) : 0),
  )
}

// Branch over disjoint mate blocks. A per-rival envelope can only be optimistic.
// Return a minimum-cost paid witness, or null for model-relative exclusion.
export function minimum(item, h, t, known = null) {
  const { model: m, p } = item
  if (!Number.isInteger(t) || t < 0 || t >= p.length)
    throw Error('invalid class')
  const menu = blocks(m, h).map((ids) =>
    (ids.length === 1 ? [[], ids] : [[], [ids[0]], [ids[1]], ids]).map(
      (sub) => {
        const x = sub.length ? logs(m, sub) : p.map(() => 0)
        return { sub, delta: x.map((z) => x[t] - z) }
      },
    ),
  )
  const ordered = (sub) => h.filter((id) => sub.includes(id))
  if (
    known &&
    (known.length !== ordered(known).length || vote(item, ordered(known)) !== t)
  )
    throw Error('invalid incumbent')
  let result = known ? ordered(known) : null
  const upper = [p.map(() => 0)]
  for (let j = menu.length - 1; j >= 0; j--)
    upper.unshift(
      upper[0].map((x, c) => x + Math.max(...menu[j].map((o) => o.delta[c]))),
    )
  function visit(i, margin, path) {
    if (result && path.length >= result.length) return
    if (margin.every((v) => v >= -1e-9)) {
      const w = ordered(path)
      if (vote(item, w) === t) {
        result = w
        return
      }
    }
    if (i === menu.length || margin.some((v, c) => v + upper[i][c] < -1e-9))
      return
    for (const { sub, delta } of menu[i])
      visit(
        i + 1,
        margin.map((v, c) => v + delta[c]),
        path.concat(sub),
      )
  }
  visit(
    0,
    p.map((v) => Math.log(p[t] / v)),
    [],
  )
  return result
}

export function audit(item, h, a, rival, keep) {
  if (a === rival) throw Error('expected two competitors')
  const m = item.model,
    parts = blocks(m, h)
  const terms = parts.map((ids) => {
    const v = logs(m, ids)
    return { ids, logOdds: v[a] - v[rival] }
  })
  const total = terms.reduce((s, z) => s + z.logOdds, 0)
  // Only pure skill and pure activity blocks can serve as separate sources.
  const positive = terms
    .filter((z) => z.logOdds >= Math.log(1.5))
    .sort((x, y) => y.logOdds - x.logOdds)
  const skill = positive.find((z) => z.ids.every((id) => field(id) < 35))
  const activity = positive.find((z) => z.ids.every((id) => field(id) >= 35))
  const corroborated = !!(
    skill &&
    activity &&
    skill.logOdds + activity.logOdds >= Math.log(4) &&
    total >= Math.log(4)
  )
  const contrary = terms.filter((z) => z.logOdds <= -Math.log(2))
  return {
    minimum: minimum(item, h, a, keep),
    rivalMinimum: minimum(item, h, rival),
    total,
    terms,
    corroborated,
    corroborating: corroborated ? [skill.ids, activity.ids] : [],
    contrary: contrary.map((z) => z.ids),
    omitted: contrary
      .filter((z) => !z.ids.some((id) => keep.includes(id)))
      .map((z) => z.ids),
  }
}
