// Only this stage joins frozen decisions to held-out labels.
import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {load,dataset} from './fusion-study.mjs'
import {range,random} from './retain-fit.mjs'
import {vote} from './retain.mjs'
import {witness} from './paid-audit.mjs'
import {winner} from './adaptive.mjs'

function score(split) {
  const {data:{model,priors},ids}=dataset(split)
  const occ=load('repair/occupations.json').rows
  const q=load('allocation/'+split+'.json'), frozen=load('contrast/'+split+'.json')
  const y=ids.map(i=>model.classes.indexOf(occ[i][0].slice(0,2)))
  const families=ids.map(i=>occ[i][0].slice(0,6))
  const groups=[...new Set(families)]
  const count=fn=>y.filter(fn).length
  const paid=priors.map(()=>[]), old=priors.map(winner)
  for (const [i,id,a] of q.main.slice(0,705)) {paid[i].push(id);old[i]=a}
  function compare(pred,baseline,covered) {
    const delta=groups.map(()=>0), sizes=delta.slice(), rng=random(340342)
    const repairs=[], harms=[], lateral=[]
    y.forEach((t,i)=>{
      const k=groups.indexOf(families[i])
      sizes[k]++
      delta[k]+=+(pred[i]===t)-(baseline[i]===t)
      if (pred[i]!==baseline[i]) (pred[i]===t?repairs:baseline[i]===t?harms:lateral).push(i)
    })
    const dist=range(9999).map(()=>{
      let d=0,n=0
      for (let j=0;j<groups.length;j++) {
        const k=Math.floor(rng()*groups.length)
        d+=delta[k]; n+=sizes[k]
      }
      return d/n
    }).sort((a,b)=>a-b)
    const correct=count((t,i)=>t===pred[i])
    assert.equal(correct,count((t,i)=>baseline[i]===t)+repairs.length-harms.length)
    return {correct,inside:count((t,i)=>covered[i]&&t===pred[i]),repairs,harms,lateral,
      ci95pp:[249,9748].map(i=>+(100*dist[i]).toFixed(4))}
  }
  function panel(mode) {
    const rows=frozen[mode], rank=rows.map(r=>r[0][0]), vote33=rows.map(r=>r[1])
    assert.equal(rows.length,y.length)
    assert.deepEqual(vote33,mode==='full'?q.full.map(r=>r[0]):old)
    const covered=rows.map(([o],i)=>o.slice(0,3).includes(y[i]))
    const coverage=[1,2,3,5].map(k=>count((t,i)=>rows[i][0].slice(0,k).includes(t)))
    if (mode==='full') assert.equal(coverage[2],split==='original'?399:406)
    let witnessed=0
    const cuts=()=>({tests:0,flips:0,titles:0,helps:0,hurts:0,neither:0})
    const single=cuts(), pair=cuts(), jointOnly=cuts()
    let interaction=0,bothSigns=0
    for (const [i,[order,,paths,choices,,[n,s,m,b,j,u],pos,neg,,sign]] of rows.entries()) {
      const h=mode==='paid'?paid[i]:null
      assert.equal(n,h?.length??76)
      assert.equal(m,n<2?0:Math.min(6,n)*(Math.min(6,n)-1)/2)
      for (const [r,w] of paths.entries()) if (w!==null) {
        if (h) assert.deepEqual(w,h.filter(t=>w.includes(t)))
        assert.equal(vote({model,p:priors[i]},w),order[r])
        if (order[r]===y[i]) witnessed++
      }
      assert.ok(choices.every(t=>order.slice(0,3).includes(t)))
      if (pos&&neg) bothSigns++
      interaction+=u
      for (const [out,tests,k] of [[single,n,s],[pair,m,b],[jointOnly,m,j]]) {
        out.tests+=tests
        out.flips+=k
        if (k) out.titles++
        // Unit is one deletion experiment. A help means withholding improved the pair choice.
        if (order[sign]===y[i]) out.helps+=k
        else if (order[1-sign]===y[i]) out.hurts+=k
        else out.neither+=k
      }
    }
    const arms={}
    for (const [k,name] of ['blend','pair','noProfile','noGeometry'].entries()) {
      const raw=rows.map(r=>r[3][k])
      const final=rows.map(([o,a,w],i)=>w[o.indexOf(raw[i])]===null?a:raw[i])
      arms[name]={raw:compare(raw,rank,covered),vote:compare(final,vote33,covered),
        fallback:count((t,i)=>raw[i]!==final[i]),
        missedCorrect:count((t,i)=>raw[i]===t&&final[i]!==t)}
    }
    // Post-score diagnostic only. Never supply these target-dependent paths to the reader.
    let availability=null
    if (mode==='paid'||split==='original') {
      const paths=new Map(load('reachability/paired.json').rows.map(r=>[r.id,r.both]))
      const attainable=y.map((t,i)=>{
        const item={model,p:priors[i]}
        if (winner(item.p)===t) return true
        if (mode==='paid') return witness(item,paid[i],t)!==null
        assert.ok(paths.has(i))
        return paths.get(i)!=null
      })
      availability={total:attainable.filter(Boolean).length,
        inside:count((_,i)=>attainable[i]&&covered[i]),
        outside:count((_,i)=>attainable[i]&&!covered[i]),
        blockedInside:count((_,i)=>!attainable[i]&&covered[i]),
        blockedOutside:count((_,i)=>!attainable[i]&&!covered[i])}
      assert.ok(availability.inside>=witnessed)
      if (split==='original') assert.equal(availability.total,mode==='paid'?342:421)
    }
    return {coverage,witnessed,availability,q33:count((t,i)=>vote33[i]===t),
      q33Inside:count((t,i)=>covered[i]&&vote33[i]===t),arms,
      deletions:{single,pair,jointOnly,bothSigns,meanMaxInteraction:+(interaction/rows.length).toFixed(6)}}
  }
  return {n:y.length,families:groups.length,full:panel('full'),paid:panel('paid')}
}
const results={original:score('original'),reverse:score('reverse')}
for (const mode of ['full','paid']) results[mode+'Pass']=['original','reverse'].every(
  split=>results[split][mode].arms.blend.vote.ci95pp[0]>0)
if (process.argv[2]==='check') assert.deepEqual(results,load('contrast/results.json'))
else if (process.argv[2]==='save') writeFileSync(new URL('../../papers/data/rbf-field/contrast/results.json',import.meta.url),JSON.stringify(results,null,2)+'\n')
else throw Error('expected save or check')
console.log('Q34 two-direction passes',results.fullPass,results.paidPass)
