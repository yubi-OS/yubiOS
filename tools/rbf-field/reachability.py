"""Q28. Minimum number of recorded answers to reach every class."""
import argparse
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.special import softmax

import transition as t

ROOT = t.ROOT.parent/"reachability"
PANELS = t.PANELS


def inputs(panel,x=None):
    """No evaluation labels or replies are used to construct these probabilities."""
    train,held,_,fields,ids = t.data(panel)
    x = held if x is None else x
    bank,labels = train["x"],train["labels"]
    cats = np.unique(labels)
    w = (labels[:,None]==cats).astype(float)
    rates = (1+w.T@train["answers"])/(2+w.sum(0)[:,None])
    scores = t.q.class_scores(t.q.normalize(bank),t.q.normalize(x),labels,cats)
    p = softmax(20*np.log(scores),axis=1)
    return dict(p=p,rates=rates,fields=fields,classes=cats,ids=ids,bank=bank,x=x)


def actual(panel,f):
    titles = t.q.load(t.prior.ROOT/"occupations.json")["rows"]
    bits = t.q.load(t.ROOT/"skills.json")["rows"] if panel=="skills" else titles
    rows = [titles[i] for i in f["ids"]]
    gold = np.searchsorted(f["classes"],[r[0][:2] for r in rows])
    answers = np.array([list(map(int,bits[i][-1])) for i in f["ids"]],bool)
    return gold,answers,rows


@lru_cache(None)
def subsets(d,k):
    return np.array(list(combinations(range(d),k)),dtype=int)


def winner(p,likelihood,indices):
    return int((p*likelihood[list(indices)].prod(axis=0)).argmax())


def small(p,likelihood,limit=3):
    """Direct products independently audit every class at small budgets."""
    result = {int(p.argmax()):[]}
    for k in range(1,min(limit,len(likelihood))+1):
        sets = subsets(len(likelihood),k)
        scores = p*likelihood[sets[:,0]]
        for j in range(1,k):
            scores *= likelihood[sets[:,j]]
        dest,first = np.unique(scores.argmax(1),return_index=True)
        for c,i in zip(dest,first):
            result.setdefault(int(c),sets[i].tolist())
    return result


def minimum(p,likelihood,c,start=0):
    """Solve a binary log-odds program. Verify selected branches with direct products."""
    d = len(likelihood)
    margin = np.log(likelihood[:,c,None]/likelihood).T
    rhs = np.log(p/p[c])
    keep = np.arange(len(p))!=c
    margin,rhs = margin[keep],rhs[keep]
    if np.any(np.maximum(margin,0).sum(1)<rhs-1e-9):
        return None
    # The relaxed tie constraints include every feasible solution. A candidate
    # that fails the original deterministic winner test is excluded and retried.
    constraints = [LinearConstraint(margin,rhs-1e-9,np.inf),
                   LinearConstraint(np.ones(d),start,np.inf)]
    for _ in range(100):
        opt = milp(np.ones(d),integrality=np.ones(d),bounds=Bounds(0,1),
                   constraints=constraints,options=dict(mip_rel_gap=0.))
        if opt.status==2:
            return None
        if not opt.success:
            raise ArithmeticError(opt.message)
        ids = np.flatnonzero(opt.x>.5).tolist()
        if opt.mip_dual_bound<=len(ids)-1+1e-7:
            raise ArithmeticError("no matching integer lower bound")
        if winner(p,likelihood,ids)==c:
            return ids
        constraints.append(LinearConstraint(np.where(opt.x>.5,-1.,1.),1-len(ids),np.inf))
    raise ArithmeticError("too many ambiguous ties")


def solve(row):
    p,likelihood = row
    short = small(p,likelihood)
    return [short[c] if c in short else minimum(p,likelihood,c,4) for c in range(len(p))]


def solve_panel(panel,jobs):
    f = inputs(panel)
    _,answers,_ = actual(panel,f)
    likelihood = np.where(answers[:,:,None],f["rates"].T,1-f["rates"].T)
    if jobs==1:
        return list(map(solve,zip(f["p"],likelihood)))
    from multiprocessing import get_context
    with get_context("spawn").Pool(jobs) as pool:
        return list(pool.imap(solve,zip(f["p"],likelihood),chunksize=4))


def summarize(panel,paths):
    f = inputs(panel)
    gold,answers,rows = actual(panel,f)
    n,d = answers.shape
    if len(paths)!=n:
        raise ValueError("missing title")
    costs = np.full((n,len(f["classes"])),d+1,int)
    records = []
    for i,(p,bits,targets) in enumerate(zip(f["p"],answers,paths)):
        l = np.where(bits[:,None],f["rates"].T,1-f["rates"].T)
        check = small(p,l)
        if len(targets)!=len(p):
            raise ValueError("missing class")
        for c,indices in enumerate(targets):
            if indices is not None:
                if (indices!=sorted(set(indices)) or any(j<0 or j>=d for j in indices)
                        or winner(p,l,indices)!=c):
                    raise ArithmeticError("bad witness")
                costs[i,c] = len(indices)
            if (c in check and costs[i,c]!=len(check[c])) or (c not in check and costs[i,c]<=3):
                raise ArithmeticError("enumeration disagrees")
        c = gold[i]
        path = targets[c]
        records.append(dict(id=i,code=rows[i][0],title=rows[i][1],initial=f["classes"][p.argmax()],
            gold=f["classes"][c],minimum=None if path is None else len(path),
            answers=None if path is None else [[f["fields"][j][1],bool(bits[j])] for j in path],
            costs=[None if k>d else int(k) for k in costs[i]]))
    target = costs[np.arange(n),gold]
    curve = []
    for k in range(d+1):
        size = (costs<=k).sum(1)
        curve.append(dict(k=k,new=int(sum(target==k)),ceiling=int(sum(target<=k)),
                          destinations=int(size.sum()),mean=float(size.mean()),max=int(size.max())))
    return dict(classes=f["classes"].tolist(),curve=curve,unreachable=int(sum(target>d))),records


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--jobs",type=int,default=1)
    parser.add_argument("--resolve",action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    results,records = {},{}
    for panel in PANELS:
        name = panel+"-paths.json"
        if args.resolve:
            paths = solve_panel(panel,args.jobs)
            (args.out/name).write_text(json.dumps(paths,separators=(",",":"))+"\n")
        else:
            paths = t.q.load(ROOT/name)
        results[panel],records[panel] = summarize(panel,paths)
    t.q.write(args.out/"curves.json",results)
    t.q.write(args.out/"titles.json",records)
