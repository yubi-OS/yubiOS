// Post-plan diagnostic. Score each next bit before disclosing it on a common trace.
import assert from 'node:assert/strict'
import {initial,forecast,update} from './fusion.mjs'
import {dataset,load} from './fusion-study.mjs'
import {winner} from './adaptive.mjs'

function audit(split) {
  const {data:{model,priors},ids,answer} = dataset(split)
  const {baseline,priced} = load('fusion/'+split+'.json')
  const rows = load('repair/occupations.json').rows
  const gold = ids.map(i=>rows[i][0].slice(0,2))
  const scores = {}
  for (const source of ['greedy','sphere']) {
    scores[source] = {}
    for (const mode of ['paired','profile','mean','sphere']) {
      let n = 0, brier = 0, conditional = 0, correct = 0
      const terminals = []
      for (const [i,path] of priced[source].paths.entries()) {
        let s = initial(model,priors[i],mode)
        for (const [signed] of path) {
          const j = Math.abs(signed)-1
          const f = forecast(s,j)
          const marginal = s.p.reduce((v,p,c)=>v+p*f[c],0)
          const z = answer(i,j)
          assert.equal(z,signed>0)
          brier += (marginal-z)**2
          // Select the true class column for scoring only.
          conditional += (f[model.classes.indexOf(gold[i])]-z)**2
          n++
          s = update(s,j,z,f)
        }
        const label = model.classes[winner(s.p)]
        terminals.push(label)
        correct += +(label===gold[i])
      }
      if (source===mode || (mode==='paired' && source==='greedy'))
        assert.deepEqual(terminals,priced[source].final)
      scores[source][mode] = {answers:n,marginalBrier:+(brier/n).toFixed(7),
        trueClassBrier:+(conditional/n).toFixed(7),correct}
    }
  }
  const changes = {gained:[],lost:[],initialZeroRecoveries:[],initialZeroHarms:[]}
  const {sphere,sphereOne} = priced
  for (const [i,g] of gold.entries()) {
    const before = sphereOne.final[i]===g, after = sphere.final[i]===g
    const prefix = sphere.paths[i].slice(0,sphereOne.paths[i].length)
    assert.deepEqual(prefix,sphereOne.paths[i])
    if (before!==after) changes[after?'gained':'lost'].push(i)
    if (sphere.zero.includes(i) && (baseline[i]===g)!==after)
      changes[after?'initialZeroRecoveries':'initialZeroHarms'].push(i)
  }
  return {scores,changes}
}
const report = {original:audit('original'),reverse:audit('reverse')}
if (process.argv[2]==='check') assert.deepEqual(report,load('fusion/diagnostic.json'))
else console.log(JSON.stringify(report,null,2))
