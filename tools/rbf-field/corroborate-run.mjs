import { readFileSync, writeFileSync } from 'node:fs'
import { panel } from './retain-data.mjs'
import { load } from './fusion-study.mjs'
import { neighborhood } from './attain-fit.mjs'
import { profiles } from './contrast-fit.mjs'
import { session, schedule, price } from './corroborate.mjs'

const [cmd, split, arg] = process.argv.slice(2)
const {
  data: { model, priors, fields },
  ids,
  answer,
  ref,
  vector,
} = panel(split)
const fit = {
  q33: load('allocation/' + split + '.json').fit.full,
  q34: load('contrast/' + split + '-fit.json').full,
  w: load('attainment/' + split + '-fit.json').w,
}
const views = [1, 2, 3].map((k) =>
  load('allocation/view' + k + '.json').f32le.map((s) => {
    const b = Buffer.from(s, 'base64')
    return Float32Array.from({ length: 1024 }, (_, i) => b.readFloatLE(4 * i))
  }),
)
const { query } = profiles(ref, views, model),
  ctx = neighborhood(ref, model)
const build = (v, p) => ({ ...query(v, p), context: ctx(v) })
if (cmd === 'verify') {
  const { fitVerifier, verify } = await import('./corroborate-fit.mjs')
  const verifier = fitVerifier(ref, views)
  const items = ids.map((id, i) => build(vector(id), priors[i]))
  function predictions(trace) {
    const histories = items.map(() => [])
    for (const [i, id] of trace) histories[i].push(id)
    return items.map((item, i) => verify(item, histories[i], verifier))
  }
  const result = {
    fit: verifier,
    q35: predictions(load('attainment/' + split + '.json').main),
    pair: predictions(load('corroboration/' + split + '-pair.json')),
  }
  writeFileSync(
    new URL(
      '../../papers/data/rbf-field/corroboration/' + split + '-verifier.json',
      import.meta.url,
    ),
    JSON.stringify(result) + '\n',
  )
  console.log(split, verifier.n, 'reference examples')
} else if (cmd === 'freeze') {
  if (!['pair', 'shift', 'priced', 'single', 'marginal'].includes(arg))
    throw Error('unknown study')
  const items = ids.map((id, i) => build(vector(id), priors[i]))
  const read =
    arg === 'shift' ? (i, j) => answer((i + 1) % items.length, j) : answer
  const result = schedule(
    items,
    fit,
    read,
    ['single', 'marginal'].includes(arg) ? arg : 'pair',
    705,
    arg === 'priced' ? price : 0,
  )
  writeFileSync(
    new URL(
      '../../papers/data/rbf-field/corroboration/' +
        split +
        '-' +
        arg +
        '.json',
      import.meta.url,
    ),
    JSON.stringify(result) + '\n',
  )
  console.log(split, arg, result.length)
} else if (cmd === 'request') {
  const obj = JSON.parse(readFileSync(arg))
  const { vector: v, history = [] } = obj
  if (
    Object.keys(obj).some((k) => !['vector', 'history'].includes(k)) ||
    !Array.isArray(v) ||
    v.length !== 1024 ||
    !v.every(Number.isFinite) ||
    !Array.isArray(history)
  )
    throw Error('bad request')
  const item = build(Float32Array.from(v)),
    s = session(item, fit, 'pair', price)
  for (const row of history) {
    if (
      !Array.isArray(row) ||
      row.length !== 2 ||
      !s.next ||
      s.next.score <= price ||
      row[0] !== fields[s.next.j][0]
    )
      throw Error('history is off policy')
    s.buy(s.next.j, row[1])
  }
  const { a, rival, h, keep } = s.decision
  const o = s.next,
    label = (id) => [fields[Math.abs(id) - 1][0], id > 0]
  const { audit } = await import('./corroborate-audit.mjs')
  console.log(
    JSON.stringify(
      {
        advisory: true,
        verified: false,
        group: model.classes[a],
        rival: model.classes[rival],
        paid: h.length,
        kept: keep.map(label),
        evidence: audit(item, h, a, rival, keep),
        next: o && o.score > price ? fields[o.j] : null,
        price,
        offer: o && {
          gain: o.gain,
          expectedSpend: o.spend,
          contingent: o.next.map((k) => (k === null ? null : fields[k])),
        },
      },
      null,
      2,
    ),
  )
} else throw Error('use freeze or request')
