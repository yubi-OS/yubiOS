import assert from 'node:assert/strict'
import {answerLaw} from './adaptive.mjs'
import {range,random} from './retain-fit.mjs'
import {vote,state} from './retain.mjs'
import {already,seeds,branch,propose,beliefs,session,run} from './attain-policy.mjs'
import {choose} from './allocate-policy.mjs'
import {neighborhood,probability} from './attain-fit.mjs'
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-10)
const rng=random(3512)
const randBits=()=>range(9).map(()=>+(rng()>.5))
const groups=range(4).map(()=>range(8).map(randBits))
const model={classes:['a','b','c','d'],...answerLaw(groups)}
const item={model,p:[.46,.21,.18,.15]}
for (let round=0;round<45;round++) {
  const h=randBits().slice(0,round%9).map((v,i)=>(i+1)*(v?1:-1)).reverse()
  const sets=[[]]
  for (const id of h) sets.push(...sets.map(w=>[...w,id]))
  const votes=new Set(sets.map(w=>vote(item,w)))
  for (const t of range(4)) {
    assert.equal(already(item,h,t),votes.has(t))
    if (h.length>6||votes.has(t)) continue
    const z=seeds(item,h,{},t)
    const d=Math.min(...z.map(s=>Math.log(Math.max(...s.p)/s.p[t])))
    for (const bit of [false,true]) {
      const [yes,partial]=branch(z,t,8,bit,d)
      assert.equal(!!yes,sets.some(w=>vote(item,[...w,bit?9:-9])===t))
      assert.ok(partial>=0&&partial<=1&&!(yes&&partial))
    }
  }
}
const toy={p:[.84,.16],model:{classes:['a','b'],rates:[[.25,.75],[.25,.75],[.25,.75]],mate:[-1,-1,-1]},
  base:[[Math.log(.84),0,0,0],[Math.log(.16),0,0,0]],hints:[[0,0,0],[0,0,0]],
  stats:{mean:[.5,.5,.5],cov:[[1,0,0],[0,1,0],[0,0,1]]},context:()=>()=>[1]}
const q=[.4,.6]
const offer=h=>propose(toy,h,choose(toy,h,q),[0,1],q,[0],'main')
near(offer([]).learned,0)
assert.ok(offer([]).partial>0)
near(offer([1]).learned,.3)
near(offer([1]).native,.45)
near(offer([1,2]).learned,0)
assert.equal(offer([1]).hits[1][0],1)
const fit={q33:[1,...Array(12).fill(0)],w:[0]}
const s=session(toy,fit,'noPair')
assert.throws(()=>s.buy(1))
assert.throws(()=>run([toy],fit,()=>true,'noPair',23))
assert.deepEqual(run([toy],fit,()=>{throw Error('unpaid')},'noPair',0),[])
const calls=[]
const trace=run([toy],fit,(i,j)=>{calls.push(j);return true},'noPair',2)
assert.equal(new Set(calls).size,2)
assert.deepEqual(trace.map(r=>r[1]-1),calls)
const v=Float32Array.from({length:1024},(_,i)=>+(i===0))
const ref=groups.flatMap((g,i)=>g.map(bits=>({label:model.classes[i],bits,vector:v})))
const features=neighborhood(ref,model)(v)([1],state(item,[1]))
assert.throws(()=>features(1,0))
near(probability(features(1,1),Array(8).fill(0)),.5)
// Isolate the pair projection with identical new channels across three classes.
const edge={...item,base:item.p.map(p=>[Math.log(p),0,0,0]),hints:item.p.map(()=>[0,0,0]),
  groups:groups.map(()=>({children:[{}]})),sub:item.p.map(()=>[0]),cos:item.p.map(()=>0),
  dist:item.p.map(()=>item.p.map(()=>1)),stats:{cov:[],mean:[]}}
const {mass}=beliefs(edge,[],{...fit,q34:Array(21).fill(0)})
near(mass[3],item.p[3])
near(mass.reduce((s,x)=>s+x,0),1)
console.log('Q35 subset, paired branch, partial credit, masked history, budget and mass checks passed')
