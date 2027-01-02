// OMN-268. Outcome-side only. No buying, fitting to targets or decoder calls.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {join} from 'node:path'
import {gzipSync, gunzipSync, inflateSync} from 'node:zlib'
import {dataset} from './fusion-study.mjs'
import {winner, start, observe} from './adaptive.mjs'
import {initial, update} from './fusion.mjs'
import {field, range} from './retain-fit.mjs'
import {vote} from './retain.mjs'
import {witness} from './paid-audit.mjs'

const root = fileURLToPath(new URL('../../papers/data/rbf-field/', import.meta.url))
const hashes = {}
const digest = data => createHash('sha256').update(data).digest('hex')
function source(name) {
  const data = readFileSync(join(root,name))
  hashes[name] = digest(data)
  return data
}
const json = name => JSON.parse(source(name+'.json'))
const rows = json('repair/occupations').rows
const ratings = inflateSync(Buffer.from(json('quaternary/delta').data,'base64'))
const vectors = source('repair/vectors.f32')
assert.equal(vectors.length, rows.length*4096)
assert.equal(ratings.length, rows.length*304)
assert.equal(digest(vectors),json('repair/receipt').sha256)
source('transitions/skills.json')
source('transitions/receipt.json')
json('quaternary/reference')
const anchors=json('allocation/anchors')
const views=[1,2,3].map(k=>json('allocation/view'+k))
for (const name of ['adaptive','adaptive-study','fusion','fusion-study','paid-audit','retain','retain-fit','paid_revisit']) {
  source('../../../tools/rbf-field/'+name+'.mjs')
}

const count = (a,f) => a.filter(f).length
const idx = a => range(a.length)
const majority = a => {
  const totals = new Map()
  for (const c of a) totals.set(c,(totals.get(c)??0)+1)
  return a.reduce((b,c)=>totals.get(c)>totals.get(b)?c:b)
}
function paired(gold,a,b) {
  assert.equal(a.length,gold.length)
  assert.equal(b.length,gold.length)
  const plus = count(gold,(y,i)=>a[i]===y&&b[i]!==y)
  const minus = count(gold,(y,i)=>a[i]!==y&&b[i]===y)
  const lateral = count(gold,(y,i)=>a[i]!==y&&b[i]!==y&&a[i]!==b[i])
  return {plus,minus,lateral,net:plus-minus}
}
function validatePath(item,h,[a,w]) {
  assert.deepEqual(w,h.filter(id=>w.includes(id)), 'retained vote uses an unpaid or reordered field')
  assert.equal(vote(item,w),a,'witness and label disagree')
}
function validateHistory(h,lookup) {
  assert.ok(h.length<=22)
  assert.equal(new Set(h.map(field)).size,h.length)
  for (const id of h) {
    assert.ok(Number.isInteger(id)&&id!==0&&Math.abs(id)<=76)
    assert.equal(id>0,lookup(field(id)))
  }
}

// Re-evaluate all signed prefixes with the paired law. Any subset is a diagnostic
// outside the historical sequential policy, even if one of its votes agrees.
function visit(item,h,gold) {
  let s=start(item.model,item.p)
  const prefix=[winner(s.p)]
  for (const id of h) {
    s=observe(s,field(id),id>0)
    prefix.push(winner(s.p))
  }
  const oracle=witness(item,h,gold)
  if (oracle!==null) validatePath(item,h,[gold,oracle])
  if (prefix.includes(gold)) assert.notEqual(oracle,null)
  if (h.length<=7) {
    const possible=range(2**h.length).some(mask=>vote(item,h.filter((_,j)=>mask&(1<<j)))===gold)
    assert.equal(oracle!==null,possible,'pruned witness disagrees with exhaustive subsets')
  }
  return {paid:h,prefix,oracle}
}

