// Q29 offline CLI. Node 20+, no packages, API keys or network required.
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {prepare,request,lock} from './adaptive-study.mjs'
import {score} from './adaptive-score.mjs'
import {auditStarts,refresh,prefixAudit} from './adaptive-audit.mjs'
import {tests} from './adaptive-tests.mjs'

const root = fileURLToPath(new URL('../../papers/data/rbf-field/',import.meta.url))
const raw = file => readFileSync(join(root,file))
const load = file => JSON.parse(raw(file))
const digest = buf => createHash('sha256').update(buf).digest('hex')
const floats = buf => Float32Array.from({length:buf.length/4}, (_,i) => buf.readFloatLE(4*i))
const receipt = load('repair/receipt.json')
const buf = raw('repair/vectors.f32')
assert.equal(digest(buf),receipt.sha256)
assert.equal(digest(raw('repair/occupations.json')),receipt.manifest_sha256)
const occ = load('repair/occupations.json'), skills = load('transitions/skills.json')
const vectors = floats(buf)
const [cmd,arg,policy] = process.argv.slice(2)
function save(file,obj) {
  writeFileSync(join(arg,file),JSON.stringify(obj,null,2)+'\n')
}
function verify(split,traces) {
  const primary = load('adaptive/'+split+'-primary.json')
  for (const name of ['stop','greedy','two','long']) {
    assert.deepEqual(traces[name],primary[name],split+' '+name+' changed')
  }
}
if (cmd === 'request' && arg) {
  const data = prepare(occ,skills,vectors)
  const item = JSON.parse(readFileSync(arg))
  console.log(JSON.stringify(request(data,item,policy ?? 'greedy'),null,2))
} else if (cmd === 'example' && arg) {
  const data = prepare(occ,skills,vectors)
  const i = data.ids.find(j => occ.rows[j][1]==='Nannies')
  writeFileSync(arg,JSON.stringify({vector:Array.from(vectors.subarray(1024*i,1024*(i+1)))})+'\n',{flag:'wx'})
} else if (cmd === 'check' || (cmd === 'replay' && arg)) {
  tests()
  if (cmd === 'replay') mkdirSync(arg,{recursive:true})
  const report = {}
  for (const reverse of [false,true]) {
    const split = reverse ? 'reverse' : 'original'
    const data = prepare(occ,skills,vectors,reverse)
    // No labels or answers enter the evaluation title priors. Blinding
    // held-out ratings must leave all fitted quantities unchanged.
    const masked = [occ,skills].map(o=>structuredClone(o))
    for (const i of data.ids) {
      masked[0].rows[i][3] = '0'.repeat(41)
      masked[1].rows[i][1] = '0'.repeat(35)
    }
    const other = prepare(...masked,vectors,reverse)
    assert.deepEqual(other.priors,data.priors)
    for (const key of ['classes','rates','mate','joint','conditional'])
      assert.deepEqual(other.model[key],data.model[key])
    const answer = (i,j) => {
      const id = data.ids[i]
      const bit = (skills.rows[id][1]+occ.rows[id][3])[j]
      if (bit !== '1' && bit !== '0') throw Error('missing answer')
      return bit==='1'
    }
    const traces = lock(data,answer)
    verify(split,traces)
    if (cmd === 'replay') save(split+'-paths.json',traces)
    const witnesses = reverse ? null : load('reachability/diagnostics.json').mixed.witnesses
    const result = score(data,answer,traces,occ,witnesses)
    result.starts = auditStarts(data,traces,occ)
    result.prefix = prefixAudit(data,traces,occ,result.mixedDetail?.map(r=>r.id))
    if (!reverse) {
      const meta = load('adaptive/refresh.json')
      const repeat = floats(Buffer.from(meta.data,'base64'))
      assert.deepEqual(meta.ids,[193,...result.mixedDetail.map(r=>r.id)])
      result.refresh = refresh(data,answer,traces,occ,vectors,meta,repeat)
    }
    report[split] = result
    console.log(split, result.comparison)
  }
  if (cmd === 'replay') save('results.json',report)
  else {
    assert.deepEqual(report,load('adaptive/results.json'))
    console.log('Q29 policy, labels, witnesses, refresh and both split results verified')
  }
} else throw Error('Use check, replay DIRECTORY, example NEW.json or request ITEM.json [greedy|two|long]')
