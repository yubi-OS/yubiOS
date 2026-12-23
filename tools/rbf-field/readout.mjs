// Question 9. Source order breaks distance and vote ties deterministically.
import { dot, lens, medianGamma, rbf, sqdist, unit } from "./core.mjs";

export function analyzeReadout(spec) {
  const { ref, paths, names } = spec;
  const X = spec.X.map(unit), L = lens(X, ref);
  const refs = new Set(ref), field = X.map((_, i) => i).filter(i => !refs.has(i));
  if (refs.size !== ref.length || refs.size < 64 || new Set(names).size !== X.length)
    throw Error("expected 64 or more distinct references and unique source terms");
  const family = i => paths[i][1];
  const parent = i => paths[i].at(-2);
  const argmin = (ids, fn) => {
    let best = ids[0], value = fn(best);
    for (const i of ids.slice(1)) { const v = fn(i); if (v < value) { best = i; value = v; } }
    return best;
  };
  let inverseError = 0;
  L.Y.forEach((y, i) => {
    const h = dot(y,L.pole), w = y.map((v,j)=>(v-h*L.pole[j])/(L.s*(1+h)));
    const u = dot(w,w);
    inverseError = Math.max(inverseError, Math.hypot(...w.map((v,j)=>(2*v+(1-u)*L.pole[j])/(1+u)-X[i][j])));
  });
  if (!(inverseError < 1e-10)) throw Error("inverse lens failed");
  const out = { names, paths, reference:ref, field, inverseError, charts:{} };
  const predictions = {};
  for (const [chart,A] of [["native",X],["lensed",L.Y]]) {
    const D = sqdist(A), gamma = medianGamma(D,ref), K = rbf(D,gamma);
    const centers = [ref[0]], nearest = D[ref[0]].slice();
    while (centers.length < 64) {
      const c = argmin(ref, i => -nearest[i]);
      if (nearest[c] <= 0) throw Error("insufficient distinct directions");
      centers.push(c);
      for (const i of ref) nearest[i] = Math.min(nearest[i], D[c][i]);
    }
    const profiles = K.map(row => centers.map(c => row[c]));
    const profileDistance = (i,r) => profiles[i].reduce((s,v,j)=>s+(v-profiles[r][j])**2,0);
    const groups = new Map(), keys = [];
    for (let i=0;i<X.length;i++) {
      const key = [16,64].map(n => argmin(centers.slice(0,n), c => -K[i][c])).join("/");
      keys.push(key);
      if (!groups.has(key)) groups.set(key,{reference:[],field:[],votes:{}});
      const g = groups.get(key);
      g[refs.has(i)?"reference":"field"].push(i);
      if (refs.has(i)) g.votes[family(i)] = (g.votes[family(i)] || 0) + 1;
    }
    for (const g of groups.values())
      g.label = Object.keys(g.votes).sort((a,b)=>g.votes[b]-g.votes[a] || a.localeCompare(b))[0] || null;
    let exactIdentity=0, exactParent=0, profileParent=0, familyCorrect=0, abstained=0;
    predictions[chart]=[];
    const neighbors=field.map(i=>{
      const exact=argmin(ref,r=>D[i][r]), approx=argmin(ref,r=>profileDistance(i,r));
      const predicted=groups.get(keys[i]).label;
      exactIdentity+=Number(exact===approx);
      exactParent+=Number(parent(exact)===parent(i));
      profileParent+=Number(parent(approx)===parent(i));
      familyCorrect+=Number(predicted===family(i));
      abstained+=Number(predicted===null);
      predictions[chart].push(predicted===family(i));
      return [exact,approx];
    });
    out.charts[chart]={gamma,centers,patterns:Object.fromEntries(groups),neighbors,
      metrics:{fieldPatterns:new Set(field.map(i=>keys[i])).size,familyCorrect,abstained,
        exactIdentity,exactParent,profileParent}};
  }
  out.familyGains=field.filter((_,j)=>!predictions.native[j] && predictions.lensed[j]).length;
  out.familyLosses=field.filter((_,j)=>predictions.native[j] && !predictions.lensed[j]).length;
  return out;
}
