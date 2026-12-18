import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {dataset,load,simulate} from './fusion-study.mjs'
import {fit,winner} from './adaptive.mjs'
import {initial,update,request,begin,advance} from './fusion.mjs'
import {powered,event,names,specs,arms,train,gate,weight} from './switch.mjs'

const occ = load('repair/occupations.json'), skills = load('transitions/skills.json')
const buf = readFileSync(new URL('../../papers/data/rbf-field/repair/vectors.f32',import.meta.url))
const decode = b=>Float32Array.from({length:1024},(_,j)=>b.readFloatLE(4*j))
const vector = i=>decode(buf.subarray(4096*i,4096*i+4096))
const round = x=>+x.toFixed(9)

function references(ids) {
  const count = new Map(), folds = new Map()
  const sorted = occ.rows.map((r,i)=>i).filter(i=>!ids.includes(i)).sort((a,b)=>
    occ.rows[a][0].localeCompare(occ.rows[b][0]))
  return sorted.flatMap(i=>{
    const [code,,,activity] = occ.rows[i]
    const label = code.slice(0,2), family = code.replace('-','').slice(0,5)
    if (!folds.has(family)) {
      const n = count.get(label)??0
      folds.set(family,n%4)
      count.set(label,n+1)
    }
    return [{label,fold:folds.get(family),bits:Array.from(skills.rows[i][1]+activity,Number),vector:vector(i)}]
  })
}

function crossfit(rows) {
  const examples = [], folds = []
  for (let f=0;f<4;f++) {
    const bank = rows.filter(r=>r.fold!==f), test = rows.filter(r=>r.fold===f)
    const model = fit(bank), lens = powered(bank)
    assert.equal(model.classes.length,22)
    model.profiles = model.classes.map(c=>bank.filter(r=>r.label===c).map(r=>r.bits))
    const priors = test.map(r=>model.prior(r.vector))
    const paths = simulate({model,priors},(i,j)=>!!test[i].bits[j],'sphere').paths
    const counts = {n:test.length,repair:0,harm:0,other:0}
    paths.forEach((path,i)=>{
      const lensed = lens.prior(test[i].vector), history = [priors[i]]
      let s = initial(model,priors[i],'sphere')
      for (const [id] of path) {
        const j = Math.abs(id)-1, bit = id>0, next = update(s,j,bit)
        const e = event(s.p,s,j,bit,next.p,history,lensed)
        if (e) {
          const truth = model.classes.indexOf(test[i].label)
          if (truth===e.a || truth===e.b) {
            const y = +(truth===e.b)
            examples.push({x:e.x,y})
            counts[y?'repair':'harm']++
          } else counts.other++
        }
        s = next
        history.push(s.p)
      }
    })
    folds.push(counts)
  }
  const models = Object.fromEntries(Object.entries(specs).map(([k,s])=>[k,train(examples,s)]))
  return {folds,models}
}

// Keep the common raw-switch score separate from the sequential readout.
function replay(data,lens,models,paths,ids) {
  const events = [], leaders = [], actions = []
  paths.forEach((path,i)=>{
    const p = data.priors[i], q = lens.prior(vector(ids[i]))
    const step = gate(models,p,q), history = [p], seq = [], trace = []
    let s = initial(data.model,p,'sphere')
    for (const [id,,expected] of path) {
      const j = Math.abs(id)-1, bit = id>0
      const next = update(s,j,bit)
      assert.equal(winner(next.p),expected)
      const e = event(s.p,s,j,bit,next.p,history,q)
      if (e) events.push([i,history.length,e.a,e.b,...Object.keys(specs).map(k=>round(weight(models[k],e)))])
      const d = step(s,j,bit,next.p)
      seq.push(arms.map(k=>String.fromCharCode(65+d[k].leader)).join(''))
      if (d.full.conflict) trace.push([history.length,round(d.full.w),+d.full.take])
      history.push(next.p)
      s = next
    }
    leaders.push(seq)
    actions.push(trace)
  })
  return {events,leaders,actions}
}

function reader(data,lens,models,item) {
  const proposal = request(data,item)
  const p = data.model.prior(item.vector)
  const decide = gate(models,p,lens.prior(item.vector))
  let state = begin(data.model,p,'sphere'), last
  for (const [,bit] of item.history??[]) {
    const next = advance(state,bit)
    last = decide(state.s,state.offer.j,bit,next.s.p).full
    state = next
  }
  return {...proposal,accepted:data.model.classes[last?.leader??winner(p)],
    decision:!last?'initial':!last.conflict?'agree':last.take?'switch':'hold',
    weight:last?.conflict?last.w:null}
}

function repeat(data,ids,lens,models,answer) {
  const fresh = load('switch/refresh.json')
  return fresh.rows.map((id,k)=>{
    const x = vector(id), y = decode(Buffer.from(fresh.f32le[k],'base64'))
    const dot = (x,y)=>x.reduce((s,t,i)=>s+t*y[i],0)
    const trajectory = v=>{
      const p = data.model.prior(v), step = gate(models,p,lens.prior(v))
      const out = [[winner(p)]]
      let s = begin(data.model,p,'sphere')
      while (s.offer.j!==null) {
        const j = s.offer.j, bit = answer(ids.indexOf(id),j)
        const next = advance(s,bit)
        out.push([j,winner(next.s.p),step(s.s,j,bit,next.s.p).full.leader])
        s = next
      }
      return out
    }
    const a = trajectory(x), b = trajectory(y)
    return {id,cosine:round(dot(x,y)/Math.sqrt(dot(x,x)*dot(y,y))),archive:a,fresh:b}
  })
}

const [cmd,split,file] = process.argv.slice(2)
const {ids,data,answer} = dataset(split)
const rows = references(ids), lens = powered(rows)
const path = 'switch/'+split+'.json'
if (cmd==='request') {
  console.log(JSON.stringify(reader(data,lens,load(path).models,JSON.parse(readFileSync(file))),null,2))
} else if (['check','freeze'].includes(cmd)) {
  const {folds,models} = crossfit(rows)
  const q30 = load('fusion/'+split+'.json')
  assert.deepEqual(data.model.classes,q30.classes)
  const result = {names,arms,folds,scale:lens.scale,models}
  for (const mode of ['priced','pool']) {
    const run = simulate(data,answer,'sphere',mode==='pool')
    assert.deepEqual(run,q30[mode].sphere)
    result[mode] = replay(data,lens,models,run.paths,ids)
    if (cmd==='check') {
      // The reader uses the committed, rounded coefficients.
      const served = replay(data,lens,load(path).models,run.paths,ids)
      assert.deepEqual(served.leaders,result[mode].leaders)
    }
  }
  if (split==='original') result.refresh = repeat(data,ids,lens,models,answer)
  // Remove platform-dependent last bits of fitted doubles.
  const archive = JSON.parse(JSON.stringify(result,(_,v)=>typeof v==='number'?round(v):v))
  if (cmd==='freeze') writeFileSync(file,JSON.stringify(archive)+'\n',{flag:'wx'})
  else assert.deepEqual(archive,load(path))
  console.log(split,cmd,folds,result.refresh?.map(t=>[t.cosine,JSON.stringify(t.archive)===JSON.stringify(t.fresh)]))
} else throw Error('freeze SPLIT NEW.json | check SPLIT | request SPLIT ITEM.json')
