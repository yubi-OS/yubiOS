"""Q27. Separate the class destination from the correctness of that move."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import entr, logsumexp, softmax

import repair as prior
from direction import alignments, angular, walsh
from transition_input import ROOT, WORKBOOK, digest, receipt

q = prior.e.q
PANELS = ("skills","activities")
BASE = ["p_old","p_new","branch","post_old","post_new","entropy","log_evidence"]
BLOCKS = dict(direction=["tangent","title_contrast"],
              magnitude=["class_chord","posterior_chord"],
              spectrum=[a+"_"+k for a in ("title","probe")
                        for k in ("W1","W2","W3","P123","P456")])
EXTRA = [chart+"_"+s for chart in ("native","powered") for s in sum(BLOCKS.values(),[])]
FIELDS = BASE+EXTRA
MODES = dict(base=BASE,full=FIELDS)
for block,names in BLOCKS.items():
    MODES["no_"+block] = BASE+[k for k in EXTRA if k.split("_",1)[1] not in names]
for chart in ("native","powered"):
    MODES[chart] = BASE+[k for k in EXTRA if k.startswith(chart+"_")]


def data(panel):
    train,x,ids,manifest = prior.bank()
    skills = q.load(ROOT/"skills.json")
    raw = (ROOT/"probes.f32").read_bytes()
    if (skills["source"]!=WORKBOOK or receipt(raw)!=q.load(ROOT/"receipt.json")
            or [r[0] for r in skills["rows"]]!=[r[0] for r in manifest["rows"]]):
        raise ValueError("skill, title or probe mismatch")
    probes = q.checked_vectors(np.frombuffer(raw,"<f4").reshape(-1,1024),76)
    if panel=="skills":
        keep = [i for i,r in enumerate(manifest["rows"]) if r[2]>=0]
        train["answers"] = np.array([list(map(int,skills["rows"][i][1])) for i in keep],bool)
        return train,x,probes[:35],skills["fields"],ids
    if panel!="activities":
        raise ValueError("unknown panel")
    return train,x,probes[35:],manifest["fields"],ids


def law(p,rates):
    """Arrays indexed by title, field, answer and (for post) possible true class."""
    yes = p[:,None,:]*rates.T
    joint = np.stack([p[:,None,:]-yes,yes],axis=2)
    mass = joint.sum(-1)
    if (mass<=0).any():
        raise ValueError("positive branch masses required")
    post = joint/mass[...,None]
    winner = post.argmax(-1)
    stay = winner==p.argmax(1)[:,None,None]
    T = np.zeros_like(yes)
    i,j,z = np.indices(mass.shape)
    np.add.at(T,(i,j,winner),mass)
    return dict(mass=mass,post=post,winner=winner,stay=stay,T=T)


def chart_features(y,pcs,signs,members,n,u,i,j,sign,a,b,p,post):
    """Centroid differences live in the embedding chart, never in a 2D plot."""
    ref,x,v = y[:n],y[n:n+u],y[n+u:]
    centers = q.normalize(members.T@ref)
    cx,cv = x@centers.T,v@centers.T
    delta = cx[i,b]-cx[i,a]
    norm2 = np.maximum(0,2-2*(centers@centers.T)[a,b])
    xv = (x@v.T)[i,j]
    denom = np.sqrt(np.maximum(0,norm2-delta**2)*np.maximum(0,1-xv**2))
    dot = cv[j,b]-cv[j,a]-xv*delta
    signed = sign*np.divide(dot,denom,out=np.zeros_like(dot),where=denom>1e-10)
    g = centers@centers.T
    before,after = p[i]@g,post@g
    cos = (before*post).sum(1)/np.sqrt((before*p[i]).sum(1)*(after*post).sum(1))
    columns = [np.clip(signed,-1,1),delta,np.sqrt(norm2),np.sqrt(np.maximum(0,2-2*cos))]
    kernels = list(walsh(signs@signs.T))
    for k in (0,3):
        triple = pcs[:,k:k+3]
        kernels.append(angular(np.vstack([triple,triple]),len(triple)))
    title,probe = [],[]
    for kernel in kernels:
        align = alignments(kernel,members)
        title.append(align[i,b]-align[i,a])
        probe.append(sign*(align[u+j,b]-align[u+j,a]))
    return columns+title+probe


def frame(train,x,probes):
    labels = train["labels"]
    classes = np.unique(labels)
    members = (labels[:,None]==classes).astype(float)
    counts = members.sum(0)
    rates = (1+members.T@train["answers"])/(2+counts[:,None])
    members /= counts
    n,u = len(labels),len(x)
    y = q.normalize(np.vstack([train["x"],x,probes]))
    scores = q.class_scores(y[:n],y[n:n+u],labels,classes)
    p = softmax(20*np.log(scores),axis=1)
    f = law(p,rates)
    i,j,z = np.where(~f["stay"])
    a,b = p.argmax(1)[i],f["winner"][i,j,z]
    post = f["post"][i,j,z]
    old,new = post[np.arange(len(i)),a],post[np.arange(len(i)),b]
    odds = np.log(new/old)-np.log(p[i,b]/p[i,a])
    cols = [p[i,a],p[i,b],f["mass"][i,j,z],old,new,entr(post).sum(1),odds]
    charts,pcs,_,_ = q.project(y,np.arange(len(y))<n)
    mean = y[:n].mean(0)
    axes = np.linalg.svd(y[:n]-mean,full_matrices=False)[2][:8]
    for key in ("native","powered"):
        coord = (charts[key]-mean)@axes.T
        signs = np.where(coord>np.median(coord[:n],axis=0),1.,-1.)
        cols += chart_features(charts[key],pcs[key],signs,members,n,u,i,j,2*z-1,a,b,p,post)
    features = np.column_stack(cols)
    direct = np.column_stack([new,old,np.maximum(0,1-old-new)])
    if features.shape[1]!=len(FIELDS) or not np.isfinite(features).all():
        raise ValueError("bad transition predictors")
    return dict(**f,p=p,rates=rates,classes=classes,index=(i,j,z),features=features,direct=direct)


def fit(train,probes):
    examples = []
    nc = len(np.unique(train["labels"]))
    empirical = np.zeros((nc,len(probes),nc))
    for fold in range(4):
        ref = train["folds"]!=fold
        f = frame({k:v[ref] for k,v in train.items()},train["x"][~ref],probes)
        truth = np.searchsorted(f["classes"],train["labels"][~ref])
        answers = train["answers"][~ref].astype(int)
        row,col = np.indices(answers.shape)
        old = f["p"].argmax(1)
        dest = f["winner"][row,col,answers]
        np.add.at(empirical,(old[row],col,dest),1)
        i,j,z = f["index"]
        mask = answers[i,j]==z
        repair = dest[i,j]==truth[i]
        harm = old[i]==truth[i]
        target = np.column_stack([repair,harm,~(repair|harm)])
        w = 1/np.bincount(i[mask],minlength=len(old))[i[mask]]
        examples.append((f["features"][mask],f["direct"][mask],target[mask],w))
    x,d,y,w = (np.concatenate(v) for v in zip(*examples))
    mu = np.average(x,axis=0,weights=w)
    scale = np.sqrt(np.average((x-mu)**2,axis=0,weights=w))
    scale[scale<1e-9] = 1
    offset = np.log(d.clip(1e-14))
    params = {}
    for name,fields in MODES.items():
        ids = [FIELDS.index(k) for k in fields]
        design = np.column_stack([np.ones(len(w)),((x-mu)/scale)[:,ids]])
        def objective(v):
            beta = v.reshape(-1,2)
            logits = offset+np.column_stack([design@beta,np.zeros(len(w))])
            lp = logits-logsumexp(logits,axis=1,keepdims=True)
            grad = design.T@(w[:,None]*(np.exp(lp)-y))[:,:2]
            grad[1:] += 10*beta[1:]
            return -np.sum(w[:,None]*y*lp)+5*np.sum(beta[1:]**2),grad.ravel()
        opt = minimize(objective,np.zeros(2*design.shape[1]),jac=True,method="L-BFGS-B",
                       options=dict(ftol=1e-13,maxiter=500))
        if not opt.success:
            raise ArithmeticError(opt.message)
        params[name] = opt.x.reshape(-1,2).tolist()
    return dict(fields=FIELDS,mean=mu.tolist(),scale=scale.tolist(),coefficients=params,
                events=y.sum(0).tolist(),titles=round(w.sum())),empirical


def predict(f,params):
    raw = f["direct"]
    out = dict(direct=raw)
    normalized = (f["features"]-params["mean"])/params["scale"]
    for key,fields in MODES.items():
        beta = np.array(params["coefficients"][key])
        z = normalized[:,[FIELDS.index(v) for v in fields]]@beta[1:]+beta[0]
        out[key] = softmax(np.log(raw.clip(1e-14))+np.column_stack([z,np.zeros(len(z))]),axis=1)
    return out


def priorities(f,probs):
    gain = np.stack([prior.r.single_value(p,f["rates"]) for p in f["p"]]).round(12)
    info = np.stack([prior.e.info(p,f["rates"]) for p in f["p"]])
    net = np.zeros_like(f["mass"])
    net[f["index"]] = probs["full"][:,0]-probs["full"][:,1]
    full = (net*f["mass"]).sum(-1)
    ix = np.flatnonzero(gain.max(1)>0)
    js = gain.argmax(1)[ix]
    scores = dict(full=full[ix,js],raw=gain[ix,js],information=info[ix,js])
    return ix,js,scores


def seal(f,probs):
    ix,js,scores = priorities(f,probs)
    def token(a):
        return digest(np.rint(a*1e6).astype("<i8").tobytes())
    return dict(destinations=token(f["T"]),probabilities={k:token(v) for k,v in probs.items()},
                eligible=ix.tolist(),questions=js.tolist(),
                queues={k:ix[prior.rank(v)[:len(ix)//2]].tolist() for k,v in scores.items()})


def freeze(panel):
    train,x,probes,_,_ = data(panel)
    params,counts = fit(train,probes)
    f = frame(train,x,probes)
    model = dict(params=params,empirical=[[int(i),int(j),int(b),int(counts[i,j,b])]
                                         for i,j,b in zip(*np.nonzero(counts))])
    return model,seal(f,predict(f,params))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze",type=Path,required=True)
    out = parser.parse_args().freeze
    out.mkdir(parents=True)
    models,locks = {},{}
    for panel in PANELS:
        models[panel],locks[panel] = freeze(panel)
    (out/"model.json").write_text(json.dumps(models,separators=(",",":"))+"\n")
    q.write(out/"queues.json",locks)
