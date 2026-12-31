# Q8 · Nesting at equal resolution

At chord 1.134 the [original run](../live-schema-packing-2026-11-30.json)
has 2 native centres and 191 lensed centres among the same 404 references.
A finer cell counts as nested if its members all share a single coarser cell.
Singletons always pass. The original comparison therefore changes both
the chart and the opportunity for cells to cross a boundary.

## Match both centre counts

This retrospective check keeps the reference order, [greedy rule](../../../../tools/rbf-field/packing.mjs)
and nearest-centre assignments fixed. It varies the chord separately on each
chart. For each attainable count, take the first partition with that many
centres as the chord decreases from 2. A count can recur with a different
partition, so the first-occurrence rule matters.

| Coarse → fine centres | Native nested cells | Lensed nested cells |
|---|---:|---:|
| 16 → 32 | 10/32 | 1/32 |
| 32 → 64 | 34/64 | 19/64 |
| 64 → 128 | 84/128 | 83/128 |
| 128 → 256 | 230/256 | 238/256 |

For every integer $k$ from 2 to 202, compare $k$ to $2k$ when both counts
exist on both charts. Of 185 such comparisons the lens increased nesting
in 50, tied in 39 and decreased it in 96. These comparisons reuse references
and partitions. They describe sensitivity to resolution and do not provide
185 independent trials. The separate field test of association between
cells and ontology labels is unchanged.

The [pinned bank](../ASSETS.sha256) has the same ordered 658 term and
text pairs as the live study. It reproduces all 16 native centre counts
and 14 of 16 lensed counts. At indices 4 and 5, starting from zero, the
lensed recount gives 326 and 353 versus the published 327 and 354.
The matched counts above use the pinned float32 vectors. The slope
calculations below use the original counts.

## Sensitivity of the reported slopes

For the original chords $\varepsilon_j=1.4(0.9)^j$ with $0\le j<16$,
fit $\log N_j$ against $\log(1/\varepsilon_j)$ with an intercept.
The original filter excludes one centre and full saturation at 404.
It retains every count from 364 through 403, where at least 90% of
references are already centres. The lensed ladder ends at 403 four
times in a row.

| Chart | Rungs with $1<N<404$ | Rungs ≥90% full | Slope | $R^2$ | Slope below 90% full |
|---|---:|---:|---:|---:|---:|
| Native | 14 | 7 | 2.8366 | 0.5949 | 7.98 (7 rungs) |
| Lensed | 16 | 10 | 1.3208 | 0.4327 | 6.39 (6 rungs) |

The 90% cutoff illustrates how strongly the fit depends on the chosen
window. Neither window establishes an intrinsic dimension.

## Reproduce from the repository root

The loader checks the archive against its pinned digest. The sweep
starts at cosine threshold −1. Each rejected point has a largest cosine
to an earlier retained centre. The smallest of these maxima is the next
threshold where a rejection can change. Rebuilding there handles jumps
without assuming that greedy packing counts grow monotonically.

```sh
python3 tools/rbf-field/replay_assets.py --only width/bge-m3-bank.zip
node --input-type=module <<'JS'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {unit, lens, dot} from './tools/rbf-field/core.mjs'
import {packCentres} from './tools/rbf-field/packing.mjs'

const root = 'papers/data/rbf-field/'
const report = JSON.parse(readFileSync(root + 'live-schema-packing-2026-11-30.json'))
const read = name => execFileSync('unzip', ['-p', root + 'width/bge-m3-bank.zip', name],
                                  {maxBuffer: 4000000})
const rows = JSON.parse(read('rows.json')), buf = read('vectors.f32')
const input = JSON.stringify(rows.map(r => [r.term, r.text]))
assert.equal(createHash('sha256').update(input).digest('hex'), report.provenance.input_sha256)
const ref = rows.flatMap((r,i) => r.split === 'reference' ? [i] : [])
assert.equal(ref.length, 404)
const X = ref.map(i => unit(Array.from({length:1024}, (_,j) => buf.readFloatLE(4*(1024*i+j)))))
const ids = X.map((_,i) => i)
const chord = i => 1.4 * 0.9 ** i

function ladder(name, A) {
  const C = A.map(x => A.map(y => dot(x,y)))
  const counts = report[name].centres
  const replay = counts.map((_,i) => packCentres(C,ids,chord(i)).length)
  console.log(name, 'count differences', replay.flatMap((n,i) => n === counts[i] ? [] : [[i,n,counts[i]]]))
  for (const limit of [404, 0.90*404]) {
    const I = ids.slice(0,16).filter(i => counts[i]>1 && counts[i]<limit)
    const x = I.map(i => -Math.log(chord(i))), y = I.map(i => Math.log(counts[i]))
    const sum = v => v.reduce((a,b) => a+b,0)
    const cov = (a,b) => dot(a,b) - sum(a)*sum(b)/I.length
    console.log(name, limit, I.length, cov(x,y)/cov(x,x), cov(x,y)**2/(cov(x,x)*cov(y,y)))
  }
  const cells = new Map()
  for (let threshold = -1; threshold < 1;) {
    let next = 1
    const kept = []
    for (const i of ids) {
      const max = Math.max(-1,...kept.map(j => C[i][j]))
      if (max <= threshold) kept.push(i)
      else next = Math.min(next,max)
    }
    if (!cells.has(kept.length)) {
      const eps = Math.sqrt(2-threshold-next)
      assert.deepEqual(packCentres(C,ids,eps), kept)
      cells.set(kept.length,ids.map(i => kept.reduce((a,b) => C[i][a]<C[i][b] ? b : a)))
    }
    threshold = next
  }
  return cells
}
const charts = [ladder('native', X), ladder('lensed', lens(X,ids).Y)]
const totals = {higher:0, equal:0, lower:0}
for (let k = 2; k <= 202; k++) {
  if (!charts.every(c => c.has(k) && c.has(2*k))) continue
  const [a,b] = charts.map(c => {
    const parents = new Map()
    for (const i of ids) {
      const id = c.get(2*k)[i]
      if (!parents.has(id)) parents.set(id,new Set())
      parents.get(id).add(c.get(k)[i])
    }
    assert.equal(parents.size,2*k)
    return [...parents.values()].filter(s => s.size === 1).length
  })
  if ([16,32,64,128].includes(k)) console.log(k,2*k,a,b)
  totals[b>a ? 'higher' : b<a ? 'lower' : 'equal']++
}
console.log(totals)
JS
```
