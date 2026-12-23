// Run at repository root. Hold the actual history fixed. Intervene on
// two intermediate values of choose(), never reselect fields after patching.
import assert from 'node:assert/strict'
import { writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
const mod = (name) =>
  import(pathToFileURL(resolve('tools/rbf-field/' + name + '.mjs')))
const { panel } = await mod('retain-data'),
  { load } = await mod('fusion-study')
const { base } = await mod('contrast-fit'),
  { reader } = await mod('allocate-fit')
const { softmax, dot } = await mod('retain-fit'),
  { choose } = await mod('allocate-policy')
const { winner } = await mod('adaptive'),
  { minimum } = await mod('corroborate-audit')
const results = {}
for (const split of ['original', 'reverse']) {
  const {
    data: { model, priors },
    ref,
    vector,
    ids,
    answer,
  } = panel(split)
  const views = [1, 2, 3].map((k) =>
    load('allocation/view' + k + '.json').f32le.map((s) => {
      const b = Buffer.from(s, 'base64')
      return Float32Array.from({ length: 1024 }, (_, i) => b.readFloatLE(4 * i))
    }),
  )
  const { title } = reader(ref, views, model),
    coef = load('allocation/' + split + '.json').fit.full
  const items = ids.map((id, i) => title(vector(id), priors[i]))
  const rank = (item, h) => softmax(base(item, h).map((x) => dot(x, coef)))
  const pick = (q, m) => winner(q.map((x, j) => (m.has(j) ? x : -1)))
  const labels = load('repair/occupations.json').rows
  for (const [name, trace] of Object.entries({
    Q35: load('attainment/' + split + '.json').main,
    Q42: load('corroboration/' + split + '-pair.json'),
  })) {
    const state = items.map((item) => ({
      q: rank(item, []),
      map: new Map([[winner(item.p), []]]),
      a: winner(item.p),
      h: [],
    }))
    const frozen = state.map((r) => r.q)
    const events = []
    const prefixes = []
    function snapshot(k) {
      prefixes.push([k, state.map((r) => winner(r.q)), state.map((r) => r.a)])
    }
    snapshot(0)
    for (const [step, [i, id, a]] of trace.entries()) {
      const item = items[i],
        s = state[i],
        h = [...s.h, id],
        q = rank(item, h)
      assert.equal(id > 0, answer(i, Math.abs(id) - 1))
      const r = choose(item, h, q, s.map.values())
      assert.equal(s.a, pick(s.q, s.map))
      assert.equal(a, pick(q, r.map))
      assert.equal(r.a, a)
      const menu = pick(s.q, r.map),
        rankOnly = pick(q, s.map)
      if (a !== s.a) {
        const kind =
          menu === a && rankOnly === a
            ? 'either'
            : menu === a
              ? 'menu'
              : rankOnly === a
                ? 'rank'
                : 'joint'
        events.push({
          i,
          step: step + 1,
          depth: h.length,
          id,
          before: s.a,
          after: a,
          menu,
          rankOnly,
          kind,
          available: s.map.has(a),
        })
      }
      state[i] = { ...r, h }
      if ([100, 200, 350, 500, 600, 705].includes(step + 1)) snapshot(step + 1)
    }
    // Post-hoc outcomes. No answer keys in the interventions above.
    const y = ids.map((id) => model.classes.indexOf(labels[id][0].slice(0, 2)))
    const count = (a, f) => a.filter(f).length
    const curve = prefixes.map(([k, raw, gated]) => [
      k,
      ...[raw, gated].map((a) => count(a, (x, i) => x === y[i])),
    ])
    console.log(curve)
    const scores = {}
    for (const key of ['menu', 'rank', 'either', 'joint', 'all']) {
      const e = events.filter((x) => x.kind === key || key === 'all')
      scores[key] = {
        switches: e.length,
        repairs: count(e, (x) => x.after === y[x.i]),
        harms: count(e, (x) => x.before === y[x.i]),
        first: count(e, (x) => x.depth === 1),
      }
    }
    const rows = state.map(({ a, q, map, h }, i) => {
      const raw = winner(q),
        v = y[i],
        legal = minimum(items[i], h, v) !== null
      assert(!map.has(v) || legal)
      const exact = q
        .map((_, j) => j)
        .sort((a, b) => q[b] - q[a])
        .find((c) => minimum(items[i], h, c) !== null)
      return {
        i,
        paid: h.length,
        emptyRank: prefixes[0][1][i],
        family: labels[ids[i]][0].slice(0, 6),
        a,
        raw,
        v,
        legal,
        frozenLegal: pick(frozen[i], map),
        frozenExact: frozen[i]
          .map((_, j) => j)
          .sort((a, b) => frozen[i][b] - frozen[i][a])
          .find((c) => minimum(items[i], h, c) !== null),
        exact,
        onMenu: map.has(v),
        init: winner(items[i].p),
      }
    })
    const sum = (f) => count(rows, f)
    const final = {
      correct: sum((z) => z.a === z.v),
      frozenLegal: sum((z) => z.frozenLegal === z.v),
      frozenExact: sum((z) => z.frozenExact === z.v),
      attainable: sum((z) => z.legal),
      legalMissing: sum((z) => z.legal && !z.onMenu),
      rankMiss: sum((z) => z.onMenu && z.a !== z.v),
      exactMenuCorrect: sum((z) => z.exact === z.v),
      exactMenuChanges: sum((z) => z.exact !== z.a),
      ungatedAll: sum((z) => z.raw === z.v),
      ungatedQueriedOnly: sum((z) => (z.paid ? z.raw : z.a) === z.v),
      lostThroughGate: sum((z) => z.paid && z.raw === z.v && z.a !== z.v),
      protectedByGate: sum((z) => z.paid && z.raw !== z.v && z.a === z.v),
      rawAlreadyRight: sum((z) => !z.paid && z.raw === z.v && z.a !== z.v),
      rawAlreadyWrong: sum((z) => !z.paid && z.raw !== z.v && z.a === z.v),
    }
    const delta = scores.all.repairs - scores.all.harms
    assert.equal(final.correct, sum((z) => z.init === z.v) + delta)
    assert.equal(
      final.attainable,
      final.correct + final.legalMissing + final.rankMiss,
    )
    results[split + name] = { scores, final, events, rows, curve }
    console.log(split, name, JSON.stringify({ scores, final }))
  }
}
writeFileSync(
  new URL('switches.json', import.meta.url),
  JSON.stringify(results) + '\n',
)
