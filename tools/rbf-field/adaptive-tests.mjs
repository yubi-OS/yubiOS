import {answerLaw, start, observe, decide, winner} from './adaptive.mjs'
import {request} from './adaptive-study.mjs'

function check(ok, message) {
  if (!ok) throw Error(message)
}

function close(a,b) {
  check(Math.abs(a-b)<1e-10, 'value mismatch ' + a + ' vs ' + b)
}

function exhaustive(s,left,cost) {
  const stop = Math.max(...s.p)
  if (!left) return stop
  let best = stop
  for (const [j,r] of s.rates.entries()) {
    if (!r) continue
    let value = -cost
    for (const z of [true,false]) {
      const prob = s.p.reduce((a,w,c) => a+w*(z?r[c]:1-r[c]),0)
      value += prob * exhaustive(observe(s,j,z),left-1,cost)
    }
    best = Math.max(best,value)
  }
  return best
}

export function tests() {
  const model = answerLaw([[[1,1,1],[0,0,1],[0,0,0]],[[0,0,1],[1,1,0],[1,1,1]]])
  check(model.mate[0] === 1,'matching')
  close(model.rates[0][0],.4)
  close(model.joint[0][0],(.3+.16)/2)
  for (const dep of [true,false]) for (const price of [0,.005,.07]) {
    for (let i=1;i<20;i++) {
      const s = start(model,[i/20,1-i/20],dep)
      for (const a of [s,observe(s,0,false),observe(s,2,true)]) {
        close(decide(a,2,price,'two').value,exhaustive(a,2,price))
        close(decide(a,1,price,'long').value,exhaustive(a,1,price))
      }
      const ab = observe(observe(s,0,true),1,false)
      const ba = observe(observe(s,1,false),0,true)
      close(ab.p[0],ba.p[0])
    }
  }
  const toy = {rates:[[.3,.7],[.3,.7],[.3,.7]],mate:[-1,-1,-1],
    classes:['A','B'],prior:() => [.9,.1]}
  const s = start(toy,toy.prior())
  check(decide(s,2,.001).j === null,'two-step horizon')
  const a = decide(s,3,.001)
  check(a.kind === 'chain' && Math.abs(a.gain)<1e-12,'three-way synergy')
  close(a.value,exhaustive(s,3,.001))
  check(decide(s,0).j === null && decide(s,22,1).j === null,'budget and price')
  check(winner([.5,.5]) === 0,'class tie')
  const pair = start(toy,[.8,.2])
  const offer = decide(pair,2)
  check(offer.kind === 'two' && offer.next[0] === null && offer.next[1] !== null,'conditional purchase')
  const data = {model:{...toy,prior:() => pair.p},fields:[['a'],['b'],['c']]}
  const item = {vector:[1]}
  check(request(data,item).question[0] === 'a','first field')
  check(request(data,{...item,history:[['a',false]]}).question === null,'stop')
  check(request(data,{...item,history:[['a',true]]}).question[0] === 'b','continue')
  check(request(data,item,'greedy').question === null,'greedy should stop on toy')
  check(request(data,item,'two').question[0] === 'a','lookahead should ask on toy')
  for (const invalid of [() => request(data,item,'unknown'),() => observe(observe(s,1,false),1,true),
    () => request(data,{...item,gold:'A'}),() => request(data,{...item,history:[['b',true]]}),
    () => request(data,{...item,history:[['a',null]]}),
    () => request(data,{...item,history:[['a',false],['b',true]]})]) {
    let failed = false
    try { invalid() } catch { failed = true }
    check(failed,'accepted invalid input')
  }
}
