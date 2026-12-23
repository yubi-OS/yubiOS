"""Compare a fresh offline replay with the committed Q15 measurements."""
import argparse
import json
import re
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


def check_question_index():
    flow=(DATA.parent/"DATAFLOW.md").read_text()
    audit=(DATA.parent/"QUESTION-AUDIT.md").read_text()
    questions=re.findall(r"^### (\d+)\.",flow,re.MULTILINE)
    indexed=re.findall(r"^\| (\d+)\.",audit,re.MULTILINE)
    math=(DATA.parent/"MATH.md").read_text()
    if re.findall(r"^### Q(\d+)\.",math,re.MULTILINE)!=questions:
        raise ValueError("Add the mathematical advancement for each DATAFLOW question to MATH.md")
    if indexed!=questions or list(map(int,questions))!=list(range(1,len(questions)+1)):
        raise ValueError("DATAFLOW questions and evidence index disagree")
    for target in re.findall(r"\]\(([^)]+)\)",audit):
        if not (DATA.parent/target).is_file():
            raise ValueError(f"missing question evidence: {target}")


def check(folder, signed=False):
    check_question_index()
    for name in ["generations.json","measurements.json","paired-assignment.json","geometry.json","curve-terms.jsonl","placement.json","oracle/inputs.json","oracle/verdicts.json"]:
        def read(p):
            if name.endswith(".jsonl"):
                return [json.loads(line) for line in p.read_text().splitlines()]
            return json.loads(p.read_bytes())
        compare(read(folder/name),read(DATA/name),name)
    if signed:
        for name in ("scores.json", "historical-scores.json"):
            compare(json.loads((folder / "signed" / name).read_bytes()),
                    json.loads((DATA / "signed" / name).read_bytes()), name)
        print("Reproduced Q16 signed RBF readings and exact swap-null counts for both acquisitions.")
    print("Reproduced the 70 numeric controls, 14 generated texts, both return paths, 254 curve projections, spectral null, normalized placement and eight local oracle measurements.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("results",type=Path)
    p.add_argument("--signed", action="store_true")
    args = p.parse_args()
    check(args.results, signed=args.signed)
