"""Single-seed, matched Q10 decoder input ablation, at the historical 40-token budget."""
import argparse
import json
from pathlib import Path

import numpy as np

from decoder import experiment
from full_circle import normalize, project


def run(work, output):
    rows=json.loads((work/"rows.json").read_text())
    bank=np.fromfile(work/"vectors.f32",dtype="<f4").reshape(-1,1024)
    ref=np.array([r["split"]=="reference" for r in rows])
    _,pcs,_,_=project(normalize(bank.astype(float)),ref)
    base=[json.loads(s) for s in (output/"decoder-budget-outputs.jsonl").read_text().splitlines()]
    records=[dict(term=r["term"],decoder48=r["40"]["text"]) for r in base]
    for name,start in (("PC1-3",0),("PC4-6",3)):
        chart=normalize(pcs["powered"][:,start:start+3])
        predictions=experiment(bank,rows,checkpoint=None,all_direct=True,chart_coordinates=chart)
        for item,prediction in zip(records,predictions,strict=True):
            if item["term"] != prediction["term"]:
                raise ValueError("term alignment")
            item[name]=prediction["text"]
    (output/"decoder-chart-outputs.jsonl").write_text("".join(json.dumps(r)+"\n" for r in records))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    run(args.work,args.output)
