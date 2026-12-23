import {writeFileSync} from 'node:fs'
import {inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {dataset,load} from './fusion-study.mjs'
import {random,range,field} from './retain-fit.mjs'
import {vote} from './retain.mjs'
import {witness} from './paid-audit.mjs'
import {arms} from './alphabet-kernel.mjs'
const raw=inflateSync(Buffer.from(load('quaternary/delta.json').data,'base64'))
function audit(split) {
  const {ids,data:{model,priors}}=dataset(split),rows=load('repair/occupations.json').rows
  const frozen=load('quaternary/'+split+'.json')
  const indices=ids.filter(i=>raw.readUInt16LE(304*i)!==65535)
  assert.deepEqual(indices,frozen.eligible.map(i=>ids[i]))
  const minor=code=>code.slice(0,4)
  const ref=new Set(rows.flatMap(([c],i)=>ids.includes(i)?[]:[minor(c)]))
  const codes=indices.map(i=>rows[i][0]),y=codes.map(c=>model.classes.indexOf(c.slice(0,2)))
  const fam=codes.map(c=>c.slice(0,6)),groups=[...new Set(fam)],I=range(y.length)
  const items=frozen.eligible.map(i=>({model,p:priors[i]}))
  const masks={unseen:I.filter(i=>!ref.has(minor(codes[i]))),seen:I.filter(i=>ref.has(minor(codes[i]))),
    soc53:I.filter(i=>codes[i].startsWith('53')),soc13:I.filter(i=>codes[i].startsWith('13'))}
  const count=(v,ix=I)=>ix.filter(i=>v[i]===y[i]).length
  function compare(a,b) {
    const wins=I.filter(i=>a[i]===y[i]&&b[i]!==y[i]),losses=I.filter(i=>a[i]!==y[i]&&b[i]===y[i])
    const d=groups.map(()=>0),n=d.slice(),rng=random(380342)
    for (const i of I) {
      const j=groups.indexOf(fam[i])
      d[j]+=+(a[i]===y[i])-(b[i]===y[i])
      n[j]++
    }
    const boot=range(9999).map(()=>{
      let total=0,m=0
      for (let k=0;k<n.length;k++) {
        const j=Math.floor(rng()*n.length)
        total+=d[j];m+=n[j]
      }
      return total*100/m
    }).sort((x,z)=>x-z)
    return {wins,losses,ci95pp:[249,9748].map(k=>+boot[k].toFixed(5))}
  }
  assert.equal(frozen.order.length,705)
  const final=(mode,name)=>frozen[mode].choices.map(r=>r[name][1])
  const output={n:y.length,families:groups.length,title:count(items.map(t=>vote(t,[])))}
  for (const mode of ['paired','strict','full']) {
    const {history,choices}=frozen[mode],full=mode==='full',strict=mode==='strict'
    const ledger=I.map(()=>[])
    if (!full) for (const [step,[i,id]] of frozen.order.slice(0,strict?353:705).entries()) {
      const val=raw.readUInt16LE(indices[i]*304+field(id)*4+2)
      ledger[i].push([id,strict&&step===352?-2:val===65535?-1:+(val>=400)])
    }
    const symbols=[0,0,0,0],yes=I.map(()=>false)
    let missing=0
    for (const i of I) {
      const h=history[i],signed=h.map(t=>t[0])
      if (!full) assert.deepEqual(ledger[i],h)
      assert.equal(new Set(signed.map(field)).size,h.length)
      assert.ok(full?h.length===76:h.length<=22)
      for (const [id,l] of h) {
        const j=304*indices[i]+4*field(id)
        assert.equal(id>0,raw.readUInt16LE(j)>=300)
        const lv=raw.readUInt16LE(j+2)
        if (l===-2) continue
        assert.equal(l,lv===65535?-1:+(lv>=400))
        if (l===-1) missing++
        else symbols[2*+(id>0)+l]++
      }
      if (!full) yes[i]=witness(items[i],signed,y[i])!==null
      for (const [_,a,w] of Object.values(choices[i])) {
        assert.deepEqual(w,signed.filter(t=>w.includes(t)))
        assert.equal(vote(items[i],w),a)
        if (a===y[i]&&!full) assert.ok(yes[i])
      }
    }
    const result={asked:history.filter(h=>h.length).length,fields:history.flat().length,
      symbols,missing,attainable:full?null:yes.filter(Boolean).length,arms:{}}
    const {predictions,used}=load('alphabet/'+split+'-'+mode+'.json')
    assert.equal(predictions.length,I.length)
    assert.equal(used.quartile.reduce((a,b)=>a+b),symbols.reduce((a,b)=>a+b))
    assert.equal(Object.values(used.adaptive).flat().reduce((a,b)=>a+b),symbols.reduce((a,b)=>a+b))
    result.used=used
    const locked=name=>predictions.map(r=>r[name][1])
    const main=locked('adaptive'),fixed=locked('fixed')
    for (const name of arms) {
      let loss=0,blocked=0,saved=0
      const blockedRows=[],missedFeasible=[],noFields=[]
      for (const i of I) {
        const [first,a,w,z]=predictions[i][name],signed=history[i].map(t=>t[0])
        assert.equal(z.length,model.classes.length)
        assert.ok(z.every(Number.isSafeInteger))
        assert.equal(Math.max(...z),0)
        assert.equal(z[first],0)
        assert.deepEqual(w,signed.filter(t=>w.includes(t)))
        assert.equal(vote(items[i],w),a)
        if (a===y[i]&&!full) assert.ok(yes[i])
        loss+=Math.log(z.reduce((s,x)=>s+Math.exp(x/1e6),0))-z[y[i]]/1e6
        if (first===y[i]&&a!==y[i]) {
          blocked++
          blockedRows.push(i)
          if (!full&&yes[i]) missedFeasible.push(i)
        }
        if (!signed.length&&a!==fixed[i]) noFields.push(i)
        if (first!==y[i]&&a===y[i]) saved++
      }
      const a=locked(name),raw=count(predictions.map(r=>r[name][0]))
      assert.equal(raw-blocked+saved,count(a))
      result.arms[name]={raw,correct:count(a),blocked,saved,blockedRows,
        missedFeasible:full?null:missedFeasible,noFieldChangesVsFixed:noFields,loss:+(loss/y.length).toFixed(7),
        vsFixed:compare(a,fixed),adaptiveMinusArm:compare(main,a)}
    }
    for (const [key,name] of [['q35','q35'],['q37','main']]) {
      const a=final(mode,name)
      result.arms[key]={raw:count(choices.map(r=>r[name][0])),correct:count(a),
        adaptiveMinusArm:compare(main,a)}
    }
    result.strata=Object.fromEntries(Object.entries(masks).map(([k,ix])=>[k,{n:ix.length,
      fixed:count(fixed,ix),adaptive:count(main,ix),continuous:count(locked('continuous'),ix)}]))
    output[mode]=result
  }
  output.strictVs705IM=compare(load('alphabet/'+split+'-strict.json').predictions.map(r=>r.adaptive[1]),final('paired','q35'))
  return output
}
const results={original:audit('original'),reverse:audit('reverse')}
assert.equal(results.original.n+results.reverse.n,243)
results.pass=['original','reverse'].every(s=>results[s].paired.arms.adaptive.vsFixed.ci95pp[0]>0)
if (process.argv[2]==='save') writeFileSync(new URL('../../papers/data/rbf-field/alphabet/results.json',import.meta.url),JSON.stringify(results,null,2)+'\n')
else if (process.argv[2]==='check') assert.deepEqual(results,load('alphabet/results.json'))
else throw Error('expected save or check')
console.log('Q38 primary criterion',results.pass)
