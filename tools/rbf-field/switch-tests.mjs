import assert from 'node:assert/strict'
import {dilation,train,weight,accept,gate,specs,names} from './switch.mjs'
import {initial,update,request} from './fusion.mjs'
import {answerLaw} from './adaptive.mjs'

const near = (x,y)=>assert.ok(Math.abs(x-y)<1e-12)
const pole = [0,0,1]
for (const x of [[.6,0,.8],[0,1,0],[0,0,-1],pole]) {
  const y = dilation(x,pole,2)
  near(Math.hypot(...y),1)
  dilation(y,pole,.5).forEach((t,k)=>near(t,x[k]))
  dilation(x,pole,1).forEach((t,k)=>near(t,x[k]))
}
near(dilation([0,1,0],pole,2)[2],-.6)
assert.throws(()=>dilation(pole,pole,0))
const arc = {alpha:0,beta:Math.PI/2}
assert.ok(!accept(arc,.5) && accept(arc,.51))
assert.ok(!accept({alpha:.1,beta:.8},.8))
const x = names.map(()=>0)
const m = train([{x,y:0},{x,y:1},{x,y:1}],'MDAS')
assert.ok(Math.abs(weight(m,{x})-2/3)<1e-8)
const profiles = [[[0,0],[0,0]],[[1,1],[1,1]]]
const model = {profiles,...answerLaw(profiles),classes:['a','b'],prior:()=>[.6,.4]}
const p = model.prior(), s = initial(model,p,'sphere')
const next = update(s,0,true)
const mock = w=>Object.fromEntries(Object.keys(specs).map(k=>[k,{idx:[],coef:[Math.log(w/(1-w))]}]))
const a = gate(mock(.01),p,p), b = gate(mock(.99),p,p)
const low = a(s,0,true,next.p), high = b(s,0,true,next.p)
assert.equal(low.raw.leader,1)
assert.equal(low.full.leader,0)
assert.equal(high.full.leader,1)
assert.deepEqual(low,gate(mock(.01),p,p)(s,0,true,next.p))
const back = update(next,1,false)
assert.equal(a(next,1,false,back.p).full.conflict,false)
assert.equal(b(next,1,false,back.p).full.conflict,true)
assert.throws(()=>update(next,0,false))
assert.throws(()=>update(s,0,1))
const item = {vector:Array(1024).fill(1)}
const data = {model,fields:[['x'],['y']]}
assert.throws(()=>request(data,{...item,truth:'a'}))
assert.throws(()=>request(data,{...item,history:[['bad',true]]}))
console.log('Q31 inverse, norm, tie, fit, switch, hold, replay and input guards passed')
