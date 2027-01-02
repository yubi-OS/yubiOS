import {reader} from './allocate-fit.mjs'
import {partition} from './memory-folds.mjs'
import {base} from './contrast-fit.mjs'
import {fitSoftmax,random} from './retain-fit.mjs'
import {start,decide,observe} from './adaptive.mjs'
import {build,arms} from './alphabet-kernel.mjs'

export function design(item,h,kernel) {
  const X=base(item,h.map(([id])=>id)), extra=kernel.query(h)
  return name=>X.map((x,c)=>[...x,extra[name][c]])
}
export function train(rows,views) {
  const examples=[],rng=random(3701),folds=[]
  for (const {bank,queries} of partition(rows)) {
    const families=new Set(bank.map(r=>r.family))
    if (queries.some(r=>families.has(r.family))) throw Error('family overlap')
    const {title,model}=reader(bank,views)
    const kernel=build(bank,model.classes)
    folds.push({n:bank.length,held:queries.length,scale:kernel.scale,choices:kernel.rules.map(r=>r.adaptive.q)})
    for (const r of queries) {
      const item=title(r.vector),y=model.classes.indexOf(r.label),h=[]
      let s=start(model,item.p)
      for (let i=0;i<=76;i++) {
        if ([0,1,3,7,15,22,76].includes(i)) examples.push({features:design(item,h,kernel),y})
        if (i===76) break
        let j=i<22?decide(s,22-i,0,'one').j:null
        if (j===null) do { j=Math.floor(76*rng()) } while (!s.rates[j])
        const b=!!r.bits[j]
        s=observe(s,j,b)
        h.push([(j+1)*(b?1:-1),...r.raw[j]])
      }
    }
    console.log('family fold',folds.length)
  }
  const fit={}
  for (const name of arms) {
    fit[name]=fitSoftmax(examples.map(({features,y})=>({x:features(name),y})))
    console.log('fit',name)
  }
  return {folds,examples:examples.length,fit}
}
