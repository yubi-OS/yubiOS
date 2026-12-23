"""Blind Q27 reader for one CLS vector and one possible question."""
import argparse
import json
from pathlib import Path

import numpy as np

import transition as t


def request(item):
    if (not isinstance(item,dict) or set(item)-{"vector","panel","field","answer"}
            or "vector" not in item or not isinstance(item.get("field"),str)):
        raise ValueError("supply vector and field, optionally panel and answer")
    answer = item.get("answer")
    if answer is not None and type(answer) is not bool:
        raise ValueError("verified boolean or null required")
    panel = item.get("panel","skills")
    train,_,probes,fields,_ = t.data(panel)
    j = [a[0] for a in fields].index(item["field"])
    x = t.q.checked_vectors([item["vector"]],1)
    f = t.frame(train,x,probes)
    params = t.q.load(t.ROOT/"model.json")[panel]["params"]
    prob = t.predict(f,params)["full"]
    a = f["p"][0].argmax()
    labels = f["classes"]
    branches = []
    expected = np.zeros(3)
    for z in (0,1):
        b = f["winner"][0,j,z]
        mass = float(f["mass"][0,j,z])
        branch = dict(yes=bool(z),probability=mass,winner=labels[b],changed=bool(b!=a))
        if b!=a:
            h, = np.flatnonzero((f["index"][1]==j)&(f["index"][2]==z))
            v = prob[h]
            branch["conditional"] = dict(repair=float(v[0]),harm=float(v[1]),wrong_to_wrong=float(v[2]))
            branch["descriptors"] = dict(zip(t.EXTRA,f["features"][h,len(t.BASE):].tolist()))
            expected += mass*v
        branches.append(branch)
    return dict(advisory=True,panel=panel,field=fields[j],before=labels[a],
                destinations={label:float(x) for label,x in zip(labels,f["T"][0,j]) if x>0},
                expected_net=float(expected[0]-expected[1]),branches=branches,
                observed=None if answer is None else branches[int(answer)])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("item",type=Path)
    print(json.dumps(request(t.q.load(parser.parse_args().item)),indent=2,allow_nan=False))
