"""Q25 post-plan sensitivities. No changes to locked forecasts or primary tests."""
from collections import Counter
import json
import random

import numpy as np

import calibration as c
from calibration_study import DRAWS, null, result, simulate


def exact(delta,groups):
    """Count all signed parent sums by convolution, including ties."""
    _,idx = np.unique(groups,return_inverse=True)
    weights = np.bincount(idx,weights=delta).astype(int)
    counts = {0:1}
    for d in weights[weights!=0].tolist():
        new = Counter()
        for s,n in counts.items():
            new[s+d] += n
            new[s-d] += n
        counts = new
    return dict(difference=int(delta.sum()),parents=int((weights!=0).sum()),
                upper_p=sum(n for s,n in counts.items() if s>=delta.sum())/sum(counts.values()))


def compile_paths(plan,static,params):
    """Both potential branch scores are computed without access to the actual answer."""
    rates = plan["rates"]
    def node(i,p,used=None):
        prop = c.offer(p,rates,static[i],used)
        if prop is None:
            return None
        j,x = prop
        branches = []
        for bit in (False,True):
            u = c.update(p,rates,j,bit)
            branches.append((int(u.argmax()),node(i,u,j) if used is None else None))
        return -round(float(c.forecast(params,x,"full")),10),j,branches
    return [node(i,p) for i,p in enumerate(plan["p"])]


def audit():
    model,locked,_,sets = c.data()
    params = c.e.q.load(c.ROOT/"model.json")
    report = {}
    for name,t in sets.items():
        plan,static = c.design(model,locked,t)
        y,base,res = t["gold"],plan["free"],t["reserve"]
        ix,js,_,scores = c.first(plan,static,params)
        rates = plan["rates"][:,js].T
        alt = (plan["p"][ix]*np.where(res[ix,js,None],rates,1-rates)).argmax(1)
        gains = (alt==y[ix]).astype(int)-(base[ix]==y[ix]).astype(int)
        def bought(mode):
            mask = np.zeros(len(ix),int)
            mask[c.rank(scores[mode])[:len(ix)//3]] = 1
            return mask
        cost = 2*int(plan["flag"].sum())
        policies,preds = {},{}
        for mode in ("raw",*c.MODES):
            pred,trace = c.serve(plan,static,params,cost,lambda i,j,v,g:bool(res[i,j]),mode)
            policies[mode] = result(base,pred,y,len(trace))
            preds[mode] = pred
        diff = (preds["full"]==y).astype(int)-(preds["raw"]==y).astype(int)
        nodes = compile_paths(plan,static,params)
        bits,free,ids = res.tolist(),base.tolist(),list(range(len(y)))
        actual,spent = simulate(nodes,free,cost,bits,ids)
        np.testing.assert_array_equal(actual,preds["full"])
        if spent!=cost:
            raise ValueError("spend mismatch")
        rng = random.Random(25006)
        values,spend = [],[]
        for _ in range(DRAWS):
            rng.shuffle(ids)
            out,n = simulate(nodes,free,cost,bits,ids)
            values.append(int((y==out).sum()))
            spend.append(n)
        report[name] = dict(first_exact=exact(gains*(bought("full")-bought("raw")),t["groups"][ix]),
            information_vs={m:exact((preds["information"]==y).astype(int)-(preds[m]==y).astype(int),
                                    t["groups"]) for m in ("full","raw")},
            sequential_exact=exact(diff,t["groups"]),sequential_policies=policies,
            sequential_shuffled=dict(**null(np.array(values),policies["full"]["correct"]),
                                     min_checks=min(spend),max_checks=max(spend)))
    return report


if __name__=="__main__":
    print(json.dumps(audit(),indent=2,allow_nan=False))
