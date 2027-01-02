import assert from 'node:assert/strict'
import { dataset } from './fusion-study.mjs'
import { vote } from './retain.mjs'
import { blocks, minimum, audit } from './corroborate-audit.mjs'
import { schedule } from './corroborate.mjs'

for (const split of ['original', 'reverse']) {
  const {
    data: { model, priors },
    answer,
  } = dataset(split)
  const mates = model.mate.flatMap((k, j) => (k > j ? [j, k] : [])).slice(0, 8)
  assert.equal(mates.length, 8)
  for (let i = 0; i < 10; i++) {
    const item = { model, p: priors[i] }
    const h = mates.map((j) => (j + 1) * (answer(i, j) ? 1 : -1))
    if (i % 2) h.reverse()
    assert.equal(blocks(model, h).length, 4)
    const lengths = model.classes.map(() => null)
    for (let mask = 0; mask < 256; mask++) {
      const sub = h.filter((_, j) => mask & (1 << j)),
        a = vote(item, sub)
      lengths[a] = Math.min(lengths[a] ?? Infinity, sub.length)
    }
    for (const [c, n] of lengths.entries()) {
      const w = minimum(item, h, c)
      assert.equal(w?.length ?? null, n)
      if (w) assert.equal(vote(item, w), c)
    }
    const a = vote(item, h),
      b = (a + 1) % 22
    assert.equal(
      audit(item, h, a, b, h).corroborating.length === 2,
      audit(item, h, a, b, h).corroborated,
    )
    assert.throws(() => minimum(item, [h[0], -h[0]], a))
    assert.throws(() => minimum(item, h, a, [77]))
    assert.throws(() => audit(item, h, a, a, h))
  }
}
assert.throws(() => schedule([], {}, () => {}, 'pair', 1))
console.log('Checked all 256 subsets for 20 histories and all 22 classes')
