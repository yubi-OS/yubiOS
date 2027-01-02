// Fit on the reference panel only. Histories used for deployment are supplied separately.
import { reader } from './allocate-fit.mjs'
import { base } from './contrast-fit.mjs'
import { start, observe, decide } from './adaptive.mjs'
import { blocks, minimum } from './corroborate-audit.mjs'
import {
  field,
  prob,
  range,
  random,
  dot,
  softmax,
  fitSoftmax,
} from './retain-fit.mjs'

const keys = [
  'strongest',
  'contrary',
  'twoSources',
  'conflict',
  'twoSourcesWithConflict',
  'netSupport',
  'titleDisagreement',
  'positiveCount',
  'negativeCount',
  'mixedBlock',
]
function design(item, h) {
  const m = item.model,
    n = m.classes.length
  const parts = blocks(m, h).map((ids) => {
    const [i, k] = ids,
      j = field(i)
    const values = m.rates[j].map(
      (p, c) => prob(p, i) * (k ? prob(m.conditional[j][+(i > 0)][c], k) : 1),
    )
    const total = values.reduce((s, x) => s + x, 0)
    return {
      skill: ids.every((x) => field(x) < 35),
      activity: ids.every((x) => field(x) >= 35),
      llr: values.map((v) => Math.log((v * (n - 1)) / (total - v))),
    }
  })
  return base(item, h).map((row, c) => {
    let best = 0,
      worst = 0,
      skill = 0,
      activity = 0,
      mixed = 0,
      pos = 0,
      neg = 0,
      total = 0
    for (const z of parts) {
      const x = z.llr[c]
      best = Math.max(best, x)
      worst = Math.max(worst, -x)
      if (z.skill) skill = Math.max(skill, x)
      else if (z.activity) activity = Math.max(activity, x)
      else mixed += x
      total += x
      if (x > 0.4) pos++
      if (x < -0.4) neg++
    }
    const both = Math.min(skill, activity),
      s = Math.sqrt(h.length || 1)
    const gap = Math.min(4, Math.log(Math.max(...item.p) / item.p[c]))
    return [
      ...row,
      best,
      worst,
      both,
      Math.min(best, worst),
      both * worst,
      total / s,
      gap * both,
      pos / s,
      neg / s,
      mixed / s,
    ]
  })
}

export function fitVerifier(ref, views) {
  const folds = new Map(),
    count = new Map(),
    rng = random(42042)
  for (const family of [...new Set(ref.map((r) => r.family))].sort()) {
    const c = family.slice(0, 2),
      index = count.get(c) ?? 0
    folds.set(family, index % 4)
    count.set(c, index + 1)
  }
  const ex = []
  for (const fold of range(4)) {
    const { title, model } = reader(
      ref.filter((r) => folds.get(r.family) !== fold),
      views,
    )
    if (model.classes.length !== 22) throw Error('incomplete training panel')
    for (const r of ref.filter((r) => folds.get(r.family) === fold)) {
      const item = title(r.vector),
        y = model.classes.indexOf(r.label)
      const add = (h) => ex.push({ x: design(item, h), y })
      add([])
      for (const greedy of [true, false]) {
        const h = []
        let s = start(model, item.p)
        for (let t = 1; t <= 22; t++) {
          let j = greedy ? decide(s, 23 - t, 0, 'one').j : null
          if (j === null)
            do {
              j = Math.floor(rng() * 76)
            } while (!s.rates[j])
          const b = !!r.bits[j]
          h.push((j + 1) * (b ? 1 : -1))
          s = observe(s, j, b)
          if ([1, 2, 4, 8, 16, 22].includes(t)) add(h)
        }
      }
    }
  }
  return {
    keys,
    n: ex.length,
    plain: fitSoftmax(
      ex.map(({ x, y }) => ({ x: x.map((z) => z.slice(0, -keys.length)), y })),
    ),
    combined: fitSoftmax(ex),
  }
}

export function verify(item, h, fit) {
  const rows = design(item, h)
  return ['plain', 'combined'].map((key) => {
    const q = softmax(rows.map((x) => dot(fit[key], x)))
    const order = range(q.length).sort((a, b) => q[b] - q[a])
    for (const c of order) {
      const keep = minimum(item, h, c)
      if (keep !== null) return [c, keep, q.map((v) => +v.toFixed(8))]
    }
    throw Error('missing empty vote')
  })
}
