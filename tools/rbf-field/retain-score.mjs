// Evaluation only. No import from the policy into the outer outcomes.
import {writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {panel} from './retain-data.mjs'
import {load} from './fusion-study.mjs'
import {winner,start,observe} from './adaptive.mjs'
import {field,prob,range,random} from './retain-fit.mjs'
import {vote,read} from './retain.mjs'

// Each future field contributes either nothing, a marginal likelihood,
// or a likelihood conditional on its purchased mate. Bound every rival
// separately. Relaxing joint feasibility can only loosen this upper bound.
function witness(item,h,y) {
  const {model:m,p}=item
  const bounds=[p.map(()=>0)]
  for (const id of h.slice().reverse()) {
    const j=field(id), k=m.mate[j], mate=h.find(t=>field(t)===k)
    const options=[m.rates[j]]
    if (mate) options.push(m.conditional[k][+(mate>0)])
    bounds.unshift(bounds[0].map((v,c)=>v+Math.max(0,...options.map(r=>
      Math.log(prob(r[y],id)/prob(r[c],id))))))
  }
  function search(s,i,path) {
    if (winner(s.p)===y) return path
    if (i===h.length || s.p.some((x,c)=>Math.log(s.p[y]/x)+bounds[i][c]<-1e-9)) return null
    const id=h[i]
    return search(s,i+1,path)??search(observe(s,field(id),id>0),i+1,[...path,id])
  }
  return search(start(m,p),0,[])
}

function study(split) {
  const {data,ids,answer,title,vector}=panel(split),{model,priors}=data
  const rows=load('repair/occupations.json').rows
  const q=load('retention/'+split+'.json')
  const gold=ids.map(i=>model.classes.indexOf(rows[i][0].slice(0,2)))
  const items=ids.map((j,i)=>title(vector(j),priors[i]))
  const fam=ids.map(i=>rows[i][0].slice(0,6)), groups=[...new Set(fam)]
  const base=priors.map(winner)
  const count=v=>v.filter((a,i)=>a===gold[i]).length
  function paired(x,y) {
    const diff=x.map((v,i)=>+(v===gold[i])-(y[i]===gold[i]))
    const g=groups.map(()=>0), n=g.slice(), rng=random(320342)
    fam.forEach((f,i)=>{const k=groups.indexOf(f);g[k]+=diff[i];n[k]++})
    const draws=range(9999).map(()=>{
      let s=0,d=0
      for (let j=0;j<g.length;j++) {
        const k=Math.floor(rng()*g.length)
        s+=g[k]
        d+=n[k]
      }
      return s/d
    }).sort((a,b)=>a-b)
    return {wins:diff.filter(t=>t>0).length,losses:diff.filter(t=>t<0).length,
      ci:[249,9748].map(j=>+draws[j].toFixed(6))}
  }
  const paths=()=>ids.map(()=>[])
  function collect(trace,k=3) {
    const seq=paths(),final=base.slice(),paid=paths(),keep=paths()
    for (const t of trace) {
      const [i,id,,a,w]=t
      assert.equal(id>0,answer(i,field(id)))
      assert.ok(paid[i].length<22&&!paid[i].some(u=>field(u)===field(id)))
      paid[i].push(id)
      assert.deepEqual(w,paid[i].filter(j=>w.includes(j)))
      assert.equal(vote(items[i],w),a)
      keep[i]=w
      final[i]=t[k]
      seq[i].push(t[k])
    }
    return {seq,final,paid,keep}
  }
  const arms={greedy:collect(q.cross,5),rerank:collect(q.cross),all:collect(q.main,5),
    prefix:collect(q.main,6),titleRank:collect(q.main,7),single:collect(q.single),main:collect(q.main)}
  const main=arms.main
  assert.equal(count(arms.greedy.final),split==='original'?309:265)
  function summary({seq,final,paid}) {
    const out={correct:count(final),checks:paid.flat().length,asked:paid.filter(h=>h.length).length,
      repairs:0,harms:0,otherChanges:0,lost:0}
    final.forEach((a,i)=>{
      const b=base[i],y=gold[i]
      out.repairs+=+(b!==y&&a===y)
      out.harms+=+(b===y&&a!==y)
      out.otherChanges+=+(b!==a&&b!==y&&a!==y)
      out.lost+=+(b!==y&&a!==y&&seq[i].includes(y))
    })
    assert.equal(out.correct,count(base)+out.repairs-out.harms)
    return out
  }
  function audit({paid,final}) {
    const outcomes={unasked:0,unreachable:0,missed:0,repaired:0},witnesses=[]
    paid.forEach((h,i)=>{
      const y=gold[i]
      if (base[i]===y) return
      if (!h.length) { outcomes.unasked++; return }
      const w=witness(items[i],h,y)
      if (h.length<=9) {
        const ok=range(1<<h.length).some(mask=>vote(items[i],h.filter((_,j)=>mask&(1<<j)))===y)
        assert.equal(!!w,ok)
      }
      assert.ok(w||final[i]!==y)
      if (w) {
        assert.equal(vote(items[i],w),y)
        witnesses.push([i,w])
        outcomes[final[i]===y?'repaired':'missed']++
      } else outcomes.unreachable++
    })
    return {ceiling:count(base)+witnesses.length,outcomes,witnesses}
  }
  const controls={},vs={}
  for (const [k,a] of Object.entries(arms)) {
    controls[k]=summary(a)
    vs[k]=paired(main.final,a.final)
  }
  const curve={}
  for (const b of [0,200,400,705,1400,3000]) curve[b]=summary(b===705?main:collect(q.extended.slice(0,b)))
  const shuffled=q.shuffled.map(s=>count(ids.map((_,i)=>model.classes.indexOf(s.slice(2*i,2*i+2)))))
  const nullTest={shuffled,p:(1+shuffled.filter(k=>k>=controls.main.correct).length)/(1+shuffled.length)}
  const retained={paid:main.paid.flat().length,kept:main.keep.flat().length,changed:0,
    nonPrefix:0,mixed:0,multi:0,needsSeveral:0,pairStarts:0,pairNext:0,reentered:0,examples:[]}
  const last=paths(), seen=paths(), planned=ids.map(()=>0)
  for (const [i,id,k,,keep] of q.main) {
    if (k) retained.pairStarts++
    if (planned[i]===Math.abs(id)) retained.pairNext++
    planned[i]=k
    retained.reentered+=keep.filter(j=>seen[i].includes(j)&&!last[i].includes(j)).length
    last[i]=keep
    seen[i].push(id)
  }
  // Delete from the vote or from the ledger, keeping the acquisition trace fixed.
  const interventions={kept:{n:0,voteChanged:0},omitted:{n:0},joint:{n:0}}
  for (const m of Object.values(interventions)) Object.assign(m,{changed:0,help:0,hurt:0})
  for (const [i,h] of main.paid.entries()) if (h.length) {
    const a=main.final[i], y=gold[i], k=main.keep[i], item=items[i]
    const repick=sub=>{
      let prev=[],r
      for (let t=Math.min(10,sub.length);t<=sub.length;t++) {
        r=read(item,sub.slice(0,t),q.fit.coef,prev)
        prev=[...r.votes.values()]
      }
      return r.a
    }
    assert.equal(repick(h),a)
    const nonPrefix=k.some((t,j)=>t!==h[j])
    retained.nonPrefix+=+nonPrefix
    retained.changed+=+(a!==base[i])
    retained.mixed+=+(k.some(j=>field(j)<35)&&k.some(j=>field(j)>=35))
    retained.multi+=+(k.length>=2)
    retained.needsSeveral+=+(a!==base[i] && h.every(j=>vote(item,[j])!==a))
    if (a!==arms.greedy.final[i] || (nonPrefix && a===y))
      retained.examples.push([i,y,base[i],arms.greedy.final[i],arms.all.final[i],a,h,k])
    const record=(m,b)=>{
      m.n++
      m.changed+=+(b!==a)
      m.help+=+(b===y&&a!==y)
      m.hurt+=+(b!==y&&a===y)
    }
    for (const id of h) {
      const m=k.includes(id)?interventions.kept:interventions.omitted
      if (k.includes(id)) m.voteChanged+=+(vote(item,k.filter(t=>t!==id))!==a)
      record(m,repick(h.filter(t=>t!==id)))
    }
    if (k.length>=2) record(interventions.joint,repick(h.filter(t=>!k.includes(t))))
  }
  return {n:ids.length,families:groups.length,base:count(base),controls,vs,curve,nullTest,
    mainAudit:audit(arms.main),greedyAudit:audit(arms.greedy),retained,interventions}
}
const out={original:study('original'),reverse:study('reverse')}
if (process.argv[2]==='score') writeFileSync(process.argv[3],JSON.stringify(out,null,2)+'\n',{flag:'wx'})
else if (process.argv[2]==='check') assert.deepEqual(out,load('retention/results.json'))
else throw Error('score NEW.json | check')
console.log('Verified outcomes, attainable votes, interventions and family intervals')
