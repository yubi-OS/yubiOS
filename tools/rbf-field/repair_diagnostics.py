"""Post-plan Q26 decomposition. This never changes the originally locked queues."""
import json
import numpy as np
from scipy.stats import rankdata

import repair as m
from repair_study import calibration


def split_gain(p,rates):
    """Joint masses of winner-changing paths, before any evidence is disclosed."""
    yes = p[:,None]*rates
    a = p.argmax()
    plus = np.zeros(rates.shape[1])
    minus = np.zeros_like(plus)
    for joint in (yes,p[:,None]-yes):
        changed = joint.argmax(axis=0)!=a
        plus += changed*joint.max(axis=0)
        minus += changed*joint[a]
    return plus,minus


def auc(v,positive):
    n = int(positive.sum())
    return float((rankdata(v)[positive].sum()-n*(n+1)/2)/(n*(len(v)-n))) if 0<n<len(v) else None


def audit():
    train,x,ids,data = m.bank()
    params = m.e.q.load(m.ROOT/"model.json")
    f = m.frame(train,x)
    o = m.first(f,params)
    ix,js = o["ix"],o["js"]
    raw = np.stack([split_gain(p,f["rates"]) for p in f["p"]])
    np.testing.assert_allclose(raw[:,0]-raw[:,1],np.stack([
        m.r.single_value(p,f["rates"]) for p in f["p"]]),atol=1e-12)
    if (raw<0).any() or (raw.sum(1)>1+1e-12).any():
        raise ValueError("invalid event masses")
    pr = raw[ix,:,js]
    direct = np.column_stack([pr,1-pr.sum(1)])
    test = [data["rows"][ids[i]] for i in ix]
    bit = np.array([r[3][j]=="1" for r,j in zip(test,js)])
    y = np.searchsorted(f["classes"],[r[0][:2] for r in test])
    before = f["p"][ix].argmax(1)
    after = np.where(bit,o["yes"],o["no"])
    observed = (after==y).astype(int)-(before==y).astype(int)
    models = dict(direct=direct,full=o["probs"]["full"],base=o["probs"]["base"])
    metrics = {}
    for key,prob in models.items():
        metrics[key] = dict(repair_auc=auc(prob[:,0],observed==1),
                            harm_auc=auc(prob[:,1],observed==-1),
                            expected_repairs=float(prob[:,0].sum()),expected_harms=float(prob[:,1].sum()),
                            expected_net=float((prob[:,0]-prob[:,1]).sum()))
    k = len(ix)//2
    full = m.rank(o["scores"]["full"])[:k]
    comparisons = {}
    for rule in ("information","repair","raw","base"):
        alt = m.rank(o["scores"][rule])[:k]
        def counts(idx):
            a = observed[idx]
            return dict(n=len(a),repairs=int(sum(a==1)),harms=int(sum(a==-1)),net=int(a.sum()))
        comparisons[rule] = dict(common=counts(np.intersect1d(full,alt)),
                                 full_only=counts(np.setdiff1d(full,alt)),
                                 alternative_only=counts(np.setdiff1d(alt,full)))
    return dict(direct=calibration(direct,observed),models=metrics,queue_differences=comparisons,
                switched=int(sum(before!=after)),wrong_to_wrong=int(sum((before!=after)&(observed==0))),
                identities=int(raw.shape[0]*raw.shape[2]))


if __name__=="__main__":
    print(json.dumps(audit(),indent=2,allow_nan=False))
