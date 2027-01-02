import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {load} from './fusion-study.mjs'
import {panel} from './retain-data.mjs'
import {train,profiles,base,contrast,project,blend} from './contrast-fit.mjs'
import {range,field,dot} from './retain-fit.mjs'
import {winner} from './adaptive.mjs'
import {vote,candidates} from './retain.mjs'
import {approach} from './allocate-policy.mjs'

const [cmd,split,mode,index]=process.argv.slice(2)
const {data:{model,priors,fields},ids,answer,ref,vector}=panel(split)
const anchors=load('allocation/anchors.json')
assert.deepEqual(anchors.map(x=>x[0]),model.classes)
const views=[1,2,3].map(k=>{
  const a=load('allocation/view'+k+'.json')
  assert.equal(a.column,k)
  assert.equal(a.f32le.length,22)
  return a.f32le.map(s=>{
    const b=Buffer.from(s,'base64')
    assert.equal(b.length,4096)
    return Float32Array.from({length:1024},(_,i)=>b.readFloatLE(4*i))
  })
})
const file='contrast/'+split
const save=(suffix,x)=>writeFileSync(new URL('../../papers/data/rbf-field/'+file+suffix+'.json',import.meta.url),JSON.stringify(x)+'\n')
if (cmd==='train') {
  save('-fit',train(ref,views))
} else {
  if (!['freeze','inspect'].includes(cmd)) throw Error('expected train, freeze or inspect')
  const fit=load(file+'-fit.json'), q=load('allocation/'+split+'.json')
  const {query,catalog}=profiles(ref,views,model)
  const paid=priors.map(p=>[[],winner(p),[]])
  for (const [i,id,a,w] of q.main.slice(0,705)) {
    assert.equal(answer(i,field(id)),id>0)
    paid[i][0].push(id)
    paid[i][1]=a
    paid[i][2]=w
  }
  function predict(i,budget) {
    const item=query(vector(ids[i]),priors[i])
    const [h,old,keep]=budget==='paid'?paid[i]:
      [range(76).map(j=>(j+1)*(answer(i,j)?1:-1)),...q.full[i]]
    assert.equal(new Set(h.map(field)).size,h.length)
    assert.deepEqual(keep,h.filter(t=>keep.includes(t)))
    assert.equal(vote(item,keep),old)
    const X=base(item,h), scores=X.map(v=>dot(v,q.fit.full))
    const order=range(scores.length).sort((a,b)=>scores[b]-scores[a])
    if (budget==='full') assert.equal(order[0],q.full[i][3])
    const trio=order.slice(0,3), prior=trio.map(c=>scores[c]), pair=contrast(item,h,X)
    const raw=project(trio,pair,fit.full), main=blend(prior,raw)
    const results=[main,raw,...[fit.noProfile,fit.noGeometry].map(w=>blend(prior,project(trio,pair,w)))]
    const map=h.length<=22?candidates(item,h):new Map([[winner(item.p),[]],[vote(item,h),h]])
    map.set(old,keep)
    for (const t of trio) if (!map.has(t)) {
      const {path}=approach(item,h,t), w=h.filter(id=>path.includes(id))
      if (vote(item,w)===t) map.set(t,w)
    }
    for (const [t,w] of map) {
      assert.deepEqual(w,h.filter(id=>w.includes(id)))
      assert.equal(vote(item,w),t)
    }
    const choices=results.map(z=>trio[winner(z)])
    // Condition on the original trio, even if the ablated reader would re-rank it.
    function margin(sub) {
      const V=base(item,sub)
      const logits=blend(trio.map(c=>dot(V[c],q.fit.full)),project(trio,contrast(item,sub,V),fit.full))
      return logits[0]-logits[1]
    }
    const d=main[0]-main[1]
    const singles=h.map(id=>[id,d-margin(h.filter(t=>t!==id))]).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]))
    const pairs=[]
    for (const [k,[a,da]] of singles.slice(0,6).entries())
      for (const [b,db] of singles.slice(k+1,6)) {
        const effect=d-margin(h.filter(t=>t!==a&&t!==b))
        pairs.push([a,b,effect,da+db-effect])
      }
    pairs.sort((a,b)=>Math.abs(b[2])-Math.abs(a[2]))
    const reversal=e=>(d>=0)!==(d-e>=0)
    const summary=[singles.length,singles.filter(t=>reversal(t[1])).length,
      pairs.length,pairs.filter(t=>reversal(t[2])).length,
      pairs.filter(([a,b,e])=>reversal(e)&&![a,b].some(id=>reversal(singles.find(t=>t[0]===id)[1]))).length,
      Math.max(0,...pairs.map(t=>Math.abs(t[3])))]
    const round=x=>{assert.ok(Number.isFinite(x));return +x.toFixed(7)}
    if (cmd==='inspect') {
      const label=id=>[fields[field(id)][1],id>0]
      return {i,budget,candidates:trio.map(c=>anchors[c].slice(0,2)),prior,raw,main,
        q33:anchors[old][1],proposed:anchors[choices[0]][1],accepted:anchors[map.has(choices[0])?choices[0]:old][1],
        margin:d,singles:singles.map(([id,e])=>[label(id),e]),
        pairs:pairs.map(([a,b,e,u])=>[label(a),label(b),e,u])}
    }
    return [order.slice(0,5),old,trio.map(t=>map.get(t)??null),choices,main.map(round),
      summary.map(round),singles.find(t=>t[1]>0)?.map(round)??null,
      singles.find(t=>t[1]<0)?.map(round)??null,pairs[0]?.map(round)??null,+(d>=0)]
  }
  if (cmd==='freeze') {
    const paidRows=ids.map((_,i)=>predict(i,'paid'))
    save('',{catalog,paid:paidRows,full:ids.map((_,i)=>predict(i,'full'))})
  } else {
    assert.ok(['paid','full'].includes(mode)&&ids[+index]!==undefined)
    console.log(JSON.stringify(predict(+index,mode),null,2))
  }
}
