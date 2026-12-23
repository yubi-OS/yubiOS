"""Q25. Price a Q24 offer, then calibrate its expected net recognition gain."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.special import entr

import recovery as r
from recovery import e
from acquisition import residuals
from calibration_input import ROOT, REV, NESTED, digest, receipt

# A loss of one unit is as costly as a repair is valuable.
RIDGE = 50.
BLOCKS = dict(base=["g","step"],information=["information"],
    occupancy=["top","gap","entropy","uniform_height"]+
        [arm+"_"+k for arm in ("native","powered") for k in ("gibbs_top","gibbs_entropy")],
    geometry=[arm+"_"+k for arm in ("native","powered") for k in
              ("gap","kernel","cosine","local","height","dilation")],
    spectral=[arm+"_"+k for arm in ("native","powered") for k in
              ("walsh1","walsh2","walsh3","sphere123","sphere456")])
FIELDS = sum(BLOCKS.values(),[])
MODES = dict(scalar=["g","step"],information=["information"],full=FIELDS)
for block in ("geometry","spectral","occupancy","information"):
    MODES["without_"+block] = [f for f in FIELDS if f not in BLOCKS[block]]


def data():
    model,locked,sets = r.cohorts()
    nested,original = sets["nested"],sets["original"]
    keys = [v[0] for v in e.q.load(e.BASE/"presets.json")["rows"] if v[2]=="test"]
    keep = np.flatnonzero(~np.isin(keys,nested["groups"]))
    train = {k:np.asarray(v)[keep] for k,v in original.items()}
    meta = e.q.load(ROOT/"terms.json")
    raw = (ROOT/"vectors.f32").read_bytes()
    if (meta["revision"]!=REV or digest((NESTED/"nested.json").read_bytes())!=meta["nested_sha256"]
            or receipt(meta,raw)!=e.q.load(ROOT/"receipt.json")):
        raise ValueError("unmatched Q25 embeddings")
    idx = [v[0] for v in meta["rows"]]
    terms = {k:np.asarray(v)[idx] for k,v in nested.items()}
    terms["x"] = e.q.checked_vectors(np.frombuffer(raw,"<f4").reshape(-1,1024),len(idx))
    return model,locked,train,dict(terms=terms,names=nested)


def frame(model,locked,x,primary):
    """Uses neither labels of subjects nor any reserve answers."""
    plan = r.prepare(model,locked,x,"directional",primary)
    bank,labels = model["bank"],model["labels"]
    _,values,spec = residuals(bank,labels,x)
    charts = e.q.direction(bank,labels,x,model["probes"])["stats"]
    occ = []
    for arm in ("native","powered"):
        mass = charts[arm]["occupancy"]
        occ.extend([mass.max(1),entr(mass).sum(1)])
    static = np.column_stack([*occ,values[:,:,:6].reshape(len(x),-1),spec.reshape(len(x),-1)])
    return plan,static


def offer(p,rates,static,used=None):
    raw = r.single_value(p,rates).round(12)
    if used is not None:
        raw[used] = -np.inf
    j = int(raw.argmax())
    if raw[j]<=0:
        return None
    a,b = sorted(p)[-2:]
    info = e.info(p,rates)[j]
    features = np.r_[raw[j],int(used is not None),info,b,b-a,entr(p).sum(),
                     np.sqrt(p).sum()/np.sqrt(len(p)),static]
    if len(features)!=len(FIELDS) or not np.isfinite(features).all():
        raise ValueError("invalid calibration feature")
    return j,features


def update(p,rates,j,bit):
    if type(bit) is not bool:
        raise ValueError("require verified binary reply")
    u = p*(rates[:,j] if bit else 1-rates[:,j])
    return u/u.sum()


def design(model,locked,t):
    return frame(model,locked,t["x"],lambda i,j:bool(t["bits"][i,j]))


def fit(model,locked,train):
    plan,static = design(model,locked,train)
    rows,targets = [],[]
    for i,p in enumerate(plan["p"]):
        used = None
        for _ in range(2):
            proposal = offer(p,plan["rates"],static[i],used)
            if proposal is None:
                break
            j,features = proposal
            after = update(p,plan["rates"],j,bool(train["reserve"][i,j]))
            rows.append(features)
            y = train["gold"][i]
            targets.append(int(after.argmax()==y)-int(p.argmax()==y))
            p,used = after,j
    x = np.array(rows)
    y = np.array(targets)
    scale = x.std(0)
    scale[scale<1e-10] = 1.
    z = (x-x.mean(0))/scale
    results = {}
    for name,fields in MODES.items():
        xx = z[:,[FIELDS.index(f) for f in fields]]
        beta = np.linalg.solve(xx.T@xx+RIDGE*np.eye(len(fields)),xx.T@(y-y.mean()))
        results[name] = dict(fields=fields,slopes=beta.tolist())
    return dict(n=len(train["gold"]),offers=len(x),second=int(x[:,1].sum()),
                repairs=int(sum(y==1)),harms=int(sum(y==-1)),penalty=RIDGE,
                fields=FIELDS,mean=x.mean(0).tolist(),scale=scale.tolist(),
                intercept=float(y.mean()),models=results)


def forecast(fit,x,mode):
    if mode=="raw":
        return x[...,0]
    if mode=="constant":
        return np.full(x.shape[:-1],fit["intercept"])
    if mode=="zero":
        return np.zeros(x.shape[:-1])
    weights = fit["models"][mode]
    z = (x-fit["mean"])/fit["scale"]
    sub = z[...,[FIELDS.index(f) for f in weights["fields"]]]
    return np.clip(fit["intercept"]+sub@weights["slopes"],-1,1)


def first(plan,static,fit):
    offers = [(i,offer(p,plan["rates"],static[i])) for i,p in enumerate(plan["p"])]
    valid = [(i,o) for i,o in offers if o is not None]
    ix = np.array([i for i,_ in valid])
    js = np.array([o[0] for _,o in valid])
    x = np.array([o[1] for _,o in valid])
    scores = {m:forecast(fit,x,m) for m in ("raw","zero","constant",*MODES)}
    return ix,js,x,scores


def rank(v):
    return np.argsort(-np.round(v,10),kind="stable")


def seal(plan,static,fit):
    ix,js,_,scores = first(plan,static,fit)
    payload = np.column_stack([ix,js,*scores.values()]).round(8)
    # Canonical integer encoding avoids platform differences in negative zero.
    token = np.rint(payload*1e8).astype("<i8").tobytes()
    return dict(n=len(plan["p"]),eligible=len(ix),sha256=digest(token),order=list(scores),
                queues={k:ix[rank(scores[k])[:len(ix)//3]].tolist()
                        for k in ("full","scalar","information","raw")})


def freeze():
    model,locked,train,tests = data()
    params = fit(model,locked,train)
    return params,{k:seal(*design(model,locked,t),params) for k,t in tests.items()}


def serve(plan,static,params,budget,read,mode="full",steps=2):
    """Use only answers actually requested. Match raw spend even for negative forecasts."""
    import heapq
    p = plan["p"].copy()
    trace,heap = [],[]
    def push(i,used=None):
        prop = offer(p[i],plan["rates"],static[i],used)
        if prop is not None:
            j,x = prop
            score = float(forecast(params,x,mode))
            heapq.heappush(heap,(-round(score,10),i,j,used is not None,score,float(x[0])))
    for i in range(len(p)):
        push(i)
    while heap and len(trace)<budget:
        _,i,j,last,score,g = heapq.heappop(heap)
        value = read(i,j,score,g)
        p[i] = update(p[i],plan["rates"],j,value)
        trace.append((i,j,value,score,g))
        if steps==2 and not last:
            push(i,j)
    return p.argmax(1),trace


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze",type=Path,required=True)
    out = parser.parse_args().freeze
    out.mkdir(parents=True)
    params,queues = freeze()
    e.q.write(out/"model.json",params)
    e.q.write(out/"queues.json",queues)
