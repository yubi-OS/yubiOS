// Retrospective Q28 sensitivity audit. Never imported by either decision reader.
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'
import {prepare} from './adaptive-study.mjs'
import {start, observe, winner} from './adaptive.mjs'

const independent = process.argv[2] === '--independent'
assert.ok(process.argv.length <= 3 && [undefined,'--independent','--check'].includes(process.argv[2]),
  'expected --independent, --check or no arguments')
const root = new URL('../../papers/data/rbf-field/',import.meta.url)
const read = file => readFileSync(new URL(file,root))
const load = file => JSON.parse(read(file))
const traces = load('adaptive/original-primary.json')
const modes = ['greedy','two','long']
const occ = load('repair/occupations.json'), skills = load('transitions/skills.json')
const raw = read('repair/vectors.f32')
const receipt = load('repair/receipt.json')
const digest = bytes => createHash('sha256').update(bytes).digest('hex')
assert.equal(digest(raw),receipt.sha256)
assert.equal(digest(read('repair/occupations.json')),receipt.manifest_sha256)
const vectors = Float32Array.from({length:raw.length/4}, (_,i) => raw.readFloatLE(4*i))
const {model,ids,priors} = prepare(occ,skills,vectors)
const rows = load('reachability/diagnostics.json').mixed.witnesses
const gold = ids.map(i => model.classes.indexOf(occ.rows[i][0].slice(0,2)))
assert.deepEqual(rows.map(r => r.id), priors.flatMap((p,i) => winner(p) === gold[i] ? [] : [i]))
const original = independent ? ['skills','activities'].map(p => load('reachability/'+p+'-paths.json')) : []
const bits = ids.map(i => skills.rows[i][1]+occ.rows[i][3])
const bit = (i,j) => bits[i][j] === '1'
const like = (i,j,rates) => rates[j].map(v => bit(i,j) ? v : 1-v)

// Disclose every recorded answer here, including fields the policy never bought.
const cases = rows.map(({id:i,title}) => {
  assert.equal(occ.rows[ids[i]][1],title)
  assert.match(bits[i],/^[01]{76}$/)
  const blocks = []
  model.mate.forEach((mate,j) => {
    const k = independent ? -1 : mate
    if (k >= 0 && k < j) return
    const first = like(i,j,model.rates)
    const block = [[[j],first]]
    if (k >= 0) {
      const next = observe(start(model,priors[i]),j,bit(i,j))
      const both = like(i,k,next.rates).map((v,c) => v*first[c])
      block.push([[k],like(i,k,model.rates)],[[j,k],both])
    }
    blocks.push(block)
  })
  const purchased = independent ? [] : modes.map(mode =>
    traces[mode].paths[i].map(([signed]) => {
      const j = Math.abs(signed)-1
      assert.equal(signed>0,bit(i,j))
      return j
    }))
  return [priors[i],gold[i],blocks,purchased]
})
const solver = fileURLToPath(new URL('./reach_blocks.py',import.meta.url))
const paths = JSON.parse(execFileSync('python3',[solver],{input:JSON.stringify(cases)}))
assert.equal(paths.length,rows.length)
const cost = p => p === null ? Infinity : p.length
const report = rows.map(({id:i,title,cost:old,separate,indices},n) => {
  const [both,skillsOnly,activitiesOnly] = paths[n]
  function replay(path,paired=!independent) {
    let s = start(model,priors[i],paired)
    for (const j of path) s = observe(s,j,bit(i,j))
    return winner(s.p) === gold[i]
  }
  if (indices) assert.ok(replay(indices,false))
  if (independent) {
    assert.equal(cost(both),old ?? Infinity)
    original.forEach((bank,j) => assert.equal(cost(paths[n][j+1]),cost(bank[i][gold[i]])))
  }
  for (const path of paths[n]) if (path) {
    assert.ok(replay(path))
    assert.ok(replay([...path].reverse()))
  }
  assert.ok(skillsOnly?.every(j => j < 35) ?? true)
  assert.ok(activitiesOnly?.every(j => j >= 35) ?? true)
  assert.ok(cost(both) <= Math.min(cost(skillsOnly),cost(activitiesOnly)))
  const restricted = {}
  if (!independent) modes.forEach((mode,t) => {
    const paid = cases[n][3][t], subset = paths[n][3+t]
    assert.ok(cost(subset) >= cost(both))
    if (subset) assert.ok(subset.every(j => paid.includes(j)))
    const terminal = replay(paid)
    assert.equal(terminal,traces[mode].final[i] === model.classes[gold[i]])
    const visited = paid.some((_,j) => replay(paid.slice(0,j+1)))
    assert.ok(!visited || subset)
    restricted[mode] = {spent:paid.length,visited,terminal,subset}
  })
  return {id:i,title,old,oldMixedOnly:old !== null && separate.every(x => x === null),
    oldStillWins:indices && replay(indices),both,skillsOnly,activitiesOnly,restricted}
})
// Equal-cost minimizers may differ, so compare costs and decisions across replays.
const count = fn => report.filter(fn).length
const summary = {
  law:independent ? 'independent' : 'paired',
  baseline:ids.length-rows.length,
  reachableErrors:count(r => r.both),
  within22:count(r => cost(r.both)<=22),
  mixedOnly:count(r => r.both && !r.skillsOnly && !r.activitiesOnly),
  oldMixedRetained:count(r => r.oldMixedOnly && r.oldStillWins),
  oldMixedWithin22:count(r => r.oldMixedOnly && cost(r.both)<=22)
}
if (!independent) for (const mode of modes) {
  const paid = r => r.restricted[mode]
  summary[mode] = {
    enough:count(r => paid(r).spent >= cost(r.both)),
    subset:count(r => paid(r).subset),
    visited:count(r => paid(r).visited),
    terminal:count(r => paid(r).terminal),
    oldMixedEnough:count(r => r.oldMixedOnly && paid(r).spent >= cost(r.both)),
    oldMixedSubset:count(r => r.oldMixedOnly && paid(r).subset)
  }
}
if (!independent && process.argv[2] === '--check') {
  const saved = load('reachability/paired.json')
  const costs = rows => rows.map(r => [r.id,r.title,r.old,r.oldMixedOnly,r.oldStillWins,
    cost(r.both),cost(r.skillsOnly),cost(r.activitiesOnly),...modes.map(m => {
      const {spent,visited,terminal,subset} = r.restricted[m]
      return [spent,visited,terminal,cost(subset)]
    })])
  assert.deepEqual(summary,saved.summary)
  assert.deepEqual(costs(report),costs(saved.rows))
  console.log('Paired costs and purchased subsets verified')
} else {
  // Keep each title's choices on a single line for inspection and diffs.
  console.log('{\n  "summary": '+JSON.stringify(summary)+',\n  "rows": [\n'+
    report.map(row => '    '+JSON.stringify(row)).join(',\n')+'\n  ]\n}')
}
