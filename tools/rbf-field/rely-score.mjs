// Q36b. Join outcomes after the probability and decision lock.
import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {dataset,load} from './fusion-study.mjs'
import {winner} from './adaptive.mjs'
import {vote} from './retain.mjs'
import {random,range,field} from './retain-fit.mjs'

const sum=x=>x.reduce((s,t)=>s+t,0)
const round=x=>+x.toFixed(7)
const names=['evidence','context','combined','simple']
const interval=v=>{
  assert.ok(v.every(Number.isFinite))
  v.sort((a,b)=>a-b)
  return [round(v[249]),round(v[9748])]
}
function auc(sorted,w) {
  let pos=0,neg=0,num=0
  for (let j=0;j<sorted.length;) {
    const score=sorted[j].score
    let plus=0,minus=0
    while (j<sorted.length&&sorted[j].score===score) {
      const t=sorted[j++]
      if (t.y===0) plus+=w[t.g]
      else minus+=w[t.g]
    }
    num+=plus*(neg+.5*minus)
    pos+=plus
    neg+=minus
  }
  return num/(neg*pos)
}

function audit(split) {
  const {ids,data:{model,priors},answer}=dataset(split)
  const occ=load('repair/occupations.json').rows
  const y=ids.map(i=>model.classes.indexOf(occ[i][0].slice(0,2)))
  const family=ids.map(i=>occ[i][0].slice(0,6)),groups=[...new Set(family)]
  const g=family.map(f=>groups.indexOf(f))
  const base=load('attainment/'+split+'.json').main
  const locked=load('reliability/'+split+'.json')
  const initial=priors.map(winner),old=initial.slice(),paid=ids.map(()=>[])
  const seq=Object.fromEntries(names.map(k=>[k,initial.map(a=>[a])]))
  const events=[]
  assert.equal(base.length,705)
  assert.equal(locked.length,705)
  for (const [step,[i,id,fixed,rolling]] of locked.entries()) {
    const [j,z,b,w]=base[step],a=old[i],h=paid[i]
    assert.deepEqual([i,id],[j,z])
    assert.ok(h.length<22&&!h.some(t=>field(t)===field(id)))
    assert.equal(id>0,answer(i,field(id)))
    h.push(id)
    const item={p:priors[i],model}
    assert.equal(vote(item,w),b)
    if (a!==b) events.push({i,g:g[i],y:y[i]===b?0:y[i]===a?1:2,fixed})
    for (const k of names) {
      const [c,path,p]=rolling[k],last=seq[k][i].at(-1)
      assert.deepEqual(h.filter(x=>path.includes(x)),path)
      assert.equal(vote(item,path),c)
      assert.equal(p===null,last===b)
      if (p&&p[0]!==p[1]) assert.equal(c,p[0]>p[1]?b:last)
      assert.ok(c===last||c===b)
      seq[k][i].push(c)
      assert.equal(!!fixed[k],a!==b)
      if (a!==b) {
        const v=fixed[k]
        assert.ok(Math.abs(sum(v.slice(0,3))-1)<1e-7)
        if (v[0]!==v[1]) assert.equal(v[3],+(v[0]>v[1]))
      }
    }
    old[i]=b
  }
  const select=f=>range(ids.length).filter(i=>f(i,y[i]))
  const correct=select((i,t)=>old[i]===t).length
  const q36=load('memory/results.json')[split]
  assert.equal(correct,q36.arms.q35.correct)
  const counts=[0,1,2].map(k=>events.filter(e=>e.y===k).length)
  assert.deepEqual(counts,Object.values(q36.arms.q35.transitions))
  const lost=q36.cases.map(r=>r.i)
  const arms={},orders={},bs={},delta={}
  const G=range(groups.length),ones=G.map(()=>1)
  const size=G.map(()=>0),nEvents=G.map(()=>0)
  g.forEach(j=>size[j]++)
  events.forEach(e=>nEvents[e.g]++)
  for (const k of names) {
    const accepted=[0,0,0]
    bs[k]=G.map(()=>0)
    for (const e of events) {
      const p=e.fixed[k]
      accepted[e.y]+=p[3]
      bs[k][e.g]+=sum([0,1,2].map(j=>(p[j]- +(j===e.y))**2))
    }
    orders[k]=events.filter(e=>e.y!==2).map(e=>({y:e.y,g:e.g,score:e.fixed[k][0]-e.fixed[k][1]}))
      .sort((a,b)=>a.score-b.score)
    const v=seq[k].map(r=>r.at(-1))
    const wins=select((i,t)=>old[i]!==t&&v[i]===t),losses=select((i,t)=>old[i]===t&&v[i]!==t)
    delta[k]=G.map(()=>0)
    for (const i of wins) delta[k][g[i]]++
    for (const i of losses) delta[k][g[i]]--
    arms[k]={fixed:{accepted,avoided:counts[1]-accepted[1],denied:counts[0]-accepted[0],
      auc:round(auc(orders[k],ones)),brier:round(sum(bs[k])/events.length)},
      sequential:{correct:correct+wins.length-losses.length,wins,losses,
        repairs:select((i,t)=>initial[i]!==t&&v[i]===t).length,harms:select((i,t)=>initial[i]===t&&v[i]!==t).length,
        savedInitial:wins.filter(i=>initial[i]===y[i]),blocked:losses.filter(i=>initial[i]!==y[i]),
        rescued:lost.filter(i=>v[i]===y[i])}}
  }
  const rng=random(36342),aucs=[],briers=[],gains=[]
  const diff=G.map(j=>bs.combined[j]-bs.context[j])
  for (let b=0;b<9999;b++) {
    const w=G.map(()=>0)
    for (let i=0;i<G.length;i++) w[Math.floor(rng()*G.length)]++
    const total=v=>v.reduce((s,x,j)=>s+x*w[j],0)
    aucs.push(auc(orders.evidence,w))
    briers.push(total(diff)/total(nEvents))
    gains.push(100*total(delta.evidence)/total(size))
  }
  const cases=q36.cases.map(({i,title,group,first,q35})=>({i,title,group,first,q35,
    ...Object.fromEntries(names.map(k=>[k,seq[k][i].map(c=>model.classes[c])]))}))
  return {n:ids.length,families:G.length,correct,counts,arms,cases,
    evidenceAuc95:interval(aucs),brierDelta:round(sum(diff)/events.length),brierDelta95:interval(briers),
    evidenceGain95pp:interval(gains)}
}
const r={original:audit('original'),reverse:audit('reverse')}
const both=f=>[r.original,r.reverse].every(f)
r.passes={discrimination:both(v=>v.evidenceAuc95[0]>.5),incremental:both(v=>v.brierDelta95[1]<0),
  recognition:both(v=>v.evidenceGain95pp[0]>0)}
if (process.argv[2]==='save') writeFileSync(new URL('../../papers/data/rbf-field/reliability/results.json',import.meta.url),JSON.stringify(r,null,2)+'\n')
else if (process.argv[2]==='check') assert.deepEqual(r,load('reliability/results.json'))
else throw Error('expected save or check')
console.log('Q36b criteria',r.passes)
