// The archived decisions are immutable inputs. Evaluation outcomes enter here.
import {writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {dataset,load} from './fusion-study.mjs'
import {winner} from './adaptive.mjs'
import {random,range,field} from './retain-fit.mjs'
import {vote} from './retain.mjs'
import {witness} from './paid-audit.mjs'

function evaluate(split) {
  const {data:{priors,model},ids,answer}=dataset(split)
  const rows=load('repair/occupations.json').rows
  const y=ids.map(i=>model.classes.indexOf(rows[i][0].slice(0,2)))
  const group=ids.map(i=>rows[i][0].slice(0,6))
  const families=[...new Set(group)]
  const base=priors.map(winner), count=v=>v.filter((a,i)=>a===y[i]).length
  const q=load('allocation/'+split+'.json')
  const prev=load('retention/'+split+'.json')
  const items=priors.map(p=>({model,p}))
  const pairedMin=split==='original'?new Map(load('reachability/paired.json').rows.map(r=>
    [r.id,r.both?.length??Infinity])):null

  function roll(trace) {
    const paid=ids.map(()=>[]), keep=ids.map(()=>[]), seq=ids.map(()=>[])
    const final=base.slice()
    for (const [i,id,a,w] of trace) {
      assert.ok(paid[i].length<22&&!paid[i].some(t=>field(t)===field(id)))
      assert.equal(id>0,answer(i,field(id)))
      paid[i].push(id)
      assert.deepEqual(w,paid[i].filter(t=>w.includes(t)))
      assert.equal(vote(items[i],w),a)
      final[i]=a
      seq[i].push(a)
      keep[i]=w
    }
    return {paid,keep,seq,final}
  }
  const ledger=ids.map(()=>[])
  const greedy=roll(prev.cross.map(([i,id,,,,a])=>{
    // Reconstruct the all-paid ledger in order, independent of Q32's selector.
    ledger[i].push(id)
    return [i,id,a,ledger[i].slice()]
  }))
  const arms={greedy,q32:roll(prev.main.map(([i,id,,a,w])=>[i,id,a,w])),rerank:roll(q.rerank),plain:roll(q.plain),
    rotated:roll(q.rotated),immediate:roll(q.immediate),main:roll(q.main.slice(0,705)),
    long:roll(q.main)}
  assert.deepEqual(q.rerank.map(t=>t.slice(0,2)),prev.main.map(t=>t.slice(0,2)))
  assert.equal(count(greedy.final),split==='original'?309:265)
  assert.equal(count(arms.q32.final),split==='original'?306:261)
  function compare(x,z) {
    const d=x.map((a,i)=>+(a===y[i])-(z[i]===y[i]))
    const delta=families.map(()=>0),size=delta.slice(),rng=random(330342)
    group.forEach((g,i)=>{const k=families.indexOf(g);delta[k]+=d[i];size[k]++})
    const draws=range(9999).map(()=>{
      let s=0,n=0
      for (let j=0;j<size.length;j++) {
        const k=Math.floor(size.length*rng())
        s+=delta[k]; n+=size[k]
      }
      return s/n
    }).sort((a,b)=>a-b)
    return {wins:d.filter(t=>t>0).length,losses:d.filter(t=>t<0).length,
      ci:[249,9748].map(i=>+draws[i].toFixed(6))}
  }
  function summary(final) {
    const repairs=final.filter((a,i)=>base[i]!==y[i]&&a===y[i]).length
    const harms=final.filter((a,i)=>base[i]===y[i]&&a!==y[i]).length
    assert.equal(count(final),count(base)+repairs-harms)
    return {correct:count(final),repairs,harms}
  }
  const outcomes={},comparisons={}
  for (const [name,r] of Object.entries(arms)) {
    outcomes[name]={...summary(r.final),paid:r.paid.flat().length,asked:r.paid.filter(h=>h.length).length,
      kept:r.keep.flat().length,lost:r.seq.filter((h,i)=>base[i]!==y[i]&&r.final[i]!==y[i]&&h.includes(y[i])).length}
    assert.equal(outcomes[name].paid,name==='long'?3000:705)
    if (!['main','long'].includes(name)) comparisons[name]=compare(arms.main.final,r.final)
  }
  const all={}
  for (const key of ['full','fullPlain']) {
    const f=q[key]
    assert.equal(f.length,ids.length)
    f.forEach(([a,w,raw],i)=>{
      const h=range(76).map(j=>(j+1)*(answer(i,j)?1:-1))
      assert.deepEqual(w,h.filter(id=>w.includes(id)))
      assert.equal(vote(items[i],w),a)
      assert.equal(vote(items[i],h),raw)
    })
    const final=f.map(t=>t[0])
    all[key]={...summary(final),checks:ids.length*76,
      agreeWith705:final.filter((a,i)=>a===arms.main.final[i]).length,
      vs705:compare(final,arms.main.final),
      voteEverything:count(f.map(t=>t[2])),unconstrainedDiagnostic:count(f.map(t=>t[3])),
      differentFromTop:f.filter(t=>t[0]!==t[3]).length}
  }
  function audit(r) {
    const d={blocked:0,untouched:0,short:0,wrongSet:0,missed:0,repaired:0}
    const witnesses=[],examples=[]
    r.paid.forEach((h,i)=>{
      if (base[i]===y[i]) return
      const w=witness(items[i],h,y[i])
      if (h.length<=8) {
        const possible=range(1<<h.length).some(mask=>vote(items[i],h.filter((_,k)=>mask&(1<<k)))===y[i])
        assert.equal(!!w,possible)
      }
      if (w) {
        assert.equal(vote(items[i],w),y[i])
        witnesses.push([i,w])
        if (r.final[i]===y[i]) d.repaired++
        else d.missed++
      } else {
        assert.notEqual(r.final[i],y[i])
        if (pairedMin&&pairedMin.get(i)>22) d.blocked++
        else if (!h.length) d.untouched++
        else if (pairedMin&&pairedMin.get(i)>h.length) d.short++
        else d.wrongSet++
      }
      if (r.final[i]===y[i] && arms.q32.final[i]!==y[i]) examples.push([i,h,r.keep[i]])
    })
    assert.equal(Object.values(d).reduce((s,t)=>s+t,0),ids.length-count(base))
    if (!pairedMin) {
      d.askedWithoutSolution=d.wrongSet
      delete d.blocked;delete d.short;delete d.wrongSet
    }
    return {attainable:count(base)+witnesses.length,d,witnesses,examples}
  }
  const audits={main:audit(arms.main),long:audit(arms.long)}
  const controls=q.main.slice(0,705)
  const progress={credited:controls.filter(t=>t[4]).length,
    zeroImmediate:controls.filter(t=>t[5]).length,
    zeroWithCredit:controls.filter(t=>t[4]&&t[5]).length}
  const trajectories=ids.map(()=>[])
  for (const [i,id,a,k,credit,zero] of controls)
    trajectories[i].push({id,a,k,credit,zero})
  const beganAtZero=trajectories.map(h=>h[0]?.zero&&h[0].credit)
  progress.startedWithBridge=beganAtZero.filter(Boolean).length
  progress.bridgeStartRepairs=arms.main.final.filter((a,i)=>beganAtZero[i]&&a===y[i]&&base[i]!==y[i]).length
  progress.bridgeStartHarms=arms.main.final.filter((a,i)=>beganAtZero[i]&&a!==y[i]&&base[i]===y[i]).length
  progress.requiresSeveral=arms.main.keep.filter((w,i)=>w.length>1&&
    arms.main.paid[i].every(id=>vote(items[i],[id])!==arms.main.final[i])).length
  return {n:ids.length,groups:families.length,initial:count(base),outcomes,comparisons,
    longVsGreedy:compare(arms.long.final,greedy.final),all,audits,progress}
}

const result={original:evaluate('original'),reverse:evaluate('reverse')}
if (process.argv[2]==='score') writeFileSync(process.argv[3],JSON.stringify(result,null,2)+'\n',{flag:'wx'})
else if (process.argv[2]==='check') assert.deepEqual(result,load('allocation/results.json'))
else throw Error('check | score NEW.json')
console.log('Q33 paid ledgers, votes, intervals and purchased-set bounds verified')
