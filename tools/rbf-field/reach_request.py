"""Advisory Q28 reader. Select a pair or triple before reading any responses."""
import argparse
import json
from pathlib import Path

import numpy as np

import reach_fourier as w
from reach_fourier import r


def request(item):
    if (not isinstance(item,dict) or set(item)-{"vector","panel","k","mode","answers"}
            or "vector" not in item):
        raise ValueError("supply vector and optional panel, k, mode, answers")
    k = item.get("k",2)
    if type(k) is not int or k not in (2,3):
        raise ValueError("k must be 2 or 3")
    panel = item.get("panel","skills")
    mode = item.get("mode","degree"+str(k))
    x = r.t.q.checked_vectors([item["vector"]],1)
    f = r.inputs(panel,x)
    scores = w.forecast(panel,k,f)
    if not isinstance(mode,str) or mode not in scores:
        raise ValueError("mode unavailable for this panel")
    j = scores[mode][0].argmax()
    fields = r.subsets(len(f["fields"]),k)[j]
    questions = [f["fields"][h] for h in fields]
    known = item.get("answers",{})
    if (not isinstance(known,dict) or set(known)-{q[0] for q in questions}
            or any(v is not None and type(v) is not bool for v in known.values())):
        raise ValueError("only verified booleans or unknowns for selected fields")
    p,classes = f["p"][0],f["classes"]
    before = p.argmax()
    values = [float(scores["degree"+str(d)][0,j]) for d in range(k+1)]
    result = dict(advisory=True,mode=mode,panel=panel,initial=classes[before],
                  questions=questions,threshold=3,estimated_minimal_repair=values[-1],
                  signed_layers=np.diff([0]+values).tolist(),expected_net=float(scores["joint"][0,j]),
                  missing=[key for key,_ in questions if known.get(key) is None],observed=None)
    if not result["missing"]:
        bits = np.array([known[key] for key,_ in questions])
        rates = f["rates"][:,fields].T
        like = np.where(bits[:,None],rates,1-rates)
        after = r.winner(p,like,range(k))
        proper = r.small(p,like,k-1)
        result["observed"] = dict(suggested=classes[after],locally_new=after not in proper,
                                  proper_subset_winners=classes[sorted(proper)].tolist())
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("item",type=Path)
    print(json.dumps(request(r.t.q.load(parser.parse_args().item)),indent=2,allow_nan=False))
