"""Q22 and Q23. Independent family transfer, then a two-field expansion."""
import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
from scipy.special import softmax, entr

import direction as q
from expansion_input import BASE, PRIMARY, RESERVE, REV, digest, inputs
from pole import certificate

NAMES = [r[0] for r in PRIMARY]
EXTRA = [r[0] for r in RESERVE]
PANELS = np.array(list(combinations(range(len(NAMES)),4)))


def receipt(raw, data):
    return dict(model=q.MODEL,pooling="cls",encoding="float32-le",shape=[len(inputs(data)),1024],
                source=digest((BASE/"presets.json").read_bytes()),
                input_sha256=digest(json.dumps(inputs(data),ensure_ascii=False).encode()),
                sha256=digest(raw))


def load():
    data = q.load(BASE/"presets.json")
    raw = (BASE/"vectors.f32").read_bytes()
    if (receipt(raw,data)!=q.load(BASE/"receipt.json") or data["revision"]!=REV or
            data["primary"]!=list(map(list,PRIMARY)) or data["reserve"]!=list(map(list,RESERVE))):
        raise ValueError("preset, vocabulary or vector integrity failure")
    z = q.checked_vectors(np.frombuffer(raw,"<f4").reshape(-1,1024),len(inputs(data)))
    rows = data["rows"]
    vector = z[:len(rows)]
    probes = z[len(rows):]
    splits = np.array([r[2] for r in rows])
    dev, ref = splits=="dev", splits=="ref"
    train = ref | dev
    keys = np.array([r[0] for r in rows])
    names = np.array([r[1] for r in rows])
    families, labels = np.unique([s.split("/")[0] for s in keys],return_inverse=True)
    flags = np.array([list(r[3]+r[4]) for r in rows],int)
    rates = np.array([(1+flags[train & (labels==i)].sum(0))/(2+sum(train & (labels==i)))
                      for i in range(len(families))])
    return dict(families=families, bank=vector[ref], labels=families[labels[ref]],
                probes=probes,rates=rates,source=q.load(BASE/"receipt.json")["sha256"]), {
        split:dict(names=names[mask],x=vector[mask],bits=flags[mask,:16],reserve=flags[mask,16:],
                   gold=labels[mask]) for split,mask in (("dev",dev),("test",~train))}


def blind(model,x):
    """The scoring stage sees vectors only. Candidate indices address sorted families."""
    bank, labels, cats = model["bank"],model["labels"],model["families"]
    d = q.direction(bank,labels,x,model["probes"])
    scores = q.class_scores(q.normalize(bank),q.normalize(x),labels,cats)
    pairs = np.searchsorted(cats,d["pair"])
    return dict(pair=pairs, prior=d["prior"], weights=d["weights"]["full"],
                directional=q.select(d["weights"]["full"]), logits=20*np.log(scores))


def panel(policy,i,js,get,ordered=True):
    w = {int(j):float(policy["weights"][i,j]) for j in js}
    known = {}
    while True:
        cert = certificate(float(policy["prior"][i]),w,known,by_weight=ordered)
        if cert["side"] is not None:
            return int(policy["pair"][i,cert["side"]]),known,cert
        j = cert["next_question"]
        value = get(j)
        if type(value) is not bool:
            raise ValueError("require verified binary reply")
        known[j] = value


def entropy(p):
    return entr(p)+entr(1-p)


def info(p,rates):
    return entropy(p@rates)-p@entropy(rates)


def fit(model,dev):
    """Choose one fixed four and one nonadaptive reserve pair without test outcomes."""
    d = blind(model,dev["x"])
    votes = d["weights"] * dev["bits"]
    switches = d["prior"][:,None]+votes[:,PANELS].sum(2)>0
    hits = (np.where(switches,d["pair"][:,1,None],d["pair"][:,0,None])==dev["gold"][:,None]).sum(0)
    def cost(js):
        return sum(len(panel(d,i,js,lambda j:bool(row[j]))[1]) for i,row in enumerate(dev["bits"]))
    best = np.where(hits==hits.max())[0]
    cost4,idx = min((cost(PANELS[t]),int(t)) for t in best)
    rates = model["rates"][:,16:]
    prior = np.bincount(dev["gold"])/len(dev["gold"])
    pair = np.argsort(-info(prior,rates),kind="stable")[:2]
    return dict(source=model["source"],searched=len(PANELS),dev_size=len(dev["gold"]),
                dev_correct=int(hits[idx]),dev_checks=cost4,tied=len(best),
                fixed=[NAMES[j] for j in PANELS[idx]],extra=[EXTRA[j] for j in pair])


