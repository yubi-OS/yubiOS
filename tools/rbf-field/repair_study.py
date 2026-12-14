"""Held-out Q26 evaluation. Freeze the fitted model, fields and queues first."""
import argparse
import json
from pathlib import Path

import numpy as np

import repair as m
from calibration_controls import exact
from expansion_study import DRAWS, null, shuffle_hits
from recovery_study import grouped, result


def paired(difference,groups):
    """Sample whole groups and return the mean contrast per eligible record."""
    _,index = np.unique(groups,return_inverse=True)
    totals = np.bincount(index,weights=difference)
    counts = np.bincount(index)
    draw = np.random.default_rng(26001).integers(len(counts),size=(DRAWS,len(counts)))
    estimates = totals[draw].sum(1)/counts[draw].sum(1)
    return dict(net=int(difference.sum()),per_record=float(difference.mean()),
                bootstrap95=np.percentile(estimates,[2.5,97.5]).tolist(),
                exact=exact(difference,groups),sign=grouped(difference,groups))


def calibration(prob,y):
    stats = {}
    for k,(key,event) in enumerate([("repair",y==1),("harm",y==-1),("unchanged",y==0)]):
        v = prob[:,k]
        stats[key] = dict(mean=float(v.mean()),observed=float(event.mean()),
                          brier=float(np.mean((v-event)**2)),
                          bins=[dict(n=len(b),expected=float(v[b].mean()),actual=float(event[b].mean()))
                                for b in np.array_split(m.rank(v),5)])
    net = prob[:,0]-prob[:,1]
    stats["net"] = dict(mean=float(net.mean()),observed=float(y.mean()),
                        mse=float(np.mean((net-y)**2)))
    return stats


def shared(f,params,truth,reserve,groups,ids,manifest):
    o = m.first(f,params)
    ix,js = o["ix"],o["js"]
    y,g = truth[ix],groups[ix]
    n,k = len(ix),len(ix)//2
    base = f["p"][ix].argmax(1)
    # Row i is the possible updated winner for each whole donor profile.
    potential = np.where(reserve[ix][:,js].T,o["yes"][:,None],o["no"][:,None])
    pred = potential.diagonal()
    actual = (pred==y).astype(int)-(base==y).astype(int)
    selections,outcomes,policies = {},{},{}
    for mode,scores in o["scores"].items():
        mask = np.zeros(n,bool)
        mask[m.rank(scores)[:k]] = True
        selections[mode] = mask
        outcomes[mode] = actual*mask
        policies[mode] = result(base,np.where(mask,pred,base),y,k)
    comparisons = {key:paired(outcomes["full"]-v,g) for key,v in outcomes.items() if key!="full"}
    mask = selections["full"]
    sims = np.random.default_rng(26002).permuted(np.broadcast_to(actual,(DRAWS,n)),axis=1)
    random = null(sims[:,:k].sum(1),policies["full"]["net"])
    matrix = np.where(mask[:,None],potential,base[:,None])==y[:,None]
    shuffled = null(shuffle_hits(matrix,26003),policies["full"]["correct"])
    def wins(mode):
        item = comparisons[mode]
        return item["net"]>0 and item["sign"]["upper_p"]<.05
    passed = wins("information") and max(random["upper_p"],shuffled["upper_p"])<.05
    stats = dict(eligible=n,budget=k,groups=len(set(g)),free=int((base==y).sum()),
                 all_offers=result(base,pred,y,n),policies=policies,full_vs=comparisons,
                 overlap=int((mask&selections["information"]).sum()),random=random,shuffled=shuffled,
                 probability={name:calibration(p,actual) for name,p in o["probs"].items()},
                 primary_pass=passed,added_blocks_pass=passed and wins("base"),
                 geometry_pass=passed and wins("base") and wins("no_geometry"),
                 spectral_pass=passed and wins("base") and wins("no_spectral"))
    rows = []
    for h in m.rank(o["scores"]["full"]):
        i,j = ix[h],js[h]
        plus,minus,same = o["probs"]["full"][h]
        code,title = manifest["rows"][ids[i]][:2]
        rows.append(dict(id=int(i),title=title,code=code,group=g[h],field=int(j),
                         activity=manifest["fields"][j][1],answer=bool(reserve[i,j]),
                         free=f["classes"][base[h]],after=f["classes"][pred[h]],
                         repair=float(plus),harm=float(minus),same=float(same),net=float(plus-minus),
                         information=float(o["scores"]["information"][h]),gain=float(o["scores"]["raw"][h]),
                         observed=int(actual[h]),selected=[k for k,v in selections.items() if v[h]]))
    return stats,rows


def compare_schedules(f,params,y,reserve,groups,steps,joint,budget):
    base = f["p"].argmax(1)
    modes = ("information","full") if joint else ("information","raw","base","repair","full")
    preds,policies,logs = {},{},{}
    for mode in modes:
        pred,trace = m.schedule(f,params,mode,budget,
            lambda rec:bool(reserve[rec["row"],rec["field"]]),steps=steps,joint=joint)
        if len(trace)!=budget:
            raise ValueError("unmatched budget")
        preds[mode] = (pred==y).astype(int)
        policies[mode] = dict(**result(base,pred,y,len(trace)),records=len(set(a["row"] for a in trace)))
        logs[mode] = trace
    return dict(n=len(y),free=int((base==y).sum()),budget=budget,policies=policies,
                full_vs={k:paired(preds["full"]-p,groups) for k,p in preds.items() if k!="full"}),logs


def study():
    train,x,ids,manifest = m.bank()
    params = m.e.q.load(m.ROOT/"model.json")
    f = m.frame(train,x)
    locked = m.e.q.load(m.ROOT/"queues.json")
    actual = m.seal(f,params)
    for key in actual:
        np.testing.assert_allclose(actual[key].pop("forecasts"),locked[key].pop("forecasts"),
                                   atol=2e-8,rtol=0)
    if actual!=locked:
        raise ValueError("Q26 queue changed")
    # Evaluation labels and activity bits are decoded only after the lock check.
    test = [manifest["rows"][i] for i in ids]
    y = np.searchsorted(f["classes"],[a[0][:2] for a in test])
    groups = np.array([m.group(a[0]) for a in test])
    reserve = np.array([list(map(int,a[3])) for a in test],bool)
    first,readings = shared(f,params,y,reserve,groups,ids,manifest)
    seq,trace = compare_schedules(f,params,y,reserve,groups,2,False,first["eligible"])
    joint,chosen = compare_schedules(f,params,y,reserve,groups,1,True,first["budget"])
    out = dict(train=len(train["x"]),test=len(y),test_groups=len(set(groups)),classes=len(f["classes"]),
               draws=DRAWS,primary=first,sequential=seq,joint=joint)
    return out,readings,dict(sequential=trace,joint=chosen)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True)
    summary,rows,logs = study()
    for key,value in (("results",summary),("readings",rows),("traces",logs)):
        m.e.q.write(out/(key+".json"),value)
    template = Path(__file__).with_name("repair.html").read_text(encoding="utf8")
    payload = dict(summary=summary,rows=rows,diag=m.e.q.load(m.ROOT/"diagnostics.json"))
    encoded = json.dumps(payload,allow_nan=False).replace("<","\\u003c")
    (out/"review.html").write_text(template.replace("__DATA__",encoded),encoding="utf8")
