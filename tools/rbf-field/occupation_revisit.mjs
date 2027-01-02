// OMN-268. Fit and predict without a scoring interface. Run with Node 24.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync,writeFileSync} from 'node:fs'
import {inflateSync,gzipSync,gunzipSync} from 'node:zlib'
import {pathToFileURL} from 'node:url'
import {fit,start,observe,winner} from './adaptive.mjs'

const data = new URL('../../papers/data/rbf-field/', import.meta.url)
const out = new URL('revisit/occupation/',data)
const read = file => readFileSync(new URL(file,data))
const load = file => JSON.parse(read(file))
const sha = bytes => createHash('sha256').update(bytes).digest('hex')
const range = n => Array.from({length:n},(_,i)=>i)
const sum = xs => xs.reduce((a,b)=>a+b,0)
const gap = xs => {
  const top = Math.max(...xs)
  return xs.map(x=>x-top)
}
const dot = (x,y) => x.reduce((a,v,i)=>a+v*y[i],0)

function rawVector(bytes) {
  assert.equal(bytes.length,4096)
  return Float64Array.from(range(1024),i=>bytes.readFloatLE(4*i))
}

function unit(bytes) {
  const v=rawVector(bytes)
  const norm = Math.sqrt(dot(v,v))
  assert.ok(Number.isFinite(norm) && norm>0)
  return v.map(x=>x/norm)
}

// The channel sees one class caption and the heading vocabulary. No query.
function receiver(classes) {
  const anchors = load('allocation/anchors.json')
  assert.deepEqual(anchors.map(x=>x[0]),classes)
  function vectors(k) {
    const table = load('allocation/view'+k+'.json')
    assert.equal(table.pooling,'cls')
    assert.equal(table.model,'@cf/baai/bge-m3')
    assert.equal(table.column,k)
    assert.equal(table.f32le.length,classes.length)
    return table.f32le.map(s=>unit(Buffer.from(s,'base64')))
  }
  const keys = vectors(1)
  function channel(k) {
    const gaps = vectors(k).map(x=>gap(keys.map(y=>dot(x,y))))
    return {winner:gaps.map(winner),gaps}
  }
  return {activity:channel(3),noun:channel(2)}
}

function fixture(file) {
  const table = load('quaternary/'+file+'.json')
  const raw = inflateSync(Buffer.from(table.data,'base64'))
  assert.equal(sha(raw),table.sha256)
  assert.equal(raw.length,872*76*4)
  return (i,j,k)=>raw.readUInt16LE(4*(76*i+j)+2*k)
}

export function checkSplit(rows,split,bytes,delta) {
  const {training,quarantine,original,reverse} = split
  assert.deepEqual([training,quarantine,original,reverse].map(a=>a.length),[366,263,117,126])
  assert.deepEqual([...training,...quarantine,...original,...reverse].sort((a,b)=>a-b),range(872))
  const family = i=>rows[i][0].replace('-','').slice(0,5)
  const held = new Set([...original,...reverse].map(family))
  assert.equal(held.size,190)
  assert.ok(quarantine.every(i=>held.has(family(i))))
  assert.equal(new Set(training.map(family)).size,241)
  for (const [name,ids] of Object.entries(split)) for (const i of ids) {
    const eligible = delta(i,0,0)!==65535
    assert.equal(eligible,name==='original'||name==='reverse')
    if (eligible) assert.equal(rows[i][2]<0,name==='original')
  }
  for (const key of [family,i=>rows[i][0],i=>rows[i][1].normalize('NFKC').trim()
      .toLowerCase().replace(/\s+/gu,' '),i=>sha(bytes(i))]) {
    const seen = new Map()
    for (const part of [training,original,reverse]) for (const i of part) {
      const k = key(i)
      assert.ok(!seen.has(k)||seen.get(k)===part,'overlap across partitions')
      seen.set(k,part)
    }
  }
}