function ledger(panel,paid,cost) {
  const {items,gold,lookup}=panel
  assert.equal(items.length,paid.length)
  const proofs=paid.map((h,i)=>{
    validateHistory(h,j=>lookup(i,j))
    return visit(items[i],h,gold[i])
  })
  const all=proofs.map(r=>r.prefix.at(-1))
  const base=proofs.map(r=>r.prefix[0])
  const possible=proofs.map(r=>r.oracle!==null)
  const seen=proofs.map((r,i)=>r.prefix.includes(gold[i]))
  // The common prefix ceiling includes the title and every later prefix.
  // A first-step rule or plurality is a policy evaluated against that ceiling.
  const fields=paid.flat().length
  assert.ok(fields>0)
  cost=cost??fields
  const summary={
    n:items.length,charged:cost,fields,asked:count(paid,h=>h.length),
    initial:count(gold,(y,i)=>base[i]===y),
    attainable:count(possible,Boolean),visited:count(seen,Boolean),
    selections:{},fidelity:null,delivered:null,
  }
  const choices={}
  function add(name,a,comparison='all',support=possible,expected,kind) {
    assert.ok(!(name in choices))
    choices[name]=a
    const same=paired(gold,a,choices[comparison])
    const effect=paired(gold,a,base)
    const correct=count(gold,(y,i)=>y===a[i])
    assert.equal(support.length,items.length)
    const reachable=count(support,Boolean)
    assert.equal(correct,summary.initial+effect.net)
    if (expected!==undefined) assert.equal(correct,expected, name+' does not reproduce the archived total')
    assert.ok(a.every((c,i)=>Number.isInteger(c)&&!!items[i].model.classes[c]&&(c!==gold[i]||support[i])))
    const ceiling=kind??(support===possible?'paidSubset':'pairedPrefix')
    const s={ceiling,reachable,correct,missed:reachable-correct,repairs:effect.plus,harms:effect.minus,
      netPer100:+(100*effect.net/cost).toFixed(5),comparison,paired:same}
    if (support===possible||support===seen) {
      s.fromOutsidePrefixes=count(gold,(y,i)=>a[i]===y&&!seen[i])
      s.lostAfterPrefix=count(gold,(y,i)=>a[i]!==y&&seen[i])
    }
    summary.selections[name]=s
    return s
  }
  add('title',base,'title',seen)
  add('all',all,'title',seen)
  add('first',proofs.map(r=>r.prefix[1]??r.prefix[0]),'all',seen)
  add('plurality',proofs.map(r=>majority(r.prefix)),'all',seen)
  return {summary,add,proofs,choices}
}

function trace(panel,records) {
  const histories=panel.items.map(()=>[]), selected=panel.items.map(item=>winner(item.p))
  const paths=selected.map(c=>[c])
  assert.equal(records.length,705)
  for (const [i,id,c,w] of records) {
    histories[i].push(id)
    validatePath(panel.items[i],histories[i],[c,w])
    selected[i]=c
    paths[i].push(c)
  }
  return {histories,selected,paths}
}

