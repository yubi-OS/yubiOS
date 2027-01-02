import {choose} from './allocate-policy.mjs'
import {estimate} from './allocate-fit.mjs'
import {build,arms,encode} from './alphabet-kernel.mjs'
import {reader} from './allocate-fit.mjs'
import {range,dot,field} from './retain-fit.mjs'
import {vote} from './retain.mjs'
import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {inflateSync} from 'node:zlib'
import {load} from './fusion-study.mjs'
import {panel} from './retain-data.mjs'
import {train,design} from './alphabet-fit.mjs'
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
const level=(x)=>x===65535?-1:x
const rows=ref.map((r,k)=>({...r,raw:r.bits.map((b,j)=>{
  const v=old(refs[k],j,0)
  assert.equal(+(v>=300),b)
  return [v,level(old(refs[k],j,1))]
})}))
const file='alphabet/'+split
const save=(suffix,x)=>writeFileSync(new URL('../../papers/data/rbf-field/'+file+suffix+'.json',import.meta.url),JSON.stringify(x)+'\n')
if (cmd==='train') save('-fit',train(rows,views))
else if (cmd==='freeze') {
  const delta=fixture('delta')
  const q=load('quaternary/'+split+'.json')
  const {fit}=load(file+'-fit.json'),coef=load('allocation/'+split+'.json').fit.full
  const {title}=reader(ref,views,model),kernel=build(rows,model.classes)
  const items=q.eligible.map(i=>title(vector(ids[i]),priors[i]))
  save('-rules',{rules:kernel.rules,scale:kernel.scale})
  for (const mode of ['strict','paired','full']) {
    const {history,choices}=q[mode]
    const used={quartile:[0,0,0,0],adaptive:{2:[0,0],4:[0,0,0,0],8:Array(8).fill(0)}}
    const predictions=items.map((item,i)=>{
      const id=ids[q.eligible[i]]
      const h=history[i].map(([v,l])=>{
        const j=field(v),im=delta(id,j,0),lv=l===-2?-2:level(delta(id,j,1))
        assert.equal(v>0,im>=300)
        assert.equal(l,lv<0?lv:+(lv>=400))
        if (l>=0) {
          const r=kernel.rules[j],z=encode([im,lv],r)
          used.quartile[z.q]++
          used.adaptive[r.adaptive.q][z.adaptive]++
        }
        return [v,im,lv]
      })
      let signed=[],r
      const step=()=>{r=choose(item,signed,estimate(item,signed,coef),r?.map.values()??[])}
      if (mode==='full') {
        signed=h.map(x=>x[0])
        step()
      } else {
        step()
        for (const [v] of h) {signed.push(v);step()}
      }
      assert.deepEqual([r.a,r.keep],choices[i].q35.slice(1))
      const X=design(item,h,kernel),out={}
      for (const name of arms) {
        const z=X(name).map(row=>dot(row,fit[name]))
        assert.ok(z.every(Number.isFinite))
        const order=range(z.length).sort((a,b)=>z[b]-z[a])
        const a=order.find(c=>r.map.has(c)),w=r.map.get(a)
        assert.equal(vote(item,w),a)
        assert.deepEqual(w,signed.filter(x=>w.includes(x)))
        out[name]=[order[0],a,w,z.map(t=>Math.round((t-z[order[0]])*1e6))]
      }
      return out
    })
    save('-'+mode,{used,predictions})
  }
} else throw Error('expected train or freeze')
