// Score the frozen readouts only after both reference fits and recommendations are saved.
import assert from 'node:assert/strict'
import { writeFileSync } from 'node:fs'
import { dataset, load } from './fusion-study.mjs'
import { vote } from './retain.mjs'
import { winner } from './adaptive.mjs'
import { field } from './retain-fit.mjs'

function score(split) {
  const {
    data: { model, priors },
    ids,
    answer,
  } = dataset(split)
  const occ = load('repair/occupations.json').rows
  const pred = load('corroboration/' + split + '-verifier.json')
  const result = {}
  for (const key of ['q35', 'pair']) {
    const trace =
      key === 'q35'
        ? load('attainment/' + split + '.json').main
        : load('corroboration/' + split + '-pair.json')
    const h = ids.map(() => []),
      prior = priors.map(winner)
    assert.equal(trace.length, 705)
    for (const [i, id, a] of trace) {
      assert.equal(id > 0, answer(i, field(id)))
      h[i].push(id)
      prior[i] = a
    }
    assert.equal(pred[key].length, ids.length)
    result[key] = {}
    for (const [k, name] of ['plain', 'combined'].entries()) {
      let correct = 0,
        repairs = 0,
        harms = 0,
        strong = 0,
        wrongStrong = 0,
        exclusions = 0,
        falseExclusions = 0,
        brier = 0
      for (const [i, row] of pred[key].entries()) {
        const y = model.classes.indexOf(occ[ids[i]][0].slice(0, 2))
        const [a, w, q] = row[k]
        assert(
          y >= 0 &&
            q.length === 22 &&
            q.every((p) => p >= 0 && p <= 1) &&
            Math.abs(q.reduce((s, x) => s + x, 0) - 1) < 2e-7,
        )
        assert.deepEqual(
          w,
          h[i].filter((id) => w.includes(id)),
        )
        assert.equal(vote({ model, p: priors[i] }, w), a)
        correct += +(a === y)
        repairs += +(a === y && prior[i] !== y)
        harms += +(a !== y && prior[i] === y)
        strong += +(q[a] >= 0.9)
        wrongStrong += +(q[a] >= 0.9 && a !== y)
        exclusions += q.filter((p) => p <= 0.01).length
        falseExclusions += +(q[y] <= 0.01)
        brier += q.reduce((s, p, j) => s + (p - +(j === y)) ** 2, 0)
      }
      result[key][name] = {
        correct,
        repairs,
        harms,
        strong,
        wrongStrong,
        exclusions,
        falseExclusions,
        brier: +(brier / ids.length).toFixed(7),
      }
    }
  }
  return result
}
const out = { original: score('original'), reverse: score('reverse') }
if (process.argv[2] === 'save')
  writeFileSync(
    new URL(
      '../../papers/data/rbf-field/corroboration/verifier.json',
      import.meta.url,
    ),
    JSON.stringify(out) + '\n',
  )
else assert.deepEqual(out, load('corroboration/verifier.json'))
console.log(JSON.stringify(out))
