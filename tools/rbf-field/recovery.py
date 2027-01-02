"""Q24. Price additional evidence before asking for it."""
import argparse
import heapq
import json
from pathlib import Path

import numpy as np

import expansion as e
from recovery_input import ROOT, REV, receipt


def tree_value(p,rates,tree):
    """Expected accuracy under the Q23 tree, summing unnormalized leaf mass."""
    first, branches = tree
    value = 0.
    for bit,(second,no,yes) in enumerate(branches):
        if first==second:
            raise ValueError("repeated coordinate")
        branch = p*(rates[:,first] if bit else 1-rates[:,first])
        value += branch[no]*(1-rates[no,second]) + branch[yes]*rates[yes,second]
    return float(value)


def single_value(p,rates):
    """All one-step accuracy increments relative to free reclassification."""
    yes = p[:,None]*rates
    return yes.max(0)+(p[:,None]-yes).max(0)-p.max()


def prepare(model,lock,x,policy,read):
    """Freeze priorities with access only to the primary responder."""
    scores = e.blind(model,x)
    rates = model["rates"][:,16:]
    if policy not in ("directional","fixed"):
        raise ValueError("unknown panel")
    fixed = [e.NAMES.index(j) for j in lock["fixed"]]
    records = []
    for i in range(len(x)):
        js = scores["directional"][i] if policy=="directional" else fixed
        initial,known,_ = e.panel(scores,i,js,lambda j:read(i,j))
        p = e.posterior(model,scores,i,known)
        tree = e.branches(p,rates)
        value = tree_value(p,rates,tree)
        if value < p.max()-1e-10 or value > 1+1e-10:
            raise ArithmeticError("invalid leaf mass")
        records.append(dict(first=initial,known=known,p=p,tree=tree,value=value))
    p = np.stack([r["p"] for r in records])
    initial = np.array([r["first"] for r in records])
    v = np.array([r["value"] for r in records])
    mass = p[np.arange(len(x)),initial]
    gain = np.maximum(0,v-p.max(1))/2
    return dict(p=p,initial=initial,free=p.argmax(1),flag=mass<.5,rates=rates,
                scores=dict(marginal=gain,risk=1-mass,total=(v-mass)/2),records=records)


def order(plan,criterion="marginal"):
    # Collapse roundoff-only ties and preserve the precommitted row order.
    return np.argsort(-np.round(plan["scores"][criterion],12),kind="stable")


def schedule(plan,budget,read):
    """Myopic one-answer allocation. Only read a purchased coordinate."""
    p = plan["p"].copy()
    rates = plan["rates"]
    queue,trace = [],[]
    def offer(i,exclude=None):
        values = single_value(p[i],rates).round(12)
        if exclude is not None:
            values[exclude] = -np.inf
        j = int(values.argmax())
        if values[j]>0:
            heapq.heappush(queue,(-float(values[j]),i,j,exclude is not None))
    for i in range(len(p)):
        offer(i)
    while queue and len(trace)<budget:
        neg,i,j,last = heapq.heappop(queue)
        bit = read(i,j)
        if type(bit) is not bool:
            raise ValueError("missing reserve reply")
        p[i] *= rates[:,j] if bit else 1-rates[:,j]
        p[i] /= p[i].sum()
        trace.append((i,j,bit,-neg))
        if not last:
            offer(i,j)
    return p.argmax(1),trace


def cohorts():
    model,sets = e.load()
    locked = e.lock(model,sets["dev"])
    data = e.q.load(ROOT/"nested.json")
    raw = (ROOT/"vectors.f32").read_bytes()
    if data["revision"]!=REV or receipt(data,raw)!=e.q.load(ROOT/"receipt.json"):
        raise ValueError("nested receipt mismatch")
    rows = data["rows"]
    labels = model["families"].tolist()
    nested = dict(names=[r[1] for r in rows],
        x=e.q.checked_vectors(np.frombuffer(raw,"<f4").reshape(-1,1024),len(rows)),
        bits=np.array([list(r[2]) for r in rows],int),reserve=np.array([list(r[3]) for r in rows],int),
        gold=np.array([labels.index(r[0].split("/")[0]) for r in rows]),
        groups=np.array(["/".join(r[0].split("/")[:2]) for r in rows]))
    return model,locked,dict(nested=nested,original=sets["test"])


