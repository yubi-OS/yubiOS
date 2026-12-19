// Q30. Pure policy on the title prior, reference profiles and verified bits.
import {winner} from './adaptive.mjs'

const EPS = 1e-12
export const modes = ['sphere','mean','paired','profile','sphereOne','greedy']
const maximum = p => p[winner(p)]
const stop = s => ({j:null, value:maximum(s.p), spend:0, depth:0})

export function midpoint(a,b) {
  const yes = Math.sqrt(a)+Math.sqrt(b)
  const no = Math.sqrt(1-a)+Math.sqrt(1-b)
  return yes*yes/(yes*yes+no*no)
}

export function initial(model,p,mode) {
  if (!modes.includes(mode)) throw Error('unknown fusion mode')
  const useProfiles = !['greedy','paired'].includes(mode)
  const weights = useProfiles ? model.profiles.map(rows =>
    new Float64Array(rows.length).fill(1/rows.length)) : null
  return {model,p,mode,weights,rates:model.rates.slice()}
}

function profileRate(s,c,j) {
  const w = s.weights[c], bits = s.model.profiles[c]
  let t = 0
  for (let i=0;i<w.length;i++) t += w[i]*bits[i][j]
  return .8*t + .2*s.model.rates[j][c]
}

export function forecast(s,j) {
  const paired = s.rates[j]
  if (!paired) throw Error('unavailable field')
  if (!s.weights) return paired
  return paired.map((a,c) => {
    const b = profileRate(s,c,j)
    if (s.mode === 'profile') return b
    return s.mode === 'mean' ? (a+b)/2 : midpoint(a,b)
  })
}

export function update(s,j,bit,r=forecast(s,j)) {
  if (!Number.isInteger(j) || !s.rates[j] || typeof bit !== 'boolean')
    throw Error('expected a fresh verified field')
  const {model,p} = s
  let mass = 0
  const q = p.map((v,c) => {
    const t = v*(bit ? r[c] : 1-r[c])
    mass += t
    return t
  })
  if (!(mass>0)) throw Error('impossible branch')
  for (let c=0;c<q.length;c++) q[c] /= mass
  const rates = s.rates.slice()
  rates[j] = null
  const k = model.mate[j]
  if (k >= 0 && rates[k]) rates[k] = model.conditional[j][+bit]
  const weights = s.weights && s.weights.map((w,c) => {
    const rows = model.profiles[c], base = .2*model.rates[j][c]
    const out = new Float64Array(w.length)
    let norm = 0
    for (let i=0;i<w.length;i++) {
      const a = .8*rows[i][j]+base
      out[i] = w[i]*(bit ? a : 1-a)
      norm += out[i]
    }
    for (let i=0;i<w.length;i++) out[i] /= norm
    return out
  })
  return {...s,p:q,rates,weights}
}

function entropy(a) {
  return a<=0 || a>=1 ? 0 : -a*Math.log2(a)-(1-a)*Math.log2(1-a)
}

function single(s,j,price,info) {
  const r = forecast(s,j)
  let hi = 0, lo = 0, prob = 0, h = 0
  for (let c=0;c<s.p.length;c++) {
    const y = s.p[c]*r[c]
    prob += y
    hi = Math.max(hi,y)
    lo = Math.max(lo,s.p[c]-y)
    if (info) h += s.p[c]*entropy(r[c])
  }
  return {j,r,prob,mi:info ? entropy(prob)-h : 0,value:hi+lo-price,depth:1,spend:1}
}

// Exact finite recursion on the specified menu. Stop is always a legal leaf.
export function tree(s,menu,left,price) {
  let best = stop(s)
  if (!left || best.value+price >= 1-EPS) return best
  for (const j of menu) {
    if (!s.rates[j]) continue
    let o = single(s,j,price,false)
    if (left>1) {
      const branches = [false,true].map(z => tree(update(s,j,z,o.r),menu,left-1,price))
      const avg = key => (1-o.prob)*branches[0][key]+o.prob*branches[1][key]
      o = {...o,branches,value:avg('value')-price,spend:1+avg('spend'),
        depth:1+Math.max(...branches.map(b => b.depth))}
    }
    if (o.value>best.value+EPS) best = o
  }
  return best
}

export function plan(s,left,price=.005) {
  if (!Number.isInteger(left) || left<0 || left>22 || !Number.isFinite(price) || price<0)
    throw Error('invalid price or budget')
  let best = stop(s)
  if (!left) return best
  const combo = !['greedy','sphereOne'].includes(s.mode) && left>=2
  const offers = []
  let maxGain = 0
  for (let j=0;j<s.rates.length;j++) if (s.rates[j]) {
    const o = single(s,j,price,combo)
    offers.push(o)
    maxGain = Math.max(maxGain,o.value+price-maximum(s.p))
    if (o.value>best.value+EPS) best = o
  }
  if (best.j===null && combo && offers.length>=2) {
    const menu = offers.sort((a,b) => b.mi-a.mi || a.j-b.j).slice(0,8).map(o => o.j)
    best = tree(s,menu,Math.min(left,3),price)
  }
  return {...best,maxGain}
}

// Stay on a chosen contingent branch until its leaf, then reopen the full menu.
export function begin(model,p,mode,price=.005) {
  const s = initial(model,p,mode)
  return {s,price,paid:0,offer:plan(s,22,price),continuing:false}
}

export function advance(session,bit) {
  const {offer,price} = session
  if (offer.j === null) throw Error('already stopped')
  const s = update(session.s,offer.j,bit,offer.r)
  const paid = session.paid+1
  const branch = offer.branches?.[+bit]
  const continuing = branch?.j != null
  return {s,price,paid,continuing,offer:continuing ? branch : plan(s,22-paid,price)}
}

export function request({model,fields},item,mode='sphere') {
  if (!item || !Array.isArray(item.vector) || item.vector.length!==1024 ||
      !item.vector.every(Number.isFinite) || Object.keys(item).some(k=>!['vector','history'].includes(k)) ||
      ('history' in item && !Array.isArray(item.history))) throw Error('expected vector and optional history')
  const p = model.prior(item.vector)
  let session = begin(model,p,mode)
  for (const entry of item.history ?? []) {
    const j = session.offer.j
    if (j===null || !Array.isArray(entry) || entry.length!==2 || entry[0]!==fields[j][0])
      throw Error('history does not follow this policy')
    session = advance(session,entry[1])
  }
  const {offer:o,s,paid,continuing} = session
  const name = a => a.j===null ? null : fields[a.j]
  return {advisory:true,mode,initial:model.classes[winner(p)],current:model.classes[winner(s.p)],
    paid,threshold:3,action:o.j===null?'stop':o.depth===1?'one':'combination',
    continuing,question:name(o),depth:o.depth,expectedChecks:o.spend,
    net:o.value-maximum(s.p),maxSingleGain:o.maxGain,
    ifNoThenYes:o.branches?.map(name)}
}
