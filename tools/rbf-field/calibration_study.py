"""Q25. Compare held-out forecast loss and equal-spend decision value separately."""
import argparse
import json
from pathlib import Path
import random

import numpy as np

import calibration as c
from expansion_study import DRAWS, null, shuffle_hits
from recovery_study import grouped, result
from recovery_controls import simulate, precompute


def interval(values,groups):
    """Resample whole parents. Weight each row equally within the resampled bank."""
    _,ix = np.unique(groups,return_inverse=True)
    n = np.bincount(ix)
    total = np.bincount(ix,weights=values)
    draw = np.random.default_rng(25001).integers(len(n),size=(DRAWS,len(n)))
    z = total[draw].sum(1)/n[draw].sum(1)
    return np.percentile(z,[2.5,97.5]).tolist()


def compare(diff,groups):
    return dict(mean=float(diff.mean()),ci95=interval(diff,groups),
                p=grouped(diff,groups)["upper_p"])


def metrics(score,y):
    return dict(mean=float(score.mean()),bias=float((score-y).mean()),
                mse=float(np.mean((score-y)**2)),mae=float(np.abs(score-y).mean()),
                bins=[dict(n=len(i),expected=float(score[i].mean()),actual=float(y[i].mean()))
                      for i in np.array_split(c.rank(score),5)])


def sequential(t,plan,static,params):
    cost = 2*int(plan["flag"].sum())
    y,base = t["gold"],plan["free"]
    res = t["reserve"]
    stats,preds = {},{}
    for mode in ("raw","scalar","full"):
        pred,trace = c.serve(plan,static,params,cost,lambda i,j,v,g:bool(res[i,j]),mode)
        stats[mode] = dict(**result(base,pred,y,len(trace)),
                           cases=len(set(a[0] for a in trace)),expected_net=sum(a[3] for a in trace))
        preds[mode] = pred
    rng = random.Random(25005)
    nodes = precompute(plan)
    bits,free,ids = res.tolist(),base.tolist(),list(range(len(y)))
    random_scores,counts = [],[]
    for _ in range(DRAWS):
        p,n = simulate(nodes,free,cost,bits,ids,rng)
        random_scores.append(int((p==y).sum()))
        counts.append(n)
    diff = (preds["full"]==y).astype(int)-(preds["raw"]==y).astype(int)
    return dict(budget=cost,n=len(y),free=int((base==y).sum()),modes=stats,
                full_vs_raw=grouped(diff,t["groups"]),
                random=dict(**null(np.array(random_scores),stats["full"]["correct"]),
                            min_checks=min(counts),max_checks=max(counts)))


def score(t,plan,static,params):
    ix,js,x,scores = c.first(plan,static,params)
    n = len(ix)
    k = n//3
    groups,y = t["groups"][ix],t["gold"][ix]
    p = plan["p"][ix]
    prob = plan["rates"][:,js].T
    pos,neg = (p*prob).argmax(1),(p*(1-prob)).argmax(1)
    # Whole-row shuffling preserves correlations among the 16 possible answers.
    votes = np.where(t["reserve"][ix][:,js].T,pos[:,None],neg[:,None])
    base = plan["free"][ix]
    gain = (votes.diagonal()==y).astype(int)-(base==y).astype(int)
    masks = {}
    for name,values in scores.items():
        mask = np.zeros(n,bool)
        mask[c.rank(values)[:k]] = True
        masks[name] = mask
    fits = {name:metrics(v,gain) for name,v in scores.items()}
    loss = {name:(v-gain)**2 for name,v in scores.items()}
    tests = {name:compare(v-loss["full"],groups) for name,v in loss.items() if name!="full"}
    selected = masks["full"]
    raw = masks["raw"]
    predicted = {key:np.where(mask,votes.diagonal(),base) for key,mask in masks.items()}
    ranks = {key:result(base,v,y,k) for key,v in predicted.items() if key not in ("constant","zero")}
    diff = gain*(selected.astype(int)-raw.astype(int))
    parent = grouped(diff,groups)
    rng = np.random.default_rng(25002)
    shifts = rng.permuted(np.broadcast_to(gain,(DRAWS,n)),axis=1)[:,:k].sum(1)
    observed = int(gain[selected].sum())
    random_null = null(shifts,observed)
    match = np.where(selected[:,None],votes,base[:,None])==y[:,None]
    shuffled = null(shuffle_hits(match,25003),int(match.diagonal().sum()))
    rank_ok = bool(diff.sum()>0 and all(s["upper_p"]<.05 for s in (random_null,parent,shuffled)))
    forecast_ok = all(tests[key]["mean"]>0 and tests[key]["p"]<.05 for key in ("raw","scalar"))
    stats = dict(n=len(t["x"]),eligible=n,groups=len(set(groups)),budget=k,draws=DRAWS,
        free_correct=int((base==y).sum()),all_offers=result(base,votes.diagonal(),y,n),
        fits=fits,loss_advantage=tests,forecast_pass=forecast_ok,
        ranking=ranks,overlap=int((raw&selected).sum()),parent=parent,random=random_null,
        shuffled=shuffled,ranking_pass=rank_ok,sequential=sequential(t,plan,static,params))
    rows = []
    for i in c.rank(scores["full"]):
        j = ix[i]
        rows.append(dict(id=int(j),name=str(t["names"][j]),parent=groups[i],
            question=c.e.EXTRA[js[i]],yes=bool(t["reserve"][j,js[i]]),
            raw=float(scores["raw"][i]),scalar=float(scores["scalar"][i]),full=float(scores["full"][i]),
            information_nats=float(x[i,2]),observed=int(gain[i]),actual_gap=float(gain[i]-scores["raw"][i]),
            predicted_gap=float(scores["full"][i]-scores["raw"][i]),
            raw_selected=bool(raw[i]),full_selected=bool(selected[i])))
    return stats,rows


def study():
    model,locked,train,sets = c.data()
    params = c.e.q.load(c.ROOT/"model.json")
    queues = c.e.q.load(c.ROOT/"queues.json")
    prepared = {key:c.design(model,locked,t) for key,t in sets.items()}
    for key,args in prepared.items():
        if c.seal(*args,params)!=queues[key]:
            raise ValueError("forecast lock mismatch")
    stats,rows = {},{}
    for key,t in sets.items():
        stats[key],rows[key] = score(t,*prepared[key],params)
    return stats,rows


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True)
    summary,records = study()
    c.e.q.write(out/"results.json",summary)
    c.e.q.write(out/"readings.json",records)
    template = Path(__file__).with_name("calibration.html").read_text(encoding="utf8")
    payload = dict(results=summary,records=records,controls=c.e.q.load(c.ROOT/"controls.json"))
    data = json.dumps(payload,allow_nan=False).replace("<","\\u003c")
    (out/"review.html").write_text(template.replace("__DATA__",data),encoding="utf8")
