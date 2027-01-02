import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {dataset,load,simulate} from './fusion-study.mjs'
import {request,modes} from './fusion.mjs'
import {winner} from './adaptive.mjs'
import {run,arms} from './adaptive-study.mjs'

const [cmd,arg,mode] = process.argv.slice(2)
if (cmd==='request') {
  const {data} = dataset('original')
  console.log(JSON.stringify(request(data,JSON.parse(readFileSync(arg)),mode),null,2))
} else if (['freeze','check'].includes(cmd)) {
  const {data,answer} = dataset(arg)
  const masked = dataset(arg,true).data
  assert.deepEqual(masked.priors,data.priors)
  for (const k of ['rates','profiles','mate','conditional','joint','classes'])
    assert.deepEqual(masked.model[k],data.model[k])
  const old = load('adaptive/'+arg+'-primary.json')
  const baseline = data.priors.map(p=>data.model.classes[winner(p)])
  assert.deepEqual(baseline,old.stop.final)
  const archive = {classes:data.model.classes,baseline,priced:{},pool:{}}
  for (const name of modes) {
    const t = simulate(data,answer,name)
    archive.priced[name] = t
    archive.pool[name] = simulate(data,answer,name,true)
    if (name==='greedy') {
      assert.deepEqual(t.final,old.greedy.final)
      assert.deepEqual(t.paths.map(p=>p.map(v=>v[0])),old.greedy.paths.map(p=>p.map(v=>v[0])))
      const ref = run(data,answer,['one',0,true,705])
      assert.deepEqual(archive.pool[name].order,ref.order)
      assert.deepEqual(archive.pool[name].final,ref.final)
    }
    console.error(arg,name,'complete')
  }
  if (cmd==='freeze') writeFileSync(mode,JSON.stringify(archive)+'\n',{flag:'wx'})
  else {
    assert.deepEqual(archive,load('fusion/'+arg+'.json'))
    for (const k of ['two','long']) assert.deepEqual(run(data,answer,arms[k]),old[k])
    console.log(arg,'locked decisions and Q29 verified')
  }
} else throw Error('request ITEM.json [MODE] | freeze SPLIT NEW.json | check SPLIT')