function splitRun(split) {
  const {ids,answer,data:{model,priors}}=dataset(split)
  const classes=model.classes
  const family=i=>rows[i][0].replace('-','').slice(0,5)
  const groups=new Set(ids.map(family))
  const reference=idx(rows).filter(i=>!ids.includes(i))
  assert.ok(reference.every(i=>!groups.has(family(i))))
  const items=priors.map(p=>({model,p}))
  const gold=ids.map(i=>classes.indexOf(rows[i][0].slice(0,2)))
  assert.ok(gold.every(c=>c>=0))
  const panel={items,gold,lookup:answer}
  const study=(name,suffix='')=>json(name+'/'+split+suffix)
  const result=name=>json(name+'/results')[split]
  const schedules={}, summaries={}
  function register(name,h,subpanel=panel,cost) {
    assert.ok(!(name in schedules))
    const l=ledger(subpanel,h,cost)
    schedules[name]={proofs:l.proofs,choices:l.choices}
    summaries[name]=l.summary
    return l
  }

  // Q29. Same paid data for all stopping counterfactuals. No refunded bits.
  const q29=study('adaptive','-primary')
  assert.deepEqual(priors.map(p=>classes[winner(p)]),q29.stop.final)
  for (const name of ['greedy','two','long']) {
    const archived=q29[name], expected=result('adaptive').metrics[name]
    const l=register('q29_'+name,archived.paths.map(p=>p.map(r=>r[0])))
    assert.deepEqual(l.choices.all.map(c=>classes[c]),archived.final)
    assert.equal(l.summary.charged,expected.spend)
    assert.equal(l.summary.selections.all.correct,expected.correct)
  }

  // Q30–31. The spherical gate may only keep a previous spherical leader.
  // It is not constrained to be a paired-law vote on a paid subset.
  const fusion=study('fusion'), pool=fusion.pool, gate=study('switch')
  for (const mode of ['pool','priced']) {
    const key=mode==='pool'?'q30_sphere':'q30_priced'
    const sphere=fusion[mode].sphere, h=sphere.paths.map(p=>p.map(r=>r[0]))
    const l30=register(key,h)
    assert.equal(l30.summary.fields,result('fusion')[mode].sphere.spend)
    const spherical=items.map(({model,p},i)=>{
      let s=initial(model,p,'sphere')
      const v=[winner(p)]
      for (const [id,,c] of sphere.paths[i]) {
        s=update(s,field(id),id>0)
        assert.equal(winner(s.p),c)
        v.push(c)
      }
      assert.equal(classes[v.at(-1)],sphere.final[i])
      return v
    })
    const sphereSupport=spherical.map((v,i)=>v.includes(gold[i]))
    schedules[key].spherical=spherical
    const votes=result('switch')[mode].votes
    for (const [k,name] of gate.arms.entries()) {
      const a=gate[mode].leaders.map((v,i)=>{
        assert.equal(v.length,h[i].length)
        let previous=spherical[i][0]
        for (const [j,s] of v.entries()) {
          const c=s.charCodeAt(k)-65
          assert.ok(c===spherical[i][j+1]||c===previous)
          if (!k) assert.equal(c,spherical[i][j+1])
          previous=c
        }
        return previous
      })
      l30.add(!k?'sphere':'gate_'+name,a,!k?'all':'sphere',sphereSupport,votes[name].correct,'spherePrefix')
    }
    assert.equal(votes.raw.correct,result('fusion')[mode].sphere.correct)

  }

  // Q32. Retention on both the greedy and learned purchase schedules.
  const retained=study('retention'), r32=result('retention')
  const allocation=study('allocation'), r33=result('allocation')
  for (const key of ['cross','main']) {
    const records=retained[key]
    const run=trace(panel,records.map(([i,id,,a,w])=>[i,id,a,w]))
    const label=key==='main'?'q32':'greedy'
    const l=register(label,run.histories)
    assert.equal(l.summary.fields,705)
    assert.equal(l.summary.attainable,(key==='main'?r32.mainAudit:r32.greedyAudit).ceiling)
    const n=items.map(()=>0)
    for (const [i,,,,,a] of records) assert.equal(l.proofs[i].prefix[++n[i]],a)
    l.add('retained',run.selected,'all',undefined,r32.controls[key==='main'?'main':'rerank'].correct)
    if (key==='cross') {
      assert.deepEqual(records.map(r=>r[0]),pool.greedy.order)
      assert.deepEqual(run.histories,pool.greedy.paths.map(p=>p.map(r=>r[0])))
      assert.deepEqual(l.choices.all.map(c=>classes[c]),pool.greedy.final)
      assert.equal(l.summary.selections.all.correct,r32.controls.greedy.correct)
    } else {
      const rerank=trace(panel,allocation.rerank)
      assert.deepEqual(allocation.rerank.map(r=>r.slice(0,2)),records.map(r=>r.slice(0,2)))
      l.add('q33_rerank',rerank.selected,'retained',undefined,r33.outcomes.rerank.correct)
    }
  }

  // Q33–34. Verify both a top-three proposal and a usable legal witness.
  const q33=trace(panel,allocation.main.slice(0,705))
  const l33=register('q33',q33.histories)
  l33.add('allocated',q33.selected,'all',undefined,r33.outcomes.main.correct)
  const plain=trace(panel,allocation.plain)
  const lPlain=register('q33_plain',plain.histories)
  lPlain.add('allocated',plain.selected,'all',undefined,r33.outcomes.plain.correct)
  const q34=study('contrast').paid, r34=result('contrast').paid
  const raw=q34.map(r=>r[3][0])
  schedules.q33.raw34=raw
  const blend=q34.map(([order,a,w],i)=>{
    assert.equal(q33.selected[i],a)
    const k=order.slice(0,3).indexOf(raw[i])
    assert.ok(k>=0)
    w.forEach((path,k)=>{
      if (path!==null) validatePath(items[i],q33.histories[i],[order[k],path])
    })
    return w[k]===null?a:raw[i]
  })
  const top3=q34.map(([order],i)=>order.slice(0,3).includes(gold[i]))
  const legal3=q34.map(([order,,w],i)=>w.some((path,k)=>path!==null&&order[k]===gold[i]))
  const usable=legal3.map((v,i)=>v||q33.selected[i]===gold[i])
  const verified=l33.add('q34_blend',blend,'allocated',usable,r34.arms.blend.vote.correct,'verifiedTopThreeOrFallback')
  verified.rawCorrect=count(raw,(c,i)=>c===gold[i])
  verified.rawToVerified=paired(gold,blend,raw)
  verified.rawCorrectNoPaidWitness=count(raw,(c,i)=>c===gold[i]&&l33.proofs[i].oracle===null)
  verified.topThree=count(top3,Boolean)
  verified.witnessedInThree=count(legal3,Boolean)
  assert.equal(verified.rawCorrect,r34.arms.blend.raw.correct)
  assert.equal(verified.witnessedInThree,r34.witnessed)
  assert.equal(verified.topThree,r34.coverage[2])
  assert.equal(l33.summary.attainable,r34.availability.total)

  // Q35–36. Freeze every query, signed response and prefix before comparing.
  const records=study('attainment').main, q35=trace(panel,records)
  const l35=register('q35',q35.histories), r35=result('attainment').arms.main
  l35.add('attainment',q35.selected,'all',undefined,r35.correct)
  assert.equal(l35.summary.attainable,r35.attainable)
  const memory=study('memory'), r36=result('memory')
  assert.deepEqual(memory.map(r=>r.slice(0,2)),records.map(r=>r.slice(0,2)))
  const visited=q35.paths.map((v,i)=>v.includes(gold[i]))
  assert.equal(count(visited,Boolean),r36.visited)
  schedules.q35.leaders=q35.paths
  for (const name of ['main','without','broad','frequent']) {
    const r=trace(panel,memory.map(([i,id,options])=>[i,id,...options[name]]))
    if (name!=='broad') r.paths.forEach((v,i)=>v.forEach((c,j)=>{
      assert.ok(q35.paths[i].slice(0,j+1).includes(c))
    }))
    l35.add('memory_'+name,r.selected,'attainment',name==='broad'?undefined:visited,r36.arms[name].correct,
      name==='broad'?'paidSubset':'q35Prefix')
  }

  // Q36b. Additional historical control. A reject can keep a stale proposal.
  const reliable=study('reliability'), r36b=result('reliability')
  assert.deepEqual(reliable.map(r=>r.slice(0,2)),records.map(r=>r.slice(0,2)))
  for (const name of ['evidence','context','combined','simple']) {
    const r=trace(panel,reliable.map(([i,id,,rolling])=>[i,id,...rolling[name]]))
    r.paths.forEach((v,i)=>v.forEach((c,j)=>{
      assert.ok(c===q35.paths[i][j]||c===v[j-1])
    }))
    l35.add('reliability_'+name,r.selected,'attainment',visited,r36b.arms[name].sequential.correct,'q35Prefix')
  }

  // Q37–38. Distinguish charging a pair as two slots from buying just one bit.
  const q37=study('quaternary'), r37=result('quaternary'), r38=result('alphabet')
  const ix=idx(ids).filter(i=>ratings.readUInt16LE(304*ids[i])!==65535)
  assert.deepEqual(q37.eligible,ix)
  assert.equal(ix.length,split==='original'?117:126)
  const offset=(i,j)=>304*ids[ix[i]]+4*j
  const changed={
    items:ix.map(i=>items[i]),gold:ix.map(i=>gold[i]),
    lookup:(i,j)=>ratings.readUInt16LE(offset(i,j))>=300
  }
  for (const mode of ['strict','paired']) {
    const {history,choices}=q37[mode], strict=mode==='strict'
    const ledger=ix.map(()=>[])
    for (const [step,[i,id]] of q37.order.slice(0,strict?353:705).entries()) {
      const lv=ratings.readUInt16LE(offset(i,field(id))+2)
      ledger[i].push([id,strict&&step===352?-2:lv===65535?-1:+(lv>=400)])
    }
    assert.deepEqual(ledger,history)
    const name='ratings_'+mode
    const l=register(name,history.map(r=>r.map(t=>t[0])),changed,strict?705:1410)
    l.summary.missing=count(history.flat(),r=>r[1]===-1)
    l.summary.unpaidLevel=count(history.flat(),r=>r[1]===-2)
    assert.equal(l.summary.fields,strict?353:705)
    assert.equal(l.summary.missing,r37[mode].missing)
    assert.equal(l.summary.unpaidLevel,strict?1:0)
    assert.equal(2*l.summary.fields-l.summary.unpaidLevel,l.summary.charged)
    assert.equal(l.summary.attainable,r37[mode].attainable)
    assert.equal(l.summary.attainable,r38[mode].attainable)
    const q38=study('alphabet','-'+mode).predictions
    schedules[name].raw={}
    for (const [arm,control] of [['q35','all'],['binary','q35'],['main','binary'],['fixed','main'],['adaptive','fixed']]) {
      const newer=arm==='fixed'||arm==='adaptive'
      const archived=(newer?r38:r37)[mode].arms[arm]
      const pairs=(newer?q38:choices).map((r,i)=>{
        const [raw,a,w]=r[arm]
        validatePath(changed.items[i],l.proofs[i].paid,[a,w])
        return [raw,a]
      })
      const raw=pairs.map(r=>r[0]), selected=pairs.map(r=>r[1])
      schedules[name].raw[arm]=raw
      const s=l.add(arm,selected,control,undefined,archived.correct)
      const gated=paired(changed.gold,selected,raw)
      s.rawCorrect=s.correct-gated.net
      s.gated=gated
      s.rawCorrectNoPaidWitness=count(raw,(c,i)=>c===changed.gold[i]&&l.proofs[i].oracle===null)
      assert.equal(s.rawCorrect,archived.raw)
    }
  }

  // Equal-price native readout after changing only the recorded purchases.
  const buyers=['greedy','q30_sphere','q32','q33_plain','q33','q35']
  const buyerChanges={}
  for (const b of buyers) {
    assert.equal(summaries[b].charged,705)
    const {proofs,choices}=schedules[b]
    const change=paired(gold,choices.all,schedules.greedy.choices.all)
    const opened=count(proofs,(r,i)=>r.oracle!==null&&schedules.greedy.proofs[i].oracle===null)
    const closed=count(proofs,(r,i)=>r.oracle===null&&schedules.greedy.proofs[i].oracle!==null)
    assert.equal(opened-closed,summaries[b].attainable-summaries.greedy.attainable)
    buyerChanges[b]={opened,closed,...change}
  }
  const q35bridge={
    purchased:paired(gold,l35.choices.all,schedules.greedy.choices.all),
    retained:paired(gold,q35.selected,l35.choices.all),
    total:paired(gold,q35.selected,schedules.greedy.choices.all)
  }
  assert.equal(q35bridge.total.net,q35bridge.purchased.net+q35bridge.retained.net)
  const nFamilies=groups.size
  return {
    totals:{n:ids.length,nFamilies,schedules:summaries,buyerChanges,q35bridge},
    decisions:{ids,reference,classes,gold,eligible:ix,schedules},
  }
}

