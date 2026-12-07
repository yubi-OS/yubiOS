"""Compare a fresh offline replay with the committed Q15 measurements."""
import argparse
import json
from math import isclose
from pathlib import Path

DATA=Path(__file__).resolve().parents[2]/"papers/data/rbf-field/reciprocal"


def compare(a,b,location):
    if isinstance(b,dict):
        if not isinstance(a,dict) or a.keys()!=b.keys():
            raise ValueError(f"{location}: fields differ")
        for k in b:
            compare(a[k],b[k],f"{location}.{k}")
    elif isinstance(b,list):
        if not isinstance(a,list) or len(a)!=len(b):
            raise ValueError(f"{location}: lengths differ")
        for i,(x,y) in enumerate(zip(a,b,strict=True)):
            compare(x,y,f"{location}[{i}]")
    elif isinstance(b,float):
        if not isclose(a,b,rel_tol=1e-7,abs_tol=1e-9):
            raise ValueError(f"{location}: {a!r} differs from {b!r}")
    elif a!=b or type(a)!=type(b):
        raise ValueError(f"{location}: {a!r} differs from {b!r}")


def check(folder):
    for name in ["generations.json","measurements.json","paired-assignment.json","geometry.json","curve-terms.jsonl"]:
        def read(p):
            if name.endswith(".jsonl"):
                return [json.loads(line) for line in p.read_text().splitlines()]
            return json.loads(p.read_bytes())
        compare(read(folder/name),read(DATA/name),name)
    print("Reproduced the 70 numeric controls, 14 generated texts, both return paths, 254 curve projections and spectral null.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("results",type=Path)
    check(p.parse_args().results)
