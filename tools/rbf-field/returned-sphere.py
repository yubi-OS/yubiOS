"""Return independently embedded decoder text to the original frozen sphere and Q9 labels."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist, pdist

from full_circle import SEED, centers, normalize, project, readout


def evaluate(rows, original, returned):
    refs = np.array([i for i,r in enumerate(rows) if r["split"]=="reference"])
    field = np.array([i for i,r in enumerate(rows) if r["split"]=="field"])
    if original.shape != (658,1024) or returned.shape != (len(field),1024):
        raise ValueError("unexpected bank or held-out output count")
    q = np.arange(len(field)) + len(rows)
    both = normalize(np.vstack([original, returned]).astype(float))
    mask = np.zeros(len(both), dtype=bool)
    mask[refs] = True
    charts, _, scale, _ = project(both, mask)
    labels = np.array([r["family"] for r in rows])
    records = [dict(term=rows[i]["term"], family=labels[i]) for i in field]
    result = {"lens_power":scale,"returned_f32_sha256":hashlib.sha256(returned.tobytes()).hexdigest()}
    eps = float(np.median(pdist(charts["native"][refs])))
    correct = {}
    for arm, points in charts.items():
        labels0, patterns0, nn0, _ = readout(points,refs,field,labels)
        labels1, patterns1, nn1, bins = readout(points,refs,q,labels)
        id1 = cdist(points[q],points[field]).argmin(1)
        correct[arm] = (np.array(labels0)==labels[field],np.array(labels1)==labels[field])
        result[arm] = dict(source_pack=len(centers(points[field],eps)), returned_pack=len(centers(points[q],eps)),
            returned_own_chord_pack=len(centers(points[q],float(np.median(pdist(points[refs]))))),
            source_correct=int(correct[arm][0].sum()), returned_correct=int(correct[arm][1].sum()),
            abstained=labels1.count(None), occupied_returned_patterns=bins,
            recovered_source_pattern=sum(a==b for a,b in zip(patterns0,patterns1)),
            recovered_nearest_reference=int(sum(nn0==nn1)), retrieved_source_id=int(sum(id1==np.arange(len(q)))),
            mean_paired_cosine=float(np.mean(np.sum(points[q]*points[field],axis=1))))
        for j, row in enumerate(records):
            row[arm] = dict(source_vote=labels0[j], returned_vote=labels1[j],
                            source_pattern=[rows[k]["term"] for k in patterns0[j]],
                            returned_pattern=[rows[k]["term"] for k in patterns1[j]],
                            nearest_reference=rows[nn1[j]]["term"], retrieved_source=rows[field[id1[j]]]["term"])
    gained = correct["powered"][0] & ~correct["native"][0]
    delta = correct["powered"][1].astype(int)-correct["native"][1].astype(int)
    draws = np.random.default_rng(SEED).integers(len(q),size=(10000,len(q)))
    ci = np.quantile(delta[draws].mean(1),[.025,.975])
    result.update(original_lens_gains=int(gained.sum()),
                  original_lens_gains_still_correct_after_return=int((gained & correct["powered"][1]).sum()),
                  original_lens_gains_still_exclusive_after_return=int((gained & (delta==1)).sum()),
                  returned_accuracy_delta=float(delta.mean()),paired_ci95=ci.tolist(),
                  fixed_native_chord=eps,joint_pass=bool(result["powered"]["returned_pack"]>result["native"]["returned_pack"] and ci[0]>0))
    return result,records


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    rows=json.loads((args.work/"rows.json").read_text())
    original,returned=(np.fromfile(args.work/name,dtype="<f4").reshape(-1,1024)
                       for name in ("vectors.f32","returned.f32"))
    report,records=evaluate(rows,original,returned)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"returned-sphere.json").write_text(json.dumps(report,indent=2)+"\n")
    (args.output/"returned-sphere-terms.jsonl").write_text("".join(json.dumps(r)+"\n" for r in records))
