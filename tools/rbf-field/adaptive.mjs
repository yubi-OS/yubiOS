// Q29. Pure, synchronous policy. No test answers, labels, paths or filesystem.
const EPS = 1e-12
const sum = a => a.reduce((s, x) => s + x, 0)
const range = n => Array.from({length: n}, (_, i) => i)
export function winner(p) {
  let k = 0
  for (let i = 1; i < p.length; i++) if (p[i] > p[k]) k = i
  return k
}

function unit(v) {
  if (v.length !== 1024 || !v.every(Number.isFinite)) throw Error('invalid CLS vector')
  const x = Float64Array.from(v, Math.fround)
  const norm = Math.sqrt(x.reduce((s, a) => s + a*a, 0))
  if (!Number.isFinite(norm) || !norm) throw Error('invalid norm')
  return x.map(a => a / norm)
}

function dist(a, b) {
  let d = 0
  for (let i = 0; i < a.length; i++) d += (a[i]-b[i]) ** 2
  return d
}

// Same normalized kernel centroids and power as reachability.inputs.
export function fit(rows) {
  const classes = [...new Set(rows.map(r => r.label))].sort()
  const bank = rows.map(r => unit(r.vector))
  const groups = classes.map(c => rows.flatMap((r, i) => r.label === c ? [i] : []))
  const ds = []
  for (let i = 0; i < bank.length; i++)
    for (let j = 0; j < i; j++) ds.push(dist(bank[i], bank[j]))
  ds.sort((a,b) => a-b)
  const gamma = 4 / (ds[Math.floor((ds.length-1)/2)] + ds[Math.floor(ds.length/2)])
  const kernel = (a,b) => Math.exp(-gamma * dist(a,b))
  const norms = groups.map(g => Math.sqrt(sum(g.map(i =>
    sum(g.map(j => kernel(bank[i],bank[j])))))))
  function prior(vector) {
    const x = unit(vector)
    const weights = groups.map((g,c) => (sum(g.map(i => kernel(x,bank[i]))) / norms[c]) ** 20)
    const total = sum(weights)
    return weights.map(w => w / total)
  }
  return {classes, prior, ...answerLaw(groups.map(g => g.map(i => rows[i].bits)))}
}

// Disjoint blocks give a consistent joint law at every point in a trajectory.
export function answerLaw(groups) {
  const fields = range(groups[0][0].length)
  const counts = fields.map(j => groups.map(g => sum(g.map(x => x[j]))))
  const rates = fields.map(j => counts[j].map((n,c) => (n+1)/(groups[c].length+2)))
  const edges = []
  for (const j of fields) for (let k = 0; k < j; k++) {
    let xy = 0, xx = 0, yy = 0
    const both = groups.map((g,c) => {
      const a = counts[j][c], b = counts[k][c], n = g.length
      const t = sum(g.map(x => x[j]*x[k]))
      xy += t - a*b/n
      xx += a - a*a/n
      yy += b - b*b/n
      return ((t+.5)/(n+2) + rates[j][c]*rates[k][c])/2
    })
    if (xx*yy > 0 && Math.abs(xy) > EPS)
      edges.push({j,k,weight:Math.abs(xy)/Math.sqrt(xx*yy),both})
  }
  const mate = fields.map(() => -1), joint = [], conditional = []
  for (const {j,k,both} of edges.sort((a,b) => b.weight-a.weight)) {
    if (mate[j] !== -1 || mate[k] !== -1) continue
    for (const [a,b] of [[j,k],[k,j]]) {
      mate[a] = b
      joint[a] = both
      conditional[a] = [0,1].map(z => both.map((v,c) =>
        z ? v/rates[a][c] : (rates[b][c]-v)/(1-rates[a][c])))
    }
  }
  return {rates, mate, joint, conditional}
}

export function start(model, p, dependent = true) {
  return {model, p, rates:model.rates.slice(), dependent}
}

export function observe(state,j,bit) {
  const {model,p,rates,dependent} = state
  if (!Number.isInteger(j) || !rates[j] || typeof bit !== 'boolean')
    throw Error('expected one fresh field and a verified boolean')
  const mass = p.map((v,c) => v * (bit ? rates[j][c] : 1-rates[j][c]))
  const total = sum(mass)
  const next = rates.slice()
  next[j] = null
  const k = model.mate[j]
  if (dependent && k >= 0 && next[k]) next[k] = model.conditional[j][+bit]
  return {model, dependent, rates:next, p:mass.map(x => x/total)}
}