def plans():
    model,locked,sets = cohorts()
    for name,t in sets.items():
        for policy in ("directional","fixed"):
            plan = prepare(model,locked,t["x"],policy,lambda i,j:bool(t["bits"][i,j]))
            yield name+"_"+policy,model,t,plan


def freeze():
    report = {}
    for key,model,t,plan in plans():
        n = int(plan["flag"].sum())
        report[key] = dict(budget=2*n,old=np.flatnonzero(plan["flag"]).tolist(),
                           queue=order(plan)[:n].tolist())
    return report


def request(model,locked,batch):
    """Return a single next lookup or paired candidates. No gold field accepted."""
    items = batch["items"]
    if not items or len(items)>1000 or set(batch)-{"items","policy","mode","budget"}:
        raise ValueError("use 1 to 1000 items and optional policy, mode and budget")
    for row in items:
        if set(row)-{"id","vector","primary","reserve"} or not isinstance(row["id"],str) or not row["id"]:
            raise ValueError("expected id, vector and optional responses only")
        for stage,names in (("primary",e.NAMES),("reserve",e.EXTRA)):
            values = row.get(stage,{})
            if not isinstance(values,dict) or set(values)-set(names) or any(
                    v is not None and type(v) is not bool for v in values.values()):
                raise ValueError("unexpected field or non-binary reply")
    if len(set(r["id"] for r in items))!=len(items):
        raise ValueError("duplicate id")
    class Need(Exception):
        pass
    def get(stage,i,j):
        name,source,fields = (e.PRIMARY if stage=="primary" else e.RESERVE)[j]
        bit = items[i].get(stage,{}).get(name)
        if bit is None:
            raise Need(dict(id=items[i]["id"],stage=stage,name=name,any_of=fields.split(),
                            source="fields" if stage=="primary" else source))
        return bit
    x = e.q.checked_vectors([r["vector"] for r in items],len(items))
    try:
        plan = prepare(model,locked,x,batch.get("policy","directional"),lambda i,j:get("primary",i,j))
        mode = batch.get("mode","tree")
        budget = batch.get("budget",2*int(plan["flag"].sum()))
        if type(budget) is not int or not 0<=budget<=2*len(items):
            raise ValueError("budget must be an integer between zero and twice the batch size")
        if mode=="tree":
            pred = plan["initial"].copy()
            trace = []
            for i in order(plan)[:budget//2].tolist():
                pred[i],bits = e.decide(plan["records"][i]["tree"],lambda j:get("reserve",i,j))
                trace.extend((i,j,v,None) for j,v in bits.items())
        elif mode=="single":
            pred,trace = schedule(plan,budget,lambda i,j:get("reserve",i,j))
        else:
            raise ValueError("expected tree or single")
    except Need as err:
        return dict(next_question=err.args[0])
    cats = model["families"]
    return dict(next_question=None,budget=budget,spent=len(trace),mode=mode,
        decisions=[dict(id=r["id"],initial=cats[plan["initial"][i]],free=cats[plan["free"][i]],
                        suggested=cats[pred[i]],tree_gain_per_check=float(plan["scores"]["marginal"][i]),
                        reserve=[e.EXTRA[j] for k,j,_,_ in trace if k==i]) for i,r in enumerate(items)])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--freeze",action="store_true")
    group.add_argument("--request",type=Path)
    args = parser.parse_args()
    if args.freeze:
        output = freeze()
    else:
        model,sets = e.load()
        output = request(model,e.lock(model,sets["dev"]),e.q.load(args.request))
    print(json.dumps(output,indent=2,allow_nan=False))
