"""Q25 offline review. Send the same batch again with each verified reply."""
import argparse
import json
from pathlib import Path

import calibration as c
from calibration import e


class Need(Exception):
    """An absent field answer must never be interpreted as a verified no."""


def request(model,locked,batch):
    if not isinstance(batch,dict) or set(batch)-{"items","budget","mode","steps"}:
        raise ValueError("expected items, reserve budget, optional mode and steps")
    items = batch.get("items")
    if not isinstance(items,list) or not 1<=len(items)<=1000:
        raise ValueError("provide 1 to 1000 items")
    steps = batch.get("steps",1)
    mode = batch.get("mode","full")
    budget = batch.get("budget")
    if type(steps) is not int or steps not in (1,2) or mode not in ("raw","full","scalar","information"):
        raise ValueError("use one or two steps and raw, full, scalar or information mode")
    if type(budget) is not int or not 0<=budget<=steps*len(items):
        raise ValueError("budget must be an integer from zero through steps times item count")
    for row in items:
        if (not isinstance(row,dict) or set(row)-{"id","vector","primary","reserve"}
                or not isinstance(row.get("id"),str) or not row["id"] or "vector" not in row):
            raise ValueError("provide id, vector and optional primary or reserve replies")
        for key,names in (("primary",e.NAMES),("reserve",e.EXTRA)):
            vals = row.get(key,{})
            if not isinstance(vals,dict) or set(vals)-set(names) or any(
                    v is not None and type(v) is not bool for v in vals.values()):
                raise ValueError("expected named boolean or unknown replies")
    if len(set(row["id"] for row in items))!=len(items):
        raise ValueError("duplicate id")
    x = e.q.checked_vectors([row["vector"] for row in items],len(items))
    log = []
    def ask(stage,i,j,score=None,g=None):
        name,source,fields = (e.PRIMARY if stage=="primary" else e.RESERVE)[j]
        value = items[i].get(stage,{}).get(name)
        entry = dict(id=items[i]["id"],stage=stage,name=name)
        if stage=="reserve":
            entry.update(priority=score,raw_gain=g,correction=score-g)
        if value is None:
            raise Need(dict(**entry,source="fields" if stage=="primary" else source,
                            any_of=fields.split()))
        log.append(dict(**entry,answer=value))
        return value
    output = dict(mode=mode,steps=steps,budget=budget,history=log,advisory=True)
    try:
        plan,static = c.frame(model,locked,x,lambda i,j:ask("primary",i,j))
        pred,trace = c.serve(plan,static,e.q.load(c.ROOT/"model.json"),budget,
                            lambda i,j,s,g:ask("reserve",i,j,s,g),mode,steps)
    except Need as err:
        return dict(**output,next_question=err.args[0],spent=sum(r["stage"]=="reserve" for r in log))
    cats = model["families"]
    return dict(**output,next_question=None,spent=len(trace),decisions=[
        dict(id=row["id"],panel=cats[plan["initial"][i]],free=cats[plan["free"][i]],
             suggested=cats[pred[i]]) for i,row in enumerate(items)])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch",type=Path)
    model,sets = e.load()
    reply = request(model,e.lock(model,sets["dev"]),e.q.load(parser.parse_args().batch))
    print(json.dumps(reply,indent=2,allow_nan=False))