// Use the exact title bank consumed by the native prior. These diagnostics are
// row-relative similarities, not class scores. No target labels enter them.
function cosines({original,reverse}) {
  assert.deepEqual(original.reference,reverse.ids)
  assert.deepEqual(original.ids,reverse.reference)
  const X=idx(rows).map(i=>{
    const x=Float64Array.from(range(1024),j=>vectors.readFloatLE(i*4096+4*j))
    const norm=Math.sqrt(x.reduce((s,t)=>s+t*t,0))
    return x.map(t=>t/norm)
  })
  const gram=original.ids.map(i=>original.reference.map(j=>{
    let dot=0,d2=0
    for (let k=0;k<1024;k++) {
      dot+=X[i][k]*X[j][k]
      d2+=(X[i][k]-X[j][k])**2
    }
    assert.ok(Math.abs(dot-(1-d2/2))<1e-13)
    return dot
  }))
  const buf=Buffer.alloc(430*442*2*8)
  let pos=0
  for (const matrix of [gram,idx(gram[0]).map(j=>gram.map(r=>r[j]))]) {
    for (const row of matrix) {
      const max=Math.max(...row)
      for (const v of row) pos=buf.writeDoubleLE(v-max,pos)
    }
  }
  assert.equal(pos,buf.length)
  // Q33's centered view scores are 20 times a difference of cosine values.
  // Verify against a separate mean of scalar similarities before publishing.
  const stats=Buffer.alloc(872*3*22*8)
  pos=0
  for (const {ids,reference,classes} of [original,reverse]) {
    assert.deepEqual(anchors.map(a=>a[0]),classes)
    const center=new Float64Array(1024)
    for (const i of reference) X[i].forEach((v,j)=>center[j]+=v/reference.length)
    for (const [k,view] of views.entries()) {
      assert.equal(view.column,k+1)
      for (const encoded of view.f32le) {
        const v=Buffer.from(encoded,'base64')
        assert.equal(v.length,4096)
        const a=Float64Array.from(range(1024),j=>v.readFloatLE(j*4))
        const n=Math.sqrt(a.reduce((s,t)=>s+t*t,0))
        const vec=a.map(t=>t/n)
        const cos=i=>X[i].reduce((s,t,j)=>s+t*vec[j],0)
        const mean=reference.reduce((s,i)=>s+cos(i),0)/reference.length
        for (const i of ids) {
          const gap=X[i].reduce((s,t,j)=>s+(t-center[j])*vec[j],0)
          assert.ok(Math.abs(gap-(cos(i)-mean))<1e-13)
          pos=stats.writeDoubleLE(gap,pos)
        }
      }
    }
  }
  assert.equal(pos,stats.length)
  return {'cosine.f64.gz':buf,'views.f64.gz':stats}
}