def posterior(model,d,i,seen):
    logits = d["logits"][i].copy()
    for j,yes in seen.items():
        r = model["rates"][:,j]
        logits += np.log(r if yes else 1-r)
    return softmax(logits)


def branches(p,rates,fixed=None):
    """Precompute the complete two-check tree, including branches never taken."""
    j = int(np.argmax(info(p,rates))) if fixed is None else fixed[0]
    tree = []
    for yes in [False,True]:
        a = p*(rates[:,j] if yes else 1-rates[:,j])
        a /= a.sum()
        score = info(a,rates)
        score[j] = -np.inf
        k = int(np.argmax(score)) if fixed is None else fixed[1]
        winners = [int(np.argmax(a*(rates[:,k] if bit else 1-rates[:,k]))) for bit in [False,True]]
        tree.append([k,*winners])
    return j,tree


def decide(tree,get):
    first,children = tree
    v = get(first)
    if type(v) is not bool:
        raise ValueError("missing reserve reply")
    second,no,yes = children[int(v)]
    b = get(second)
    if type(b) is not bool:
        raise ValueError("missing reserve reply")
    return (yes if b else no),{first:v,second:b}


def review(model,d,i,js,get_primary,get_reserve):
    """One record at a time. The caller supplies callbacks, never the target family."""
    first,known,cert = panel(d,i,js,get_primary)
    p = posterior(model,d,i,known)
    flag = bool(p[first]<.5)
    pred, extra = first,{}
    if flag:
        pred,extra = decide(branches(p,model["rates"][:,16:]),get_reserve)
    return dict(initial=first,answers=known,lower=cert["lower"],upper=cert["upper"],
                mass=float(p[first]),flag=flag,extra=extra,final=pred)


def lock(model,dev):
    saved = q.load(BASE/"lock.json")
    if saved != fit(model,dev):
        raise ValueError("development lock changed")
    return saved


def request(model,locked,item):
    """One next question, or a completed review. No unknown answer becomes false."""
    if set(item)-{"vector","primary","reserve","policy"}:
        raise ValueError("use vector, primary, reserve and optional policy only")
    d = blind(model,q.checked_vectors([item["vector"]],1))
    policy = item.get("policy","directional")
    if policy not in ("directional","fixed"):
        raise ValueError("unknown policy")
    js = d["directional"][0] if policy=="directional" else [NAMES.index(n) for n in locked["fixed"]]
    answers = {}
    class Need(Exception):
        pass
    for stage,names in (("primary",NAMES),("reserve",EXTRA)):
        replies = item.get(stage,{})
        if not isinstance(replies,dict) or set(replies)-set(names):
            raise ValueError("unexpected answer")
        answers[stage] = replies

    def get(stage,j):
        name,source,fields = (PRIMARY if stage=="primary" else RESERVE)[j]
        v = answers[stage].get(name)
        if v is None:
            raise Need(dict(stage=stage,name=name,source="fields" if stage=="primary" else source,
                            any_of=fields.split()))
        return v
    try:
        result = review(model,d,0,js,lambda j:get("primary",j),lambda j:get("reserve",j))
    except Need as e:
        return dict(next_question=e.args[0])
    for k in ("initial","final"):
        result[k] = model["families"][result[k]]
    for k,names in (("answers",NAMES),("extra",EXTRA)):
        result[k] = {names[j]:v for j,v in result[k].items()}
    return dict(next_question=None,review=result)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--fit",action="store_true")
    group.add_argument("--request",type=Path)
    args = p.parse_args()
    model,sets = load()
    print(json.dumps(fit(model,sets["dev"]) if args.fit else
                     request(model,lock(model,sets["dev"]),q.load(args.request)),indent=2))
