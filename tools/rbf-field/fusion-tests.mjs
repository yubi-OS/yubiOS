import assert from 'node:assert/strict'
import {answerLaw,winner} from './adaptive.mjs'
import {advance,begin,forecast,initial,midpoint,modes,plan,request,tree,update} from './fusion.mjs'

const close = (a,b) => assert.ok(Math.abs(a-b)<1e-10,a+' vs '+b)
for (const [a,b] of [[0,1],[.1,.7],[.8,.4],[.01,.01]]) {
  close(midpoint(a,b),Math.sin((Math.asin(Math.sqrt(a))+Math.asin(Math.sqrt(b)))/2)**2)
  close(midpoint(a,b),1-midpoint(1-a,1-b))
}
assert.ok(Math.abs(midpoint(.1,.7)-.4)>.01)

// Independent reference bits with exact conditional rates .25 and .75.
const profiles = [0,1].map(c=>Array.from({length:64},(_,n)=>[1,4,16].map(d=>+(Math.floor(n/d)%4<1+2*c))))
const model = {profiles,rates:Array.from({length:3},()=>[.25,.75]),mate:[-1,-1,-1],
  classes:['A','B'],prior:()=>[.94,.06]}
const p = model.prior()
const toy = initial(model,p,'sphere')
assert.equal(plan(toy,2).j,null)
assert.equal(plan(toy,3).depth,3)
assert.equal(plan(toy,3).maxGain,0)
assert.equal(plan(toy,0).j,null)
assert.equal(plan(toy,22,1).j,null)
assert.equal(plan(initial(model,[.84,.16],'sphere'),2).depth,2)
assert.equal(plan(initial(model,[.5,.5],'sphere'),3).depth,1)
let a = begin(model,p,'sphere')
assert.equal(advance(a,false).offer.j,null)
for (let i=0;i<3;i++) a=advance(a,true)
assert.equal(winner(a.s.p),1)
assert.equal(a.offer.j,null)
assert.throws(()=>advance(a,true))

// Exhaustively enumerate values with no pruning or information shortlist.
function exact(s,left,price) {
  let best = Math.max(...s.p)
  if (left) s.rates.forEach((rate,j)=>{
    if (!rate) return
    const f = forecast(s,j)
    let value = -price
    for (const z of [false,true]) {
      const mass = s.p.reduce((v,p,c)=>v+p*(z ? f[c] : 1-f[c]),0)
      value += mass*exact(update(s,j,z),left-1,price)
    }
    best = Math.max(best,value)
  })
  return best
}
const groups = [[[1,1,0],[0,0,0],[0,0,1]],[[1,1,0],[1,1,1],[0,0,1]]]
const m = {...answerLaw(groups),profiles:groups}
for (const mode of modes) for (let i=1;i<10;i++) {
  const s = initial(m,[i/10,1-i/10],mode)
  for (let depth=1;depth<=3;depth++) close(tree(s,[0,1,2],depth,.005).value,exact(s,depth,.005))
  const after = update(s,0,true)
  for (const w of after.weights??[]) close(w.reduce((a,b)=>a+b),1)
  assert.throws(()=>update(after,0,false))
  assert.throws(()=>update(s,0,null))
}
const data = {model,fields:[['a'],['b'],['c']]}, item = {vector:Array(1024).fill(1)}
const q = request(data,item)
assert.equal(q.action,'combination')
assert.equal(request(data,{...item,history:[[q.question[0],false]]}).action,'stop')
for (const extra of [{history:[['x',true]]},{history:[[q.question[0],null]]},{gold:'B'},
  {vector:[1]},{vector:Array(1024).fill(Infinity)},{history:[[q.question[0],false],['b',true]]}])
  assert.throws(()=>request(data,{...item,...extra}))
console.log('Q30 geometry, decisions, branch values and reader checks passed')
