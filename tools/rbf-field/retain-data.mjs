import {readFileSync} from 'node:fs'
import {load,dataset} from './fusion-study.mjs'
import {bank} from './retain-fit.mjs'

export function panel(split) {
  const {data,answer,ids}=dataset(split)
  const rows=load('repair/occupations.json').rows
  const skills=load('transitions/skills.json').rows
  const buf=readFileSync(new URL('../../papers/data/rbf-field/repair/vectors.f32',import.meta.url))
  const vector=i=>Float32Array.from({length:1024},(_,k)=>buf.readFloatLE(4096*i+4*k))
  const ref=rows.flatMap(([code,,,activities],i)=>ids.includes(i)?[]:[{
    vector:vector(i),label:code.slice(0,2),family:code.slice(0,6),
    bits:Array.from(skills[i][1]+activities,Number)
  }])
  const {title}=bank(ref,data.model)
  return {data,answer,ids,ref,title,vector}
}