function levels(train,classes) {
  return range(76).map(j=>{
    const valid = train.filter(r=>r.level[j]!==null)
    const values = valid.map(r=>r.level[j]/100)
    const center = values.length ? sum(values)/values.length : 0
    const variance = Math.max(.25,sum(values.map(x=>(x-center)**2))/(values.length||1))
    const stats = classes.map(c=>{
      const xs = valid.filter(r=>r.label===c).map(r=>r.level[j]/100)
      return {count:xs.length,rate:(1+xs.filter(x=>x>=4).length)/(2+xs.length),
        mean:(sum(xs)+2*center)/(xs.length+2)}
    })
    return {center,variance,stats}
  })
}

const entropy = x => x===0||x===1 ? 0 : -x*Math.log(x)-(1-x)*Math.log1p(-x)
const field = signed => Math.abs(signed)-1

// One-step value of information and entropy reduction from the same law.
export function offer({p,rates},buyer,order) {
  const top = Math.max(...p)
  let j = -1, best = -Infinity
  const scores = rates.map((r,k)=>{
    if (!r) return null
    const pos = p.map((v,c)=>v*r[c])
    const gain = Math.max(...pos)+Math.max(...p.map((v,c)=>v-pos[c]))-top
    const info = entropy(sum(pos))-dot(p,r.map(entropy))
    const x = buyer==='gain'?gain:buyer==='information'?info:-order.indexOf(k)
    assert.ok(Number.isFinite(x))
    if (x>best+1e-12) {best=x;j=k}
    return x
  })
  assert.ok(j>=0)
  return {j,scores}
}

function legal(scores,menu) {
  return winner(scores.map((x,c)=>menu.includes(c)?x:-Infinity))
}

// Each counterfactual vote is restarted from the same title-only prior.
export function readPaid(model,prior,paid,lv) {
  assert.equal(paid.length,4)
  assert.equal(lv.length,2)
  const states = [start(model,prior)]
  for (const signed of paid) {
    assert.ok(Number.isInteger(signed) && signed!==0)
    states.push(...states.map(s=>observe(s,field(signed),signed>0)))
  }
  const winners = states.map(s=>winner(s.p))
  const prefixes = [0,1,3,7,15].map(mask=>winners[mask])
  const counts = prefixes.map(c=>prefixes.filter(b=>c===b).length)
  const mean = prior.map((_,c)=>sum(states.map(s=>s.p[c]))/16)
  let mask=0
  for (let k=0;k<4;k++) {
    if (Math.max(...offer(states[mask],'gain').scores.filter(x=>x!==null))<=.005+1e-12) break
    mask |= 1<<k
  }
  const select = {full:winners[15],first:winners[1],stop:winners[mask],
    plurality:prefixes[winner(counts)],mean:legal(mean,winners),two:winners[3]}
  // Truncate to two paired attempts, including missing Level. No later bits.
  const levelScores = {}
  for (const kind of ['bit','continuous']) {
    const score = states[3].p.map((p,c)=>{
      let z = Math.log(p)
      for (const [k,x] of lv.entries()) {
        if (x===null) continue
        const {variance,stats}=model.level[field(paid[k])]
        const {rate,mean}=stats[c]
        z += kind==='bit'?Math.log(x>=400?rate:1-rate):-((x/100-mean)**2)/(2*variance)
      }
      return z
    })
    levelScores[kind] = gap(score)
    select[kind] = legal(score,winners.slice(0,4))
  }
  return {winners,stopMask:mask,mean,levelScores,select}
}

function schedule(model,prior,buyer,order,answer) {
  let state=start(model,prior)
  const paid=[], offers=[]
  for (let k=0;k<4;k++) {
    const {j,scores}=offer(state,buyer,order)
    const im=answer(j,0)
    assert.ok(Number.isInteger(im)&&im>=100&&im<=500)
    paid.push((im>=300?1:-1)*(j+1))
    offers.push(scores.map(x=>x===null?null:Number(x.toFixed(10))))
    state=observe(state,j,im>=300)
  }
  const lv=paid.slice(0,2).map(signed=>{
    const x=answer(field(signed),1)
    return x===65535?null:x
  })
  return {paid,levels:lv,offers,...readPaid(model,prior,paid,lv)}
}

