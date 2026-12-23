"""Offline audit. Check locked queues before revealing reserve answers."""
import argparse
import json
from pathlib import Path

import numpy as np

from expansion_study import DRAWS, null, paired, shuffle_hits
from recovery import ROOT, e, freeze, order, plans, schedule


def result(initial,pred,gold,cost):
    stats = paired(initial==gold,pred==gold)
    return dict(correct=int((pred==gold).sum()),checks=int(cost),
                per_check=stats["net"]/int(cost) if cost else None,**stats)


def grouped(delta,groups):
    _,index = np.unique(groups,return_inverse=True)
    diff = np.bincount(index,weights=delta)
    rng = np.random.default_rng(24001)
    # Use the same contiguous reduction for the observed and randomized
    # sums. BLAS matvec and delta.sum() can round an unchanged permutation
    # in opposite directions, losing exact ties in the inclusive upper tail.
    signs = rng.choice([-1,1],size=(DRAWS,len(diff)))
    sims = (signs*diff).sum(axis=1)
    return dict(groups=len(diff),positive=int((diff>0).sum()),negative=int((diff<0).sum()),
                **null(sims,diff.sum()))


def evaluate(key,model,t,plan):
    initial,free,old = plan["initial"],plan["free"],plan["flag"]
    n,k = len(old),int(old.sum())
    ids = np.arange(n)
    rank = order(plan)
    chosen = np.zeros(n,bool)
    chosen[rank[:k]] = True
    # A frozen mapping from the first answer to the second question.
    # Donor rows keep all correlations among reserve fields intact.
    reserve = t["reserve"]
    decisions = np.empty((n,n),int)
    questions = []
    for i,r in enumerate(plan["records"]):
        first,children = r["tree"]
        for bit,(second,no,yes) in enumerate(children):
            mask = reserve[:,first]==bit
            decisions[i,mask] = np.where(reserve[mask,second],yes,no)
        actual,bits = e.decide(r["tree"],lambda j:bool(reserve[i,j]))
        if actual!=decisions[i,i]:
            raise AssertionError("donor matrix does not reproduce two-stage review")
        questions.append({e.EXTRA[j]:v for j,v in bits.items()})
    full = decisions.diagonal()
    adaptive,trace = schedule(plan,2*k,lambda i,j:bool(reserve[i,j]))
    # Gold enters only after every action and counterfactual is computed.
    y = t["gold"]
    gains = (full==y).astype(int)-(initial==y).astype(int)
    evidence = (full==y).astype(int)-(free==y).astype(int)
    pred = np.where(chosen,full,initial)
    q23 = np.where(old,full,initial)
    diff = (pred==y).astype(int)-(q23==y).astype(int)
    same = chosen & old
    missed = ~old & (initial!=y) & (full==y)
    stats = dict(n=n,primary_checks=sum(len(r["known"]) for r in plan["records"]),
                 panel=int((initial==y).sum()),free=result(initial,free,y,0),
                 q23=result(initial,q23,y,2*k),q24=result(initial,pred,y,2*k),
                 vs_q23=paired(q23==y,pred==y),overlap=int(same.sum()),
                 missed=int(missed.sum()),reached=int((chosen&missed).sum()),
                 displaced_repairs=int((old&~chosen&(gains==1)).sum()),
                 newly_harmed=int((chosen&~old&(gains==-1)).sum()),
                 avoided_harms=int((old&~chosen&(gains==-1)).sum()),
                 full=result(initial,full,y,2*n),controls={})
    if "groups" in t:
        stats["parent_test"] = grouped(diff,t["groups"])
    sims = np.random.default_rng(24002).permuted(np.broadcast_to(gains,(DRAWS,n)),axis=1)
    stats["random"] = null(sims[:,:k].sum(1),gains[chosen].sum())
    hit = np.where(chosen[:,None],decisions,initial[:,None])==y[:,None]
    stats["shuffled"] = null(shuffle_hits(hit,24003),(pred==y).sum())
    if "groups" in t:
        stats["passes"] = bool(diff.sum()>0 and all(stats[m]["upper_p"]<.05
                                      for m in ("random","shuffled","parent_test")))
    for name in ("risk","total"):
        mask = np.zeros(n,bool)
        mask[order(plan,name)[:k]] = True
        stats["controls"][name] = result(initial,np.where(mask,full,initial),y,2*k)
    stats["evidence_only"] = {}
    for name,mask in (("q23",old),("q24",chosen)):
        stats["evidence_only"][name] = dict(**result(free,np.where(mask,full,free),y,2*k),
            expected_net=float(2*plan["scores"]["marginal"][mask].sum()))
    stats["single"] = dict(**result(free,adaptive,y,len(trace)),
                           expected_net=float(sum(step[3] for step in trace)),
                           cases=len(set(step[0] for step in trace)))
    stats["budgets"] = {}
    for pct in (10,25,50,100):
        ix = rank[:(n*pct)//100]
        mask = np.zeros(n,bool)
        mask[ix] = True
        stats["budgets"][str(pct)] = dict(**result(initial,np.where(mask,full,initial),y,2*len(ix)),
            expected_net=float(2*plan["scores"]["marginal"][ix].sum()),actual_net_free=int(evidence[ix].sum()))
    stats["quintiles"] = [dict(n=len(ix),estimated=float(plan["scores"]["marginal"][ix].mean()),
        realized=float(evidence[ix].mean()/2)) for ix in np.array_split(rank,5)]
    stats["families"] = {str(c):[int((y==j).sum()),int((q23[y==j]==j).sum()),int((pred[y==j]==j).sum())]
                         for j,c in enumerate(model["families"])}
    cats = model["families"]
    rows = []
    for position,i in enumerate(rank,1):
        rows.append(dict(name=t["names"][i],rank=position,first=cats[initial[i]],gold=cats[y[i]],
            free=cats[free[i]],q23=bool(old[i]),q24=bool(chosen[i]),
            estimate=float(plan["scores"]["marginal"][i]),risk=float(plan["scores"]["risk"][i]),
            realized_free=int(evidence[i]),realized_panel=int(gains[i]),
            primary={e.NAMES[j]:v for j,v in plan["records"][i]["known"].items()},
            reserve=questions[i],if_reviewed=cats[full[i]],single=cats[adaptive[i]],
            single_checks=[(at,e.EXTRA[j],value,g) for at,(who,j,value,g) in enumerate(trace,1) if i==who]))
    return stats,rows


def study():
    lock = e.q.load(ROOT/"queues.json")
    if freeze()!=lock:
        raise ValueError("initial queues changed")
    stats,records = {},{}
    for key,model,t,plan in plans():
        stats[key],records[key] = evaluate(key,model,t,plan)
    return stats,records


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True)
    summary,records = study()
    e.q.write(out/"results.json",summary)
    e.q.write(out/"readings.json",records)
    template = Path(__file__).with_name("recovery.html").read_text(encoding="utf8")
    data = json.dumps(dict(results=summary,records=records),allow_nan=False).replace("<","\\u003c")
    (out/"audit.html").write_text(template.replace("__DATA__",data),encoding="utf8")
