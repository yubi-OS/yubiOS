// Evaluation-side data loading. Only reference profiles enter the model.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {prepare} from './adaptive-study.mjs'
import {winner} from './adaptive.mjs'
import {begin,advance} from './fusion.mjs'

const raw = file => readFileSync(new URL('../../papers/data/rbf-field/'+file,import.meta.url))
export const load = file => JSON.parse(raw(file))
const hash = file => createHash('sha256').update(raw(file)).digest('hex')
const receipt = load('repair/receipt.json')
assert.equal(hash('repair/vectors.f32'),receipt.sha256)
assert.equal(hash('repair/occupations.json'),receipt.manifest_sha256)
assert.equal(hash('transitions/skills.json'),load('transitions/receipt.json').skills_sha256)
const buf = raw('repair/vectors.f32')
const vectors = Float32Array.from({length:buf.length/4},(_,i)=>buf.readFloatLE(i*4))

export function dataset(split,mask=false) {
  if (!['original','reverse'].includes(split)) throw Error('unknown split')
  const reverse = split === 'reverse'
  const occ = load('repair/occupations.json'), skills = load('transitions/skills.json')
  const held = i => (occ.rows[i][2] < 0) !== reverse
  if (mask) for (let i=0;i<occ.rows.length;i++) if (held(i)) {
    occ.rows[i][3] = '0'.repeat(41)
    skills.rows[i][1] = '0'.repeat(35)
  }
  const {model,priors,fields,ids} = prepare(occ,skills,vectors,reverse)
  model.profiles = model.classes.map(()=>[])
  for (const [i,[code,,,activity]] of occ.rows.entries()) if (!held(i)) {
    const bits = skills.rows[i][1]+activity
    assert.match(bits,/^[01]{76}$/)
    model.profiles[model.classes.indexOf(code.slice(0,2))].push(Uint8Array.from(bits,Number))
  }
  const answer = (i,j) => {
    const k = ids[i]
    const ch = (skills.rows[k][1]+occ.rows[k][3])[j]
    if (!['0','1'].includes(ch)) throw Error('missing bit')
    return ch === '1'
  }
  return {data:{model,fields,priors},ids,answer}
}

export function simulate({model,priors},answer,mode,pool=false) {
  const sessions = priors.map(p=>begin(model,p,mode,pool ? 0 : .005))
  const paths = priors.map(()=>[]), order = []
  const zero = sessions.flatMap((s,i)=>s.offer.maxGain<=1e-12 ? [i] : [])
  function ask(i) {
    const {offer:o,continuing} = sessions[i]
    const bit = answer(i,o.j)
    const t = advance(sessions[i],bit)
    paths[i].push([(bit ? 1 : -1)*(o.j+1),continuing ? -o.depth : o.depth,winner(t.s.p)])
    sessions[i] = t
  }
  if (pool) {
    while (order.length<705) {
      let pick = -1, best = 0
      sessions.forEach(({offer:o,s},i)=>{
        if (o.j===null) return
        const priority = (o.value-s.p[winner(s.p)])/o.spend
        if (priority>best+1e-12) { best = priority; pick = i }
      })
      if (pick<0) break
      order.push(pick)
      ask(pick)
    }
  } else {
    for (let i=0;i<sessions.length;i++) while (sessions[i].offer.j!==null) ask(i)
  }
  return {paths,zero,order,final:sessions.map(t=>model.classes[winner(t.s.p)])}
}