function freeze() {
  const {inputs,split}=load('revisit/occupation/lock.json')
  for (const [file,hash] of Object.entries(inputs)) assert.equal(sha(read(file)),hash,file)
  const table=load('repair/occupations.json').rows
  const skills=load('transitions/skills.json').rows
  const vectors=read('repair/vectors.f32')
  const bytes=i=>vectors.subarray(i*4096,(i+1)*4096)
  const old=fixture('reference'), updated=fixture('delta')
  checkSplit(table,split,bytes,updated)
  const train=split.training.map(i=>{
    assert.equal(table[i][0],skills[i][0])
    const bits=Array.from(skills[i][1]+table[i][3],Number)
    assert.deepEqual(bits,range(76).map(j=>+(old(i,j,0)>=300)))
    const level=range(76).map(j=>old(i,j,1)===65535?null:old(i,j,1))
    return {label:table[i][0].slice(0,2),bits,level,vector:rawVector(bytes(i))}
  })
  const model=fit(train)
  assert.equal(model.classes.length,22)
  model.level=levels(train,model.classes)
  const keys=split.training.map(i=>unit(bytes(i)))
  const titleGaps=Buffer.alloc(243*366*8)
  let offset=0
  const choices={}
  for (const panel of ['original','reverse']) {
    choices[panel]=split[panel].map(id=>{
      const vector=unit(bytes(id))
      const prior=model.prior(rawVector(bytes(id)))
      for (const v of gap(keys.map(t=>dot(vector,t)))) {
        titleGaps.writeDoubleLE(v,offset)
        offset+=8
      }
      const order=range(76).map(j=>[sha(Buffer.concat([bytes(id),Buffer.from([j])])),j])
        .sort().map(x=>x[1])
      const result={id,prior}
      for (const [version,get] of [['old',old],['new',updated]]) {
        const readOne=(j,k)=>get(id,j,k)
        result[version]=Object.fromEntries(['gain','information','control']
          .map(buyer=>[buyer,schedule(model,prior,buyer,order,readOne)]))
      }
      return result
    })
  }
  assert.equal(offset,titleGaps.length)
  model.receiver=receiver(model.classes)
  return {choices,model,titleGaps}
}

function replay(expected,value) {
  if (typeof value==='number') {
    assert.ok(Number.isFinite(expected)&&Math.abs(expected-value)<1e-11,
      'numerical replay differs: '+expected+' vs '+value)
  } else if (value!==null && typeof value==='object') {
    assert.equal(Array.isArray(expected),Array.isArray(value))
    assert.deepEqual(Object.keys(expected),Object.keys(value))
    for (const k in value) replay(expected[k],value[k])
  } else assert.equal(expected,value)
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url) {
  const save=process.argv[2]==='freeze'
  if (!save && process.argv[2]!=='check') throw Error('use freeze or check')
  const {choices,model,titleGaps}=freeze()
  for (const [name,obj] of [['model.json',model],['choices.json.gz',choices],
    ['title-gaps.f64.gz',titleGaps]]) {
    const dest=new URL(name,out)
    const buf=Buffer.isBuffer(obj)?obj:Buffer.from(JSON.stringify(obj)+'\n')
    const compressed=name.endsWith('.gz')
    if (save) writeFileSync(dest,compressed?gzipSync(buf,{level:9}):buf,{flag:'wx'})
    else {
      const file=readFileSync(dest)
      const stored=compressed?gunzipSync(file):file
      if (Buffer.isBuffer(obj)) {
        assert.equal(stored.length,buf.length)
        for (let i=0;i<stored.length;i+=8) replay(stored.readDoubleLE(i),buf.readDoubleLE(i))
      } else replay(JSON.parse(stored),JSON.parse(buf))
    }
  }
  console.log('OMN-268 occupation predictions '+(save?'frozen':'replayed'))
}