function tests() {
  assert.equal(majority([4,2,2,4]),4)
  assert.equal(majority([2,4,2,4,7]),2)
  assert.equal(majority([3,7,7,2]),7)
  assert.deepEqual(paired([1,2,3,4],[1,1,2,4],[2,2,1,4]),{plus:1,minus:1,lateral:1,net:0})
  assert.throws(()=>validateHistory([2,2],()=>true))
  assert.throws(()=>validateHistory([2],()=>false))
  assert.throws(()=>validateHistory([77],()=>true))
  const t={model:{rates:[[.9,.1],[.1,.9]],mate:[-1,-1]},p:[.4,.6]}
  assert.throws(()=>validatePath(t,[1],[0,[2]]))
  assert.throws(()=>validatePath(t,[1],[1,[1]]))
  const r=visit(t,[2,1],0)
  assert.deepEqual(r.prefix,[1,1,1])
  assert.deepEqual(r.oracle,[1])
  assert.deepEqual(visit(t,[],1).oracle,[])
  assert.equal(visit(t,[],0).oracle,null)
}

const [action,path,...rest]=process.argv.slice(2)
const check=action==='--check'
assert.ok(!rest.length&&((check&&!path)||(action==='--output'&&path)), 'use --check or --output NEW_DIRECTORY')
tests()
const folder=check?join(root,'revisit/paid'):path
if (!check) mkdirSync(folder)
const scores={}, receipts={}
for (const split of ['original','reverse']) {
  const {totals,decisions}=splitRun(split)
  scores[split]=totals
  receipts[split]=decisions
  for (const [dir,suffix] of [['contrast','fit'],['attainment','fit'],['memory','fit'],['memory','nested'],['reliability','fit'],['quaternary','fit'],['alphabet','fit'],['alphabet','rules']]) {
    source(dir+'/'+split+'-'+suffix+'.json')
  }
}
const buffers={
  ...cosines(receipts),
  'decisions.json.gz':Buffer.from(JSON.stringify(receipts)+'\n'),
  'results.json':Buffer.from(JSON.stringify(scores,null,2)+'\n'),
}
const receipt={
  sources:hashes,
  uncompressed:Object.fromEntries(Object.entries(buffers).map(([name,buf])=>[name,digest(buf)]))
}
buffers['receipt.json']=Buffer.from(JSON.stringify(receipt,null,2)+'\n')
for (const [name,buf] of Object.entries(buffers)) {
  const dest=join(folder,name), zip=name.endsWith('.gz')
  if (check) {
    const saved=readFileSync(dest)
    assert.equal(digest(zip?gunzipSync(saved):saved),digest(buf),name+' mismatch')
  } else writeFileSync(dest,zip?gzipSync(buf,{level:9}):buf,{flag:'wx'})
}
console.log('Q29–38 checked both directions and both rating prices, 380120 title and 57552 view differences')
