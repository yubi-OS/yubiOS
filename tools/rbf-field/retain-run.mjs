import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {load,dataset,simulate} from './fusion-study.mjs'
import {bank,train,range,random} from './retain-fit.mjs'
import {read,session,run} from './retain.mjs'

const [cmd,split,out]=process.argv.slice(2)
const {data,answer,ids}=dataset(split)
const rows=load('repair/occupations.json').rows
const skills=load('transitions/skills.json').rows
const buf=readFileSync(new URL('../../papers/data/rbf-field/repair/vectors.f32',import.meta.url))
const vector=i=>Float32Array.from({length:1024},(_,k)=>buf.readFloatLE(4096*i+4*k))
const ref=rows.flatMap(([code,,,activities],i)=>ids.includes(i)?[]:[{
  vector:vector(i),label:code.slice(0,2),family:code.slice(0,6),
  bits:Array.from(skills[i][1]+activities,Number)
}])
const {title}=bank(ref,data.model)
const file='retention/'+split+'.json'
if (cmd==='request') {
  const item=JSON.parse(readFileSync(out))
  if (Object.keys(item).some(k=>!['vector','history'].includes(k)) ||
      !Array.isArray(item.vector)||item.vector.length!==1024||!item.vector.every(Number.isFinite)||
      ('history' in item&&!Array.isArray(item.history))) throw Error('expected CLS and optional history only')
  const s=session(title(Float32Array.from(item.vector)),load(file).fit.coef)
  for (const entry of item.history??[]) {
    if (!Array.isArray(entry)||entry.length!==2 || !s.offer ||
        entry[0]!==data.fields[s.offer.j][0]) throw Error('off-policy history')
    s.ask(entry[1])
  }
  const show=id=>[data.fields[Math.abs(id)-1][0],id>0]
  console.log(JSON.stringify({advisory:true,paid:s.history.length,group:data.model.classes[s.result.a],
    retained:s.result.keep.map(show),next:s.offer?data.fields[s.offer.j]:null,
    possiblePartner:s.offer?.k!=null?data.fields[s.offer.k]:null,
    estimatedGainPerBit:s.offer?.gain??0},null,2))
} else if (['freeze','check'].includes(cmd)) {
  const masked=dataset(split,true).data
  assert.deepEqual(masked.priors,data.priors)
  for (const k of ['classes','rates','conditional','mate','joint']) assert.deepEqual(masked.model[k],data.model[k])
  const fit=train(ref)
  const items=ids.map((j,i)=>title(vector(j),data.priors[i]))
  const old=load('fusion/'+split+'.json')
  const greedy=simulate(data,answer,'greedy',true)
  assert.deepEqual(greedy,old.pool.greedy)
  assert.equal(greedy.order.length,705)
  const h=items.map(()=>[]), prior=items.map(()=>[])
  const cross=greedy.order.map(i=>{
    const id=greedy.paths[i][h[i].length][0]
    h[i].push(id)
    const r=read(items[i],h[i],fit.coef,prior[i])
    prior[i]=[...r.votes.values()]
    assert.equal(r.all,greedy.paths[i][h[i].length-1][2])
    return [i,id,0,r.a,r.keep,r.all,r.prefix,r.title]
  })
  const main=run(items,fit.coef,answer,705)
  const single=run(items,fit.coef,answer,705,false)
  const extended=run(items,fit.coef,answer,3000)
  assert.deepEqual(main.slice(0,704),extended.slice(0,704))
  const shuffled=[]
  const rng=random(32032)
  for (let b=0;b<19;b++) {
    const order=range(ids.length)
    for (let i=order.length-1;i>0;i--) {
      const j=Math.floor(rng()*(i+1))
      ;[order[j],order[i]]=[order[i],order[j]]
    }
    const nullTrace=run(items,fit.coef,(i,j)=>answer(order[i],j),705)
    const final=old.baseline.slice()
    for (const [i,,,a] of nullTrace) final[i]=data.model.classes[a]
    shuffled.push(final.join(''))
  }
  const result={fit,main,cross,single,extended,shuffled}
  if (cmd==='freeze') writeFileSync(out,JSON.stringify(result)+'\n',{flag:'wx'})
  else assert.deepEqual(result,load(file))
  console.log(split,cmd,'verified',fit,'pair starts',main.filter(t=>t[2]).length)
} else throw Error('freeze SPLIT FILE | check SPLIT | request SPLIT ITEM.json')
