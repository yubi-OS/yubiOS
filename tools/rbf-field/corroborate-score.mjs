// Outcome-only audit of locked records. No decision module imports this file.
import assert from 'node:assert/strict'
import { writeFileSync } from 'node:fs'
import { dataset, load } from './fusion-study.mjs'
import { winner } from './adaptive.mjs'
import { field, random, range } from './retain-fit.mjs'
import { vote } from './retain.mjs'
import { witness } from './paid-audit.mjs'
import { audit, minimum } from './corroborate-audit.mjs'
import { price } from './corroborate.mjs'

const sum = (a) => a.reduce((s, x) => s + x, 0)
const round = (x) => +x.toFixed(7) + 0 // normalize signed zero as JSON does
function interval(a, b, families) {
  const rng = random(34242)
  const unique = [...new Set(families)],
    sizes = unique.map(() => 0),
    delta = sizes.slice()
  for (const [i, f] of families.entries()) {
    const k = unique.indexOf(f)
    sizes[k]++
    delta[k] += a[i] - b[i]
  }
  const draws = range(9999)
    .map(() => {
      let n = 0,
        d = 0
      for (let j = 0; j < unique.length; j++) {
        const k = Math.floor(rng() * unique.length)
        n += sizes[k]
        d += delta[k]
      }
      return (100 * d) / n
    })
    .sort((u, v) => u - v)
  return {
    net: sum(a) - sum(b),
    wins: a.filter((x, i) => x && !b[i]).length,
    losses: b.filter((x, i) => x && !a[i]).length,
    ci95pp: [249, 9748].map((i) => round(draws[i])),
  }
}
function score(split) {
  const {
    data: { model, priors },
    ids,
    answer,
  } = dataset(split)
  const occ = load('repair/occupations.json').rows
  const y = ids.map((i) => model.classes.indexOf(occ[i][0].slice(0, 2))),
    families = ids.map((i) => occ[i][0].slice(0, 6))
  const items = priors.map((p) => ({ p, model })),
    initial = priors.map(winner),
    ok = (a) => a.map((v, i) => +(v === y[i]))
  const baseline = ok(initial)
  const q35 = load('attainment/' + split + '.json').main
  function analyze(name, trace) {
    const paid = ids.map(() => []),
      last = initial.slice(),
      outputs = ids.map(() => null)
    const predicted = ids.map(() => null)
    let planned = 0,
      offered = 0,
      followed = 0,
      expected = 0,
      opened = 0
    const read = (i, j) =>
      answer(name === 'shift' ? (i + 1) % ids.length : i, j)
    for (const [n, row] of trace.entries()) {
      const [i, id, a, w, rival, , spend, next, chance] = row
      const h = paid[i],
        item = items[i]
      assert(h.length < 22 && !h.some((t) => field(t) === field(id)))
      assert.equal(id > 0, read(i, field(id)))
      if (name !== 'q35') {
        if (predicted[i] === field(id)) followed++
        assert(spend >= 1 && spend <= 2 && chance >= 0 && chance <= 1)
        if (next.some((k) => k !== null)) planned++
        const k = next[+(id > 0)]
        predicted[i] = k
        expected += chance
        if (k !== null) {
          assert(
            field(id) < 35 !== k < 35 &&
              model.mate[field(id)] !== k &&
              !h.some((t) => field(t) === k),
          )
          offered++
          // The contingent answer is a post-lock counterfactual, never charged to the policy.
          const second = (k + 1) * (read(i, k) ? 1 : -1)
          const possible = (extra) =>
            witness(item, h.concat(extra), y[i]) !== null
          if (!possible([id]) && !possible([second]) && possible([id, second]))
            opened++
        }
      }
      h.push(id)
      assert.deepEqual(
        w,
        h.filter((t) => w.includes(t)),
      )
      assert.equal(vote(item, w), a)
      last[i] = a
      outputs[i] = { a, w, rival }
    }
    const correct = ok(last)
    const count = (f) => ids.filter((_, i) => f(i)).length
    const available = items.map(
      (item, i) => +(witness(item, paid[i], y[i]) !== null),
    )
    assert(correct.every((v, i) => v <= available[i]))
    const summary = {
      checks: trace.length,
      asked: count((i) => paid[i].length),
      correct: sum(correct),
      attainable: sum(available),
      harms: count((i) => baseline[i] && !correct[i]),
      repairs: count((i) => !baseline[i] && correct[i]),
      utility: round(sum(correct) - price * trace.length),
    }
    if (name !== 'q35')
      summary.plans = {
        planned,
        offered,
        followed,
        expected: round(expected),
        opened,
      }
    if (name === 'pair' || name === 'priced') {
      const rows = []
      for (const [i, { a, w, rival } = {}] of outputs
        .map((z) => z ?? {})
        .entries()) {
        if (!paid[i].length) continue
        const v = audit(items[i], paid[i], a, rival, w)
        assert.equal(vote(items[i], v.minimum), a)
        assert.equal(
          v.rivalMinimum === null,
          witness(items[i], paid[i], rival) === null,
        )
        assert.equal(minimum(items[i], paid[i], y[i]) !== null, !!available[i])
        rows.push({
          i,
          correct: correct[i],
          a,
          rival,
          shortest: v.minimum,
          alternative: v.rivalMinimum,
          net: round(v.total),
          corroborated: v.corroborated,
          contrary: v.contrary,
          omitted: v.omitted,
          trueRival: rival === y[i],
        })
      }
      const slice = (filter) => {
        const z = rows.filter(filter)
        return {
          n: z.length,
          correct: sum(z.map((v) => v.correct)),
          wrong: z.filter((v) => !v.correct).length,
        }
      }
      summary.evidence = {
        minimumChecksToReproduce: sum(rows.map((v) => v.shortest.length)),
        multi: slice((v) => v.shortest.length >= 2),
        corroborated: slice((v) => v.corroborated),
        counter: slice((v) => v.contrary.length),
        omitted: slice((v) => v.omitted.length),
        both: slice((v) => v.contrary.length && v.corroborated),
        blockedRival: slice((v) => v.alternative === null),
        trueRivalBlocked: rows.filter(
          (v) => v.alternative === null && v.trueRival,
        ).length,
      }
      if (name === 'pair') summary.review = rows
    }
    return { summary, correct, available }
  }
  const priced = load('corroboration/' + split + '-priced.json')
  const schedules = { q35, priced }
  for (const name of ['pair', 'single', 'marginal', 'shift'])
    schedules[name] = load('corroboration/' + split + '-' + name + '.json')
  const arms = {},
    byName = {}
  for (const [name, trace] of Object.entries(schedules)) {
    if (name !== 'priced') assert.equal(trace.length, 705)
    const a = analyze(name, trace)
    byName[name] = a
    arms[name] = a.summary
    arms[name].curve = [0, priced.length, 350, 500, 600, 705]
      .filter((k) => k <= trace.length)
      .map((k) => {
        const pred = initial.slice()
        for (const [i, , c] of trace.slice(0, k)) pred[i] = c
        return [k, sum(ok(pred))]
      })
  }
  assert.equal(arms.q35.correct, split === 'original' ? 325 : 287)
  const prefix = analyze('q35', q35.slice(0, priced.length))
  const paired = (a, b) => interval(a.correct, b.correct, families)
  return {
    n: y.length,
    initial: sum(baseline),
    arms,
    vsQ35: paired(byName.pair, byName.q35),
    vsSingle: paired(byName.pair, byName.single),
    vsMarginal: paired(byName.pair, byName.marginal),
    vsSameCost: paired(byName.priced, prefix),
    pricedQ35: prefix.summary,
    pricedVsFull: paired(byName.priced, byName.q35),
  }
}
const results = { original: score('original'), reverse: score('reverse') }
results.primaryPass = [results.original, results.reverse].every(
  (s) => s.vsQ35.ci95pp[0] > 0,
)
if (process.argv[2] === 'save')
  writeFileSync(
    new URL(
      '../../papers/data/rbf-field/corroboration/occupations.json',
      import.meta.url,
    ),
    JSON.stringify(results) + '\n',
  )
else assert.deepEqual(results, load('corroboration/occupations.json'))
console.log('Q42 occupation audit OK')
