"""Q26. Cross-fitted repair and harm forecasts for binary evidence purchases."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import entr, logsumexp, softmax
from scipy.spatial.distance import pdist

from acquisition import residuals
from calibration import BLOCKS, e, rank, r
from repair_input import ROOT, SOURCE, digest, group, receipt, split

BASE = ["g","information","step","switch"]+BLOCKS["occupancy"]
GEO, SPEC = BLOCKS["geometry"], BLOCKS["spectral"]
FIELDS = BASE+GEO+SPEC
MODELS = dict(full=FIELDS,base=BASE,no_geometry=BASE+SPEC,no_spectral=BASE+GEO,
              native=[v for v in FIELDS if not v.startswith("powered_")])
PENALTY = 10.


def bank():
    manifest = e.q.load(ROOT/"occupations.json")
    rows = manifest["rows"]
    raw = (ROOT/"vectors.f32").read_bytes()
    if manifest["source"]!=SOURCE or receipt(manifest,raw)!=e.q.load(ROOT/"receipt.json"):
        raise ValueError("Q26 manifest or embedding mismatch")
    x = e.q.checked_vectors(np.frombuffer(raw,"<f4").reshape(-1,1024),len(rows))
    folds = np.array([a[2] for a in rows])
    if split([a[0] for a in rows])!=folds.tolist():
        raise ValueError("wrong grouped split")
    ref = np.flatnonzero(folds>=0)
    test = np.flatnonzero(folds<0)
    # Only reference labels and replies enter estimation.
    train = dict(x=x[ref],labels=np.array([rows[i][0][:2] for i in ref]),
                 answers=np.array([list(map(int,rows[i][3])) for i in ref],bool),folds=folds[ref])
    return train,x[test],test,manifest


def frame(train,x):
    """Fit geometry and field frequencies on reference rows alone."""
    v,labels = train["x"],train["labels"]
    classes = np.unique(labels)
    rates = np.stack([(1+train["answers"][labels==c].sum(0))/(2+sum(labels==c))
                      for c in classes])
    n = len(v)
    y = e.q.normalize(np.vstack([v,x]).astype(float))
    scores = e.q.class_scores(y[:n],y[n:],labels,classes)
    p = softmax(20*np.log(scores),axis=1)
    _,values,spec = residuals(v,labels,x)
    charts = e.q.project(y,np.arange(len(y))<n)[0]
    occ = []
    for arm in ("native","powered"):
        a = charts[arm]
        tau = .05*np.median(pdist(a[:n],"sqeuclidean"))/np.median(pdist(y[:n],"sqeuclidean"))
        logits = (a[n:]@a[:n].T-1)/tau
        q = softmax(np.column_stack([logsumexp(logits[:,labels==c],axis=1)
                        -np.log(sum(labels==c)) for c in classes]),axis=1)
        occ.extend([q.max(1),entr(q).sum(1)])
    static = np.column_stack([*occ,values[:,:,:6].reshape(len(x),-1),spec.reshape(len(x),-1)])
    return dict(classes=classes,rates=rates,p=p,static=static)


def offers(p,rates,static,used=None):
    """Return fields, pre-answer features and the two potential winners."""
    g = r.single_value(p,rates).round(12)
    if used is not None:
        g[used] = 0
    js = np.flatnonzero(g>0)
    if not len(js):
        return None
    yes = p[:,None]*rates[:,js]
    no = p[:,None]-yes
    label = p.argmax()
    pos,neg = yes.argmax(0),no.argmax(0)
    switch = yes.sum(0)*(pos!=label)+no.sum(0)*(neg!=label)
    a,b = sorted(p)[-2:]
    shared = np.r_[b,b-a,entr(p).sum(),np.sqrt(p).sum()/np.sqrt(len(p)),static]
    x = np.column_stack([g[js],e.info(p,rates)[js],np.full(len(js),int(used is not None)),
                         switch,np.broadcast_to(shared,(len(js),len(shared)))])
    if x.shape[1]!=len(FIELDS) or not np.isfinite(x).all():
        raise ValueError("invalid offer features")
    return js,x,pos,neg


def update(p,rates,j,answer):
    if type(answer) is not bool:
        raise ValueError("require verified reply")
    mass = p*(rates[:,j] if answer else 1-rates[:,j])
    return mass/mass.sum()


def examples(train):
    rows,outcomes,weights,states = [],[],[],[0,0]
    for fold in range(4):
        use = train["folds"]!=fold
        base = {k:v[use] for k,v in train.items()}
        query = np.flatnonzero(~use)
        f = frame(base,train["x"][query])
        if not np.array_equal(f["classes"],np.unique(train["labels"])):
            raise ValueError("missing training family")
        for i,row in enumerate(query):
            p,used = f["p"][i],None
            truth = np.searchsorted(f["classes"],train["labels"][row])
            answers = train["answers"][row]
            for step in (0,1):
                prop = offers(p,f["rates"],f["static"][i],used)
                if prop is None:
                    break
                js,x,pos,neg = prop
                after = np.where(answers[js],pos,neg)
                delta = (after==truth).astype(int)-int(p.argmax()==truth)
                rows.append(x)
                outcomes.append(np.column_stack([delta==1,delta==-1,delta==0]))
                weights.append(np.full(len(js),1/len(js)))
                states[step] += 1
                used = js[x[:,0].argmax()]
                p = update(p,f["rates"],used,bool(answers[used]))
    return np.vstack(rows),np.vstack(outcomes),np.concatenate(weights),states


def fit(train):
    x,y,w,states = examples(train)
    mu = np.average(x,axis=0,weights=w)
    scale = np.sqrt(np.average((x-mu)**2,axis=0,weights=w))
    scale[scale<1e-10] = 1
    z = (x-mu)/scale
    models = {}
    for name,fields in MODELS.items():
        design = np.column_stack([np.ones(len(x)),z[:,[FIELDS.index(k) for k in fields]]])
        def objective(flat):
            b = flat.reshape(-1,2)
            score = np.column_stack([design@b,np.zeros(len(x))])
            logp = score-logsumexp(score,axis=1,keepdims=True)
            loss = -np.sum(w[:,None]*y*logp)+.5*PENALTY*np.sum(b[1:]**2)
            grad = design.T@(w[:,None]*(np.exp(logp)-y))[:,:2]
            grad[1:] += PENALTY*b[1:]
            return loss,grad.ravel()
        res = minimize(objective,np.zeros(design.shape[1]*2),jac=True,method="L-BFGS-B",
                       options=dict(ftol=1e-13,gtol=1e-8,maxiter=500))
        if not res.success:
            raise ArithmeticError(res.message)
        models[name] = dict(fields=fields,beta=res.x.reshape(-1,2).tolist())
    return dict(fields=FIELDS,states=states,offers=len(x),weighted_outcomes=(w@y).tolist(),
                mean=mu.tolist(),scale=scale.tolist(),models=models,penalty=PENALTY)


def forecast(params,x,name="full"):
    fit = params["models"][name]
    z = ((x-params["mean"])/params["scale"])[...,[FIELDS.index(k) for k in fit["fields"]]]
    beta = np.array(fit["beta"])
    scores = z@beta[1:]+beta[0]
    return softmax(np.concatenate([scores,np.zeros_like(scores[...,:1])],axis=-1),axis=-1)


def readings(params,x):
    pr = {name:forecast(params,x,name) for name in MODELS}
    scores = {name:a[...,0]-a[...,1] for name,a in pr.items()}
    scores.update(raw=x[...,0],information=x[...,1],repair=pr["full"][...,0],
                  avoid_harm=-pr["full"][...,1])
    return scores,pr


def first(f,params,choose=None):
    """One offer per eligible observation. Optional field selection by the chosen priority."""
    idx,fields,rows,yes,no = [],[],[],[],[]
    for i,p in enumerate(f["p"]):
        prop = offers(p,f["rates"],f["static"][i])
        if prop is None:
            continue
        js,x,pos,neg = prop
        k = x[:,0].argmax() if choose is None else rank(readings(params,x)[0][choose])[0]
        idx.append(i)
        fields.append(js[k])
        rows.append(x[k])
        yes.append(pos[k])
        no.append(neg[k])
    if not idx:
        return None
    x = np.stack(rows)
    scores,probs = readings(params,x)
    return dict(ix=np.array(idx),js=np.array(fields),x=x,yes=np.array(yes),
                no=np.array(no),scores=scores,probs=probs)


def seal(f,params):
    locked = {}
    for choice in (None,"information","full"):
        o = first(f,params,choice)
        ix = o["ix"]
        k = len(ix)//2
        scores = o["scores"]
        locked[choice or "shared"] = dict(
            count=len(ix),budget=k,indices=ix.tolist(),fields=o["js"].tolist(),
            forecasts=np.column_stack([o["probs"]["full"],scores["information"],
                                       scores["raw"]]).round(8).tolist(),
            queues={name:ix[rank(scores[name])[:k]].tolist()
                    for name in (scores if choice is None else (choice,))})
    return locked


def schedule(f,params,mode,budget,read,steps=2,joint=False):
    """Only the chosen title and field can be queried at a purchase."""
    import heapq
    p = f["p"].copy()
    trace,queue = [],[]
    def push(i,used=None):
        prop = offers(p[i],f["rates"],f["static"][i],used)
        if prop is None:
            return
        js,x,_,_ = prop
        scores,probs = readings(params,x)
        k = rank(scores[mode])[0] if joint else x[:,0].argmax()
        j = int(js[k])
        pr = probs["full"][k]
        rec = dict(row=i,field=j,step=1+int(used is not None),
                   before=int(p[i].argmax()),priority=float(scores[mode][k]),
                   repair=float(pr[0]),harm=float(pr[1]),net=float(pr[0]-pr[1]),
                   information=float(x[k,1]),gain=float(x[k,0]))
        heapq.heappush(queue,(-round(rec["priority"],10),i,rec))
    for i in range(len(p)):
        push(i)
    while queue and len(trace)<budget:
        _,i,rec = heapq.heappop(queue)
        j = rec["field"]
        bit = read(rec.copy())
        p[i] = update(p[i],f["rates"],j,bit)
        trace.append(dict(**rec,answer=bit,after=int(p[i].argmax())))
        if rec["step"]<steps:
            push(i,j)
    return p.argmax(1),trace


def freeze():
    train,x,_,_ = bank()
    params = fit(train)
    return params,seal(frame(train,x),params)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze",type=Path,required=True)
    out = parser.parse_args().freeze
    out.mkdir(parents=True)
    params,locked = freeze()
    e.q.write(out/"model.json",params)
    e.q.write(out/"queues.json",locked)
