// Reference-only scale sensitivity. Never used to choose a held-out vote.
import assert from 'node:assert/strict'
import {inflateSync} from 'node:zlib'
import {writeFileSync} from 'node:fs'
import {load} from './fusion-study.mjs'
import {panel} from './retain-data.mjs'
import {range} from './retain-fit.mjs'
import {learn} from './alphabet-kernel.mjs'

function audit(split) {
  const {ref,ids}=panel(split),refs=range(872).filter(i=>!ids.includes(i))
  const old=inflateSync(Buffer.from(load('quaternary/reference.json').data,'base64'))
  const rows=ref.map((r,k)=>({...r,raw:range(76).map(j=>{
    const at=4*(refs[k]*76+j),lv=old.readUInt16LE(at+2)
    return [old.readUInt16LE(at),lv===65535?-1:lv]
  })}))
  const standardized=[]
  const primary=learn(rows,(j,t,s)=>{
    if (!standardized[j]||s>standardized[j].s+1e-12) standardized[j]={q:t.q,w:t.w,s}
  })
  assert.deepEqual(primary,load('alphabet/'+split+'-rules.json').rules)
  const counts=arr=>[2,4,8].map(q=>arr.filter(t=>t.q===q).length)
  return {primary:counts(primary.map(r=>r.adaptive)),normalized:counts(standardized),
    changes:standardized.filter((r,j)=>r.q!==primary[j].adaptive.q).length,
    fields:standardized.map(t=>[t.q,t.w,+t.s.toFixed(8)])}
}
const result={original:audit('original'),reverse:audit('reverse')}
if (process.argv[2]==='save') writeFileSync(new URL('../../papers/data/rbf-field/alphabet/sensitivity.json',import.meta.url),JSON.stringify(result)+'\n')
else if (process.argv[2]==='check') assert.deepEqual(result,load('alphabet/sensitivity.json'))
else throw Error('expected save or check')
for (const {fields,...x} of Object.values(result)) console.log(x)
