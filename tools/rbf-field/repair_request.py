"""Replayable Q26 batch reviewer. No labels, title text or automatic writes."""
import argparse
import json
from pathlib import Path

import repair as m


class Need(Exception):
    """A missing answer is never a negative answer."""


def request(batch):
    if not isinstance(batch,dict) or set(batch)-{"items","mode","budget","steps","joint"}:
        raise ValueError("expected items, budget, optional mode, steps, joint")
    items = batch.get("items")
    if not isinstance(items,list) or not 1<=len(items)<=1000:
        raise ValueError("need one to 1000 items")
    mode,steps,joint = batch.get("mode","full"),batch.get("steps",1),batch.get("joint",False)
    budget = batch.get("budget")
    if mode not in ("full","information","raw","repair","base") or type(joint) is not bool:
        raise ValueError("unknown mode or non-boolean joint")
    if type(steps) is not int or steps not in (1,2) or (joint and steps!=1):
        raise ValueError("one or two steps, joint applies only to first checks")
    if type(budget) is not int or not 0<=budget<=steps*len(items):
        raise ValueError("invalid purchase limit")
    train,_,_,manifest = m.bank()
    fields = dict(manifest["fields"])
    for row in items:
        if (not isinstance(row,dict) or set(row)-{"id","vector","answers"} or "vector" not in row
                or not isinstance(row.get("id"),str) or not row["id"]):
            raise ValueError("supply id, vector and optional answers only")
        values = row.get("answers",{})
        if not isinstance(values,dict) or set(values)-set(fields) or any(
                v is not None and type(v) is not bool for v in values.values()):
            raise ValueError("require boolean or unknown replies by activity ID")
    if len({v["id"] for v in items})!=len(items):
        raise ValueError("duplicate id")
    x = m.e.q.checked_vectors([row["vector"] for row in items],len(items))
    params = m.e.q.load(m.ROOT/"model.json")
    f = m.frame(train,x)
    history = []
    def read(rec):
        row = items[rec.pop("row")]
        field,activity = manifest["fields"][rec.pop("field")]
        bit = row.get("answers",{}).get(field)
        rec["before"] = f["classes"][rec["before"]]
        question = dict(id=row["id"],field=field,activity=activity,threshold=manifest["threshold"],**rec)
        if bit is None:
            raise Need(question)
        history.append(dict(**question,answer=bit))
        return bit
    out = dict(advisory=True,mode=mode,budget=budget,history=history)
    try:
        pred,_ = m.schedule(f,params,mode,budget,read,steps,joint)
    except Need as need:
        return dict(**out,next_question=need.args[0],spent=len(history))
    return dict(**out,next_question=None,spent=len(history),decisions=[
        dict(id=row["id"],free=f["classes"][f["p"][i].argmax()],suggested=f["classes"][pred[i]])
        for i,row in enumerate(items)])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch",type=Path)
    print(json.dumps(request(m.e.q.load(parser.parse_args().batch)),allow_nan=False,indent=2))