// Values below are in units of correct predictions. The branch arrays
// carry joint mass, so the second price is multiplied by branch probability.
export function decide(state, left, price = .005, mode = 'long') {
  if (!Number.isInteger(left) || left < 0 || left > 22 || !Number.isFinite(price) ||
      price < 0 || !['one','two','long','fixed'].includes(mode)) throw Error('bad policy')
  const {model,p,rates,dependent} = state
  const initial = winner(p), stop = p[initial]
  let best = {j:null, value:stop, kind:'stop', gain:0}
  if (!left || (mode !== 'fixed' && stop + price >= 1-EPS)) return best
  const fields = range(rates.length).filter(j => rates[j])
  const single = [], second = [], next = [], yes = []
  for (const j of fields) {
    const a = p.map((v,c) => v*rates[j][c])
    yes[j] = a
    const b = p.map((v,c) => v-a[c])
    const hi = a[winner(a)], lo = b[winner(b)]
    const mass = sum(a)
    single[j] = hi+lo
    second[j] = [lo,hi]
    next[j] = [null,null]
    if (mode !== 'fixed' && single[j]-price > best.value+EPS)
      best = {j, value:single[j]-price, kind:'one', gain:single[j]-stop}
    yes[j].mass = mass
  }
  if (left < 2 || mode === 'one') return best
  function improve(j,z,value,k) {
    if (value > second[j][z]+EPS) {
      second[j][z] = value
      next[j][z] = k
    }
  }
  // Each unordered pair supplies both possible first actions.
  for (const j of fields) for (const k of fields) {
    if (k >= j) break
    const table = dependent && model.mate[j] === k ? model.joint[j] : null
    let aa = 0, ab = 0, ba = 0, bb = 0
    for (let c = 0; c < p.length; c++) {
      const a = yes[j][c], b = yes[k][c]
      const both = table ? p[c]*table[c] : a*rates[k][c]
      aa = Math.max(aa,both)
      ab = Math.max(ab,a-both)
      ba = Math.max(ba,b-both)
      bb = Math.max(bb,p[c]-a-b+both)
    }
    if (mode === 'fixed') {
      const value = aa+ab+ba+bb-2*price
      if (best.j === null || value > best.value+EPS)
        best = {j:k, k:j, value, kind:'fixed', gain:single[k]-stop}
      continue
    }
    improve(j,1,aa+ab-price*yes[j].mass,k)
    improve(j,0,ba+bb-price*(1-yes[j].mass),k)
    improve(k,1,aa+ba-price*yes[k].mass,j)
    improve(k,0,ab+bb-price*(1-yes[k].mass),j)
  }
  if (mode === 'fixed') return best
  for (const j of fields) {
    const value = sum(second[j])-price
    if (value > best.value+EPS)
      best = {j, value, kind:'two', gain:single[j]-stop, next:next[j]}
  }
  if (mode !== 'long' || left < 3) return best

  // One candidate chain per rival. At every prefix count the probability
  // of a correct stop off the chain and pay only for branches reached.
  for (let rival = 0; rival < p.length; rival++) {
    if (rival === initial) continue
    let s = state, mass = 1, banked = 0
    const path = []
    for (let depth = 1; depth <= left; depth++) {
      if (banked + mass*(1-price) <= best.value+EPS) break
      let j = -1, delta = 0
      for (const k of fields) {
        const r = s.rates[k]
        if (!r) continue
        const d = r[rival]-r[initial]
        if (Math.abs(d) > Math.abs(delta)+EPS) {delta = d; j = k}
      }
      if (j < 0) break
      const bit = delta > 0
      path.push([j,bit])
      const other = s.p.map((v,c) => v*(bit ? 1-s.rates[j][c] : s.rates[j][c]))
      banked += mass*(other[winner(other)]-price)
      mass *= 1-sum(other)
      s = observe(s,j,bit)
      const value = banked + mass*s.p[winner(s.p)]
      if (depth >= 3 && value > best.value+EPS) {
        const first = path[0][0]
        best = {j:first, value, kind:'chain', gain:single[first]-stop, path:path.slice(), rival}
      }
    }
  }
  return best
}
