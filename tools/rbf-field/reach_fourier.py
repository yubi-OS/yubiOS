"""Q28. Blind subset rankings via Walsh expansion of irreducible winner events."""
import argparse
from itertools import combinations, product
import json
from pathlib import Path

import numpy as np

import reachability as r
from transition_input import digest


def prompts(fields):
    return [" and ".join(fields[j][1] for j in pair) for pair in r.subsets(len(fields),2)]


def receipt(fields,raw):
    texts = prompts(fields)
    return dict(model="@cf/baai/bge-m3",service="Cloudflare Workers AI",pooling="cls",
                encoding="float32-le",shape=[len(texts),1024],sha256=digest(raw),
                prompts_sha256=digest(json.dumps(texts,ensure_ascii=False).encode()))


def semantic(f):
    raw = (r.ROOT/"pairs.f32").read_bytes()
    if receipt(f["fields"],raw)!=r.t.q.load(r.ROOT/"receipt.json"):
        raise ValueError("changed pair bank")
    v = r.t.q.checked_vectors(np.frombuffer(raw,"<f4").reshape(-1,1024),len(prompts(f["fields"])))
    n,m = len(f["bank"]),len(f["x"])
    y = r.t.q.normalize(np.vstack([f["bank"],f["x"],v]))
    charts = r.t.q.project(y,np.arange(len(y))<n)[0]
    return {name:points[n:n+m]@points[n+m:].T for name,points in charts.items()}


def scores(p,rates,k):
    """Question order follows field index. No replies or query labels enter."""
    if k not in (2,3):
        raise ValueError("use a pair or triple")
    d = rates.shape[1]
    sets = r.subsets(d,k)
    free = int(p.argmax())
    # Index every one- and two-answer proper face by its fields and branch bits.
    like = np.stack([1-rates.T,rates.T])
    single = p*like
    one = single.argmax(2)
    separate = single.max(2).sum(0)-p.max()
    if k==3:
        two = (single[:,:,None,None,:]*like[None,None,:,:,:]).argmax(-1)
    degrees = np.zeros((k+1,len(sets)))
    exact = np.zeros(len(sets))
    joint = np.zeros(len(sets))
    rows = np.arange(len(sets))
    for bits in product((0,1),repeat=k):
        mass = single[bits[0],sets[:,0]]
        for j in range(1,k):
            mass *= like[bits[j],sets[:,j]]
        b = mass.argmax(1)
        best = mass[rows,b]
        joint += best
        keep = b!=free
        for j in range(k):
            keep &= b!=one[bits[j],sets[:,j]]
        if k==3:
            for j,h in combinations(range(k),2):
                keep &= b!=two[bits[j],sets[:,j],bits[h],sets[:,h]]
        exact += keep*best
        # Each matching branch contributes p_b/2^k times the elementary
        # symmetric polynomials of (2z_j-1)(2r_bj-1) to the signed degrees.
        moment = [2*like[z,sets[:,j],b]-1 for j,z in enumerate(bits)]
        weight = keep*p[b]/(2**k)
        degrees[0] += weight
        degrees[1] += weight*sum(moment)
        degrees[2] += weight*sum(a*c for a,c in combinations(moment,2))
        if k==3:
            degrees[3] += weight*moment[0]*moment[1]*moment[2]
    if not np.allclose(degrees.sum(0),exact,atol=2e-14,rtol=1e-12):
        raise ArithmeticError("Walsh reconstruction mismatch")
    return {**{"degree"+str(i):v for i,v in enumerate(degrees.cumsum(0))},
            "joint":joint-p.max(),"additive":separate[sets].sum(1)}


def forecast(panel,k,f):
    sem = semantic(f) if panel=="skills" and k==2 else {}
    out = {}
    for i,p in enumerate(f["p"]):
        values = scores(p,f["rates"],k)
        for name,v in sem.items():
            values[name] = v[i]
        for name,v in values.items():
            out.setdefault(name,[]).append(v.round(12))
    return {name:np.stack(v) for name,v in out.items()}


def seal(values):
    # The lock commits every index and score of the first choice.
    return {key:dict(indices=a.argmax(1).tolist(),values=a.max(1).round(10).tolist())
            for key,a in values.items()}


def freeze():
    locks = {}
    for panel in r.PANELS:
        f = r.inputs(panel)
        for k in (2,3):
            locks[panel+str(k)] = seal(forecast(panel,k,f))
    return locks


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze",type=Path,required=True)
    args = parser.parse_args()
    args.freeze.write_text(json.dumps(freeze(),separators=(",",":"))+"\n")
