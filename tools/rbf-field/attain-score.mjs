// Outcome-side only. Never imported into an acquisition session.
import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {dataset,load} from './fusion-study.mjs'
import {winner} from './adaptive.mjs'
import {range,random,field} from './retain-fit.mjs'
import {vote} from './retain.mjs'
import {witness} from './paid-audit.mjs'

const sum=a=>a.reduce((s,x)=>s+x,0)
const round=x=>+x.toFixed(7)
function forecast(rows,index) {
  const p=rows.map(r=>r[index]),y=rows.map(r=>r[2]),n=p.length
  const pos=p.filter((_,i)=>y[i]),neg=p.filter((_,i)=>!y[i])
  const auc=pos.length&&neg.length?round(sum(pos.map(a=>sum(neg.map(b=>a>b?1:a===b?.5:0))))/(pos.length*neg.length)):null
  const sorted=range(n).sort((a,b)=>p[b]-p[a])
  return {predicted:round(sum(p)),observed:sum(y),brier:round(sum(p.map((v,i)=>(v-y[i])**2))/n),
    auc,top100:sum(sorted.slice(0,100).map(i=>y[i])),zero:p.filter(v=>!v).length}
}

function score(split) {
  const {data:{model,priors},ids,answer}=dataset(split)
  const occ=load('repair/occupations.json').rows
  const y=ids.map(i=>model.classes.indexOf(occ[i][0].slice(0,2)))
  const family=ids.map(i=>occ[i][0].slice(0,6)), groups=[...new Set(family)]
  const idx=family.map(g=>groups.indexOf(g))
  const items=priors.map(p=>({p,model})), initial=priors.map(winner)
  const count=f=>y.filter(f).length, correct=a=>y.map((t,i)=>+(t===a[i]))
  const base=correct(initial)
  function compare(x,z) {
    const rng=random(350342),sizes=groups.map(()=>0),delta=sizes.slice(),wins=[],losses=[]
    for (const [i,k] of idx.entries()) {
      sizes[k]++
      delta[k]+=x[i]-z[i]
      if (x[i]!==z[i]) (x[i]>z[i]?wins:losses).push(i)
    }
    const samples=range(9999).map(()=>{
      let d=0,n=0
      for (let j=0;j<groups.length;j++) {
        const k=Math.floor(rng()*groups.length)
        d+=delta[k];n+=sizes[k]
      }
      return d/n
    }).sort((a,b)=>a-b)
    return {net:sum(x)-sum(z),wins,losses,ci95pp:[249,9748].map(i=>round(100*samples[i]))}
  }

  function audit(trace,forecasting) {
    assert.equal(trace.length,705)
    const paid=ids.map(()=>[]),final=initial.slice(),available=base.slice(),first=[],events=[]
    let captured=0,onInitial=0,alreadyOpen=0
    for (const [k,[i,id,a,w,learned,native,partial,no,yes]] of trace.entries()) {
      const h=paid[i],t=y[i]
      assert.ok(h.length<22&&!h.some(v=>field(v)===field(id)))
      assert.equal(answer(i,field(id)),id>0)
      if (base[i]) onInitial++
      if (available[i]) alreadyOpen++
      h.push(id)
      assert.deepEqual(w,h.filter(v=>w.includes(v)))
      assert.equal(vote(items[i],w),a)
      final[i]=a
      const path=available[i]?null:witness(items[i],h,t)
      const event=+(path!==null)
      if (event) {
        assert.equal(vote(items[i],path),t)
        assert.ok(path.includes(id))
        available[i]=1
        first.push([i,k+1,h.length,id,path])
      }
      if (forecasting) {
        for (const p of [learned,native,partial]) assert.ok(p>=0&&p<=1)
        if ((id>0?yes:no).includes(t)) {assert.equal(event,1);captured++}
        events.push([learned,native,event])
      }
    }
    // Post-score check. Separate an unchosen witness from a correct vote subsequently lost.
    const seen=base.slice(),lost=[],never=[]
    for (const [i,,a] of trace) if (a===y[i]) seen[i]=1
    for (const [i] of first) if (final[i]!==y[i]) (seen[i]?lost:never).push(i)
    const ok=correct(final)
    assert.ok(ok.every((v,i)=>v<=available[i]))
    assert.equal(sum(available),sum(base)+first.length)
    const repairs=count((_,i)=>ok[i]&&!base[i]),harms=count((_,i)=>!ok[i]&&base[i])
    assert.equal(lost.length+never.length,first.length-repairs)
    const summary={lost,never,checks:sum(paid.map(h=>h.length)),asked:paid.filter(h=>h.length).length,
      atCap:paid.filter(h=>h.length===22).length,checksOnInitiallyCorrect:onInitial,
      checksAfterAttainable:alreadyOpen,newlyAttainable:first.length,attainable:sum(available),
      correct:sum(ok),repairs,harms,missedRepairs:first.length-repairs,paidGap:sum(available)-sum(ok),
      first,forecast:forecasting?{learned:forecast(events,0),rates:forecast(events,1),captured}:null}
    return {ok,paid,available,summary}
  }
  const q=load('allocation/'+split+'.json')
  const arms={q33:audit(q.main.slice(0,705),false)}
  assert.deepEqual([sum(arms.q33.available),sum(arms.q33.ok)],split==='original'?[342,323]:[305,282])
  const frozen=load('attainment/'+split+'.json')
  for (const name of ['main','rates','noPair']) arms[name]=audit(frozen[name],true)
  const contrasts={}
  for (const name of ['q33','rates','noPair']) {
    const other=arms[name],a=arms.main
    contrasts[name]={attainable:compare(a.available,other.available),correct:compare(a.ok,other.ok),
      shared:sum(a.paid.map((h,i)=>h.filter(id=>other.paid[i].includes(id)).length))}
  }
  // Match the realized number of checks on each title, then sample uniformly
  // without replacement. This post-lock diagnostic cannot set the schedule.
  const rng=random(35099)
  const ceilings=range(99).map(()=>{
    let total=sum(base)
    for (const [i,h] of arms.main.paid.entries()) if (!base[i]&&h.length) {
      const fields=range(76),sample=[]
      for (let k=0;k<h.length;k++) {
        const [j]=fields.splice(Math.floor(rng()*fields.length),1)
        sample.push((j+1)*(answer(i,j)?1:-1))
      }
      if (witness(items[i],sample,y[i])!==null) total++
    }
    return total
  })
  const ordered=ceilings.slice().sort((a,b)=>a-b)
  const matched={ceilings,mean:round(sum(ceilings)/99),min:ordered[0],median:ordered[49],max:ordered[98],
    atLeastMain:ceilings.filter(n=>n>=sum(arms.main.available)).length}
  return {n:ids.length,families:groups.length,initial:sum(base),matched,contrasts,
    arms:Object.fromEntries(Object.entries(arms).map(([k,v])=>[k,v.summary]))}
}

const results={original:score('original'),reverse:score('reverse')}
for (const k of ['attainable','correct']) results[k+'Pass']=['original','reverse'].every(
  s=>results[s].contrasts.q33[k].ci95pp[0]>0)
if (process.argv[2]==='save') writeFileSync(new URL('../../papers/data/rbf-field/attainment/results.json',import.meta.url),JSON.stringify(results)+'\n')
else if (process.argv[2]==='check') assert.deepEqual(results,load('attainment/results.json'))
else throw Error('expected save or check')
console.log('Two-direction criteria',results.attainablePass,results.correctPass)
