import {profiles} from './contrast-fit.mjs'
import {run} from './attain-policy.mjs'
import {neighborhood} from './attain-fit.mjs'
import {choose} from './allocate-policy.mjs'
import {estimate} from './allocate-fit.mjs'
import {build} from './four-kernel.mjs'
import {range,dot,field} from './retain-fit.mjs'
import {vote} from './retain.mjs'
import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {inflateSync} from 'node:zlib'
import {load} from './fusion-study.mjs'
import {panel} from './retain-data.mjs'
import {train,design,arms} from './four-fit.mjs'
const [cmd,split]=process.argv.slice(2)
const {data:{model,priors},ids,ref,vector}=panel(split)
const views=[1,2,3].map(k=>load('allocation/view'+k+'.json').f32le.map(s=>{
  const b=Buffer.from(s,'base64')
  return Float32Array.from({length:1024},(_,i)=>b.readFloatLE(4*i))
}))
function fixture(name) {
  const f=load('quaternary/'+name+'.json'),b=inflateSync(Buffer.from(f.data,'base64'))
  assert.equal(createHash('sha256').update(b).digest('hex'),f.sha256)
  assert.equal(b.length,872*76*4)
  return (i,j,k)=>b.readUInt16LE(4*(i*76+j)+2*k)
}
const old=fixture('reference')
const refs=Array.from({length:872},(_,i)=>i).filter(i=>!ids.includes(i))
function level(source,i,j) {
  const v=source(i,j,1)
  return v===65535?-1:+(v>=400)
}
const rows=ref.map((r,k)=>({...r,level:r.bits.map((b,j)=>{
  assert.equal(+(old(refs[k],j,0)>=300),b)
  return level(old,refs[k],j)
})}))
const file='quaternary/'+split
const save=(suffix,x)=>writeFileSync(new URL('../../papers/data/rbf-field/'+file+suffix+'.json',import.meta.url),JSON.stringify(x)+'\n')
if (cmd==='train') save('-fit',train(rows,views))
else if (cmd==='freeze') {
  const delta=fixture('delta')
  const eligible=ids.flatMap((id,i)=>delta(id,0,0)===65535?[]:[i])
  const {query}=profiles(ref,views,model),ctx=neighborhood(ref,model)
  const items=eligible.map(i=>{
    const v=vector(ids[i])
    return {...query(v,priors[i]),context:ctx(v)}
  })
  const fit={q33:load('allocation/'+split+'.json').fit.full,
    q34:load('contrast/'+split+'-fit.json').full,w:load('attainment/'+split+'-fit.json').w}
  const {fit:weights}=load(file+'-fit.json')
  const kernel=build(rows,model.classes)
  const im=(i,j)=>delta(ids[eligible[i]],j,0)>=300
  const lv=(i,j)=>level(delta,ids[eligible[i]],j)
  const ledger=run(items,fit,im,'main',705).map(r=>r.slice(0,4))
  const evaluate=(i,h,r)=>{
    const item=items[i],X=design(item,h,kernel),out={}
    for (const name of ['q35',...arms]) {
      const z=name==='q35'?r.q:X(name).map(row=>dot(row,weights[name]))
      if (!z.every(Number.isFinite)) throw Error('nonfinite')
      const order=range(z.length).sort((a,b)=>z[b]-z[a])
      const a=order.find(c=>r.map.has(c)),w=r.map.get(a)
      assert.equal(vote(item,w),a)
      assert.deepEqual(w,h.map(v=>v[0]).filter(id=>w.includes(id)))
      if (name==='q35') assert.equal(r.a,a)
      out[name]=[order[0],a,w]
    }
    return out
  }
  function read(item,h,last) {
    return choose(item,h,estimate(item,h,fit.q33),last?.map.values()??[])
  }
  function paid(limit,levels) {
    const history=items.map(()=>[]),states=items.map(item=>read(item,[]))
    for (const [k,[i,id,a,w]] of ledger.slice(0,limit).entries()) {
      const h=history[i]
      assert.ok(h.length<22&&!h.some(x=>field(x[0])===field(id)))
      h.push([id,k<levels?lv(i,field(id)):-2])
      const s=states[i]=read(items[i],h.map(v=>v[0]),states[i])
      assert.deepEqual([s.a,s.keep],[a,w])
    }
    return {history,choices:items.map((_,i)=>evaluate(i,history[i],states[i]))}
  }
  const strict=paid(353,352),paired=paid(705,705)
  const history=items.map((_,i)=>range(76).map(j=>[(j+1)*(im(i,j)?1:-1),lv(i,j)]))
  const full={history,choices:items.map((item,i)=>evaluate(i,history[i],read(item,history[i].map(v=>v[0]))))}
  save('',{eligible,order:ledger.map(([i,id])=>[i,id]),strict,paired,full})
} else throw Error('expected train or freeze')
