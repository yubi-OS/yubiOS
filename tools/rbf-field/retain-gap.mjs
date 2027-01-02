// Post-lock diagnostic. The prior paired optimization is privileged information.
import {writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {panel} from './retain-data.mjs'
import {vote,read} from './retain.mjs'
import {load} from './fusion-study.mjs'
import {winner} from './adaptive.mjs'

const results=load('retention/results.json')
const rows=load('repair/occupations.json').rows
const paired=load('reachability/paired.json').rows
function audit(split) {
  const {ids,answer,title,vector,data:{priors,model}}=panel(split)
  const archive=load('retention/'+split+'.json'), metrics=results[split]
  const items=ids.map((j,i)=>title(vector(j),priors[i]))
  const truth=ids.map(i=>model.classes.indexOf(rows[i][0].slice(0,2)))
  const wrong=truth.flatMap((a,i)=>a===winner(priors[i])?[]:[i])
  const out={}
  if (split==='original') {
    assert.deepEqual(wrong,paired.map(r=>r.id))
    const cost=[]
    for (const {id:i,title:name,both} of paired) {
      assert.equal(name,rows[ids[i]][1])
      if (!both) continue
      const h=both.map(j=>(j+1)*(answer(i,j)?1:-1))
      assert.equal(vote(items[i],h),truth[i])
      cost.push(h.length)
    }
    for (const cap of [22,76]) {
      const sizes=cost.filter(n=>n<=cap)
      out['cap'+cap]={correct:metrics.base+sizes.length,checks:sizes.reduce((a,b)=>a+b,0)}
    }
  }
  for (const [arm,key] of [['main','mainAudit'],['cross','greedyAudit']]) {
    const paid=ids.map(()=>[]), final=priors.map(winner)
    for (const t of archive[arm]) {
      paid[t[0]].push(t[1])
      final[t[0]]=arm==='main'?t[3]:t[5]
    }
    const seen=new Set(metrics[key].witnesses.map(t=>t[0]))
    const counts={recovered:0,unavailable:0,notOffered:0,notSelected:0,harmed:0}
    const reasons={cap:0,zero:0,tooFew:0,wrongFields:0}
    const misses=[]
    for (const [i,y] of truth.entries()) {
      const h=paid[i],item=items[i]
      if (winner(item.p)===y) { counts.harmed+=+(final[i]!==y); continue }
      if (split==='original') {
        const solution=paired.find(t=>t.id===i).both
        if (seen.has(i)) assert.ok(solution && solution.length<=h.length)
        else if (!solution || solution.length>22) reasons.cap++
        else if (!h.length) reasons.zero++
        else if (h.length<solution.length) reasons.tooFew++
        else reasons.wrongFields++
      }
      if (!seen.has(i)) { counts.unavailable++; continue }
      let r,prev=[]
      for (let t=Math.min(10,h.length);t<=h.length;t++) {
        r=read(item,h.slice(0,t),archive.fit.coef,prev)
        prev=[...r.votes.values()]
      }
      const offered=arm==='main'?r.votes.has(y):r.all===y
      if (final[i]===y) counts.recovered++
      else {
        counts[offered?'notSelected':'notOffered']++
        misses.push([i,h.length,offered])
      }
    }
    assert.equal(metrics.base+counts.recovered-counts.harmed,metrics.controls[arm==='main'?'main':'greedy'].correct)
    out[arm]={counts,misses}
    if (split==='original') {
      assert.equal(Object.values(reasons).reduce((a,b)=>a+b),counts.unavailable)
      out[arm].reasons=reasons
    }
  }
  return out
}
const result={original:audit('original'),reverse:audit('reverse')}
if (process.argv[2]==='check') assert.deepEqual(result,load('retention/gap.json'))
else if (process.argv[2]==='score') writeFileSync(process.argv[3],JSON.stringify(result,null,2)+'\n',{flag:'wx'})
else throw Error('check | score NEW.json')
console.log(JSON.stringify(result))
