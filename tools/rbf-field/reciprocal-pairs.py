"""Exploratory orientation assignment when the ratio strength and swapped partner are known."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from reciprocal import CHECKPOINT, DATA, lift, load_bank


def run(checkpoint, folder, output):
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=CHECKPOINT:
        raise ValueError("incorrect checkpoint")
    ck=torch.load(checkpoint,map_location="cpu",weights_only=True)
    cases=json.loads((folder/"input.json").read_text())
    generated=json.loads((folder/"generations.json").read_text())
    source=load_bank(folder,"source",[r[k] for k in ("reference","probe") for r in cases])
    returns=load_bank(folder,"returned",[r[k] for k in ("direct","profile") for r in generated])
    n=len(cases)
    x=np.vstack((source,returns))
    result={}
    for chart,points in [("native",x),("powered",lift(x,ck["pole"].numpy(),ck["power"]))]:
        arms={}
        for k,start in (("probe",n),("direct",2*n),("profile",3*n)):
            records=[]
            for strength in (8,12,24):
                plus=next(i for i,r in enumerate(cases) if (r["a"],r["b"])==(1,strength))
                minus=next(i for i,r in enumerate(cases) if (r["a"],r["b"])==(strength,1))
                ref_delta=points[plus]-points[minus]
                probe_delta=points[start+plus]-points[start+minus]
                # Score of true assignment minus score of its sole reversal.
                margin=float(probe_delta@ref_delta)
                texts=cases if k=="probe" else generated
                same=texts[plus][k]==texts[minus][k]
                status="abstain" if same or abs(margin)<=1e-12 else ("correct" if margin>0 else "reversed")
                records.append(dict(strength=strength,assignment_margin=margin,identical_text=same,outcome=status))
            arms[k]=records
        result[chart]=arms
    output.write_text(json.dumps(result,indent=2)+'\n')


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkpoint",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--bank",type=Path,default=DATA)
    a=p.parse_args()
    run(a.checkpoint,a.bank,a.output)
