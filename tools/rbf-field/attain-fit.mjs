// Q35. Estimate P(answer | candidate, title, disclosed history) on reference families.
import {fit,start,observe,decide} from './adaptive.mjs'
import {range,random,dot,field,fitSoftmax} from './retain-fit.mjs'

const unit=v=>{const n=Math.sqrt(dot(v,v));return Float64Array.from(v,x=>x/n)}
const logit=p=>Math.log(p/(1-p))
const names=['intercept','activity','global','group','pairedShift','title','history','localGroup']

export function neighborhood(rows,model) {
  const C=model.classes, J=range(model.rates.length)
  const bank=rows.map(r=>({x:unit(r.vector),bits:r.bits,c:C.indexOf(r.label)}))
  const global=J.map(j=>logit((1+rows.reduce((s,r)=>s+r.bits[j],0))/(rows.length+2)))
  return v=>{
    const x=unit(v), sims=bank.map(r=>dot(x,r.x))
    const top=Math.max(...sims)
    const title=sims.map(s=>Math.exp(25*(s-top)))
    // The two global neighbors vary with the title, then with disclosed bits.
    function means(weights,group=-1) {
      const sum=new Float64Array(J.length)
      let n=0
      for (let i=0;i<bank.length;i++) {
        const r=bank[i]
        if (group!==-1&&r.c!==group) continue
        const w=weights[i]
        n+=w
        for (let j=0;j<sum.length;j++) sum[j]+=w*r.bits[j]
      }
      return J.map(j=>logit((sum[j]+.5)/(n+1)))
    }
    const text=means(title)
    return (h,all)=>{
      const joint=bank.map((r,i)=>{
        let s=0
        for (const id of h) s+=r.bits[field(id)]===+(id>0)?1:-1
        return title[i]*Math.exp(.65*s/Math.sqrt(h.length||1))
      })
      const local=means(joint), cache=[]
      return (c,j)=>{
        if (!all.rates[j]) throw Error('cannot forecast disclosed field')
        const group=cache[c]??=means(joint,c)
        const rate=logit(model.rates[j][c])
        return [1,+(j>=35),global[j],rate,logit(all.rates[j][c])-rate,text[j],
          local[j]-text[j],group[j]]
      }
    }
  }
}

export const probability=(features,w)=>1/(1+Math.exp(-dot(features,w)))
export function train(rows) {
  const rng=random(3501), folds=[], byFamily=new Map(), counts=new Map()
  for (const f of [...new Set(rows.map(r=>r.family))].sort()) {
    const c=f.slice(0,2), n=counts.get(c)??0
    counts.set(c,n+1)
    byFamily.set(f,n%4)
  }
  const examples=[],zero=names.map(()=>0)
  for (const k of range(4)) {
    const ref=rows.filter(r=>byFamily.get(r.family)!==k)
    const test=rows.filter(r=>byFamily.get(r.family)===k)
    const m=fit(ref), query=neighborhood(ref,m)
    if (m.classes.length!==22) throw Error('missing major group')
    folds.push([ref.length,test.length])
    for (const r of test) {
      const ctx=query(r.vector),c=m.classes.indexOf(r.label),h=[]
      let all=start(m,m.prior(r.vector))
      for (let i=0;i<=12;i++) {
        if ([0,2,6,12].includes(i)) {
          const features=ctx(h,all)
          for (const [j,rate] of all.rates.entries()) if (rate)
            examples.push({x:[zero,features(c,j)],y:r.bits[j]})
        }
        if (i===12) break
        let j=decide(all,22-i,0,'one').j
        if (j===null) do {j=Math.floor(rng()*76)} while (!all.rates[j])
        const bit=!!r.bits[j]
        all=observe(all,j,bit)
        h.push((j+1)*(bit?1:-1))
      }
    }
  }
  return {folds,n:examples.length,names,w:fitSoftmax(examples)}
}
