"""Score the Q15 workbook controls and both text paths using the frozen ambient checkpoint."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re

import numpy as np
import torch
from decoder import decode, export_profile, lift

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT/"papers/data/rbf-field/reciprocal"
CHECKPOINT = "a9eae0ccc360ffd56e13dd7a31774ddabba3a289b4f107b1fff833a90adfae27"


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")


def load_bank(folder, stem, texts):
    raw = (folder/f"{stem}.f32").read_bytes()
    expected = {"model":"@cf/baai/bge-m3","shape":[len(texts),1024],"texts":texts,
                "sha256":hashlib.sha256(raw).hexdigest()}
    receipt = json.loads((folder/f"{stem}-receipt.json").read_text())
    if any(receipt.get(k)!=v for k,v in expected.items()):
        raise ValueError(f"{stem} receipt mismatch")
    x = np.frombuffer(raw,dtype="<f4").reshape(len(texts),1024).astype(float)
    if not np.isfinite(x).all() or np.any(np.linalg.norm(x,axis=1)==0):
        raise ValueError("invalid BGE-M3 row")
    return x/np.linalg.norm(x,axis=1,keepdims=True)


def arithmetic(ck):
    spec=importlib.util.spec_from_file_location("workbook",Path(__file__).with_name("ratio-calibration.py"))
    workbook=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(workbook)
    rows=workbook.inspect(ROOT/"papers/ratios-of-ratios.xlsx")[0]
    pole=ck["pole"].numpy()
    # Two deterministic orthonormal tangent directions in the trained lens frame.
    base=np.eye(2, len(pole))
    axes=np.linalg.qr((base-(base@pole)[:,None]*pole).T)[0].T
    records=[]
    for sheet,row,a,b in rows:
        logged=np.log2([float(a),float(b)])
        plane=logged@axes
        rr=plane@plane
        x=(2*plane+(1-rr)*pole)/(1+rr)
        y=lift(x[None],pole,ck["power"])[0]
        recovered=((y-(y@pole)*pole)/(1+y@pole))@axes.T/ck["power"]
        target=float(b/a)
        ratio=float(2**(recovered[1]-recovered[0]))
        sign=0 if abs(np.log2(ratio))<1e-10 else int(np.sign(np.log2(ratio)))
        records.append(dict(sheet=sheet,row=row,a=float(a),b=float(b),ratio=ratio,
                            relative_error=abs(ratio/target-1),sign_correct=sign==int(b>a)-int(b<a)))
    return records


def readout(reference, probes, cases):
    sims=probes@reference.T
    records=[]
    for i, scores in enumerate(sims):
        order=np.argsort(-scores,kind="stable")
        j=int(order[0])
        a,b=cases[j]["a"],cases[j]["b"]
        gap=float(scores[j]-scores[order[1]])
        records.append(dict(a=a,b=b,margin=gap,correct=j==i and gap>1e-12,
                            direction_correct=gap>1e-12 and np.sign(b-a)==np.sign(cases[i]["b"]-cases[i]["a"])))
    for row in records:
        row["direction_correct"]=bool(row["direction_correct"])
    return records


def direction(text):
    # Credit explicit subject, comparator and object. Unrelated text abstains.
    signs=set()
    text=" ".join(re.findall(r"[a-z]+",text.lower()))
    for first,second,sgn in [("a","b",-1),("b","a",1)]:
        for phrase,weight in [("larger than",1),("greater than",1),("more than",1),("smaller than",-1),
                              ("less than",-1),("the same as",0),("equal to",0)]:
            if re.search(rf"\b{first} is {phrase} {second}\b",text):
                signs.add(sgn*weight)
    if len(signs)==1:
        return next(iter(signs))
    return "contradictory" if signs else "abstain"


def run(checkpoint, folder, out, generate_only):
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=CHECKPOINT:
        raise ValueError("expected the published 1,024-coordinate checkpoint")
    ck=torch.load(checkpoint,weights_only=True,map_location="cpu")
    cases=json.loads((folder/"input.json").read_text())
    if [(c["a"],c["b"]) for c in cases]!=[(1,8),(1,12),(1,24),(8,1),(12,1),(24,1),(1,1)]:
        raise ValueError("unexpected case order")
    texts=[c[key] for key in ("reference","probe") for c in cases]
    raw=load_bank(folder,"source",texts)
    n=len(cases)
    # Pass original recorded float32 values to the published decode routines.
    vectors=np.fromfile(folder/"source.f32",dtype="<f4").reshape(-1,1024)[n:]
    generations=[]
    for c,v in zip(cases,vectors,strict=True):
        profile=export_profile(checkpoint,v)
        generations.append(dict(a=c["a"],b=c["b"],direct=decode(checkpoint,v)["direct"],
                                profile=decode(checkpoint,profile,profile=True)["direct"]))
    out.mkdir(parents=True,exist_ok=True)
    save(out/"generations.json",generations)
    if generate_only:
        return
    generated_texts=[r[arm] for arm in ("direct","profile") for r in generations]
    returned=load_bank(folder,"returned",generated_texts)
    all_vectors=np.vstack([raw,returned])
    report=dict(checkpoint_sha256=CHECKPOINT,workbook=arithmetic(ck),charts={})
    for chart,points in [("native",all_vectors),("powered",lift(all_vectors,ck["pole"].numpy(),ck["power"]))]:
        report["charts"][chart]={k:readout(points[:n],points[start:start+n],cases)
                                  for start,k in [(n,"before_text"),(2*n,"returned_direct"),(3*n,"returned_profile")]}
    vocab=set(ck["vocab"])
    report["vocabulary"]={w:w in vocab for w in "8 eight 12 twelve 24 twenty four twenty-four a b is larger than the same as".split()}
    report["text"]=[dict(a=r["a"],b=r["b"],**{k:direction(r[k]) for k in ("direct","profile")}) for r in generations]
    save(out/"measurements.json",report)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--bank",type=Path,default=DATA)
    parser.add_argument("--generate-only",action="store_true")
    args=parser.parse_args()
    run(args.checkpoint,args.bank,args.out,args.generate_only)
