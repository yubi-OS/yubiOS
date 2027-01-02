"""Verify the saved blinded audit and independently count training-definition copies."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import zipfile


def tokens(s):
    return tuple(re.findall(r"[a-z0-9]+",s.lower()))


def run(bank, audit):
    with zipfile.ZipFile(bank/"bge-m3-bank.zip") as z:
        rows=json.loads(z.read("rows.json"))
    field=[r for r in rows if r["split"]=="field"]
    chosen=sorted(field,key=lambda r:hashlib.sha256(r["term"].encode()).digest())[:24]
    grades=json.loads((audit/"fact-audit.json").read_text())
    if [r["term"] for r in grades]!=[r["term"] for r in chosen]:
        raise ValueError("audit sample mismatch")
    refs={tokens(r["text"]) for r in rows if r["split"]=="reference"}
    result={}
    for arm in ("48","ambient"):
        preds=json.loads((bank/f"width-{arm}.json").read_text())
        if [r["term"] for r in preds]!=[r["term"] for r in field]:
            raise ValueError("field alignment")
        by_term={r["term"]:r["text"] for r in preds}
        copies=[r["term"] for r,g in zip(preds,field) if tokens(r["text"]) in refs and tokens(r["text"])!=tokens(g["text"])]
        for r,g in zip(grades,chosen):
            if r["source"]!=g["text"] or r[arm]["text"]!=by_term[r["term"]]:
                raise ValueError("graded text mismatch")
        result[arm]=dict(different_reference_copies=len(copies),copy_terms=copies,
                         grades=dict(Counter(r[arm]["grade"] for r in grades)))
    result["paired_grades_48_then_ambient"]=dict(Counter(r["48"]["grade"]+"/"+r["ambient"]["grade"] for r in grades))
    (audit/"fact-summary.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank",type=Path);p.add_argument("audit",type=Path)
    args=p.parse_args();run(args.bank,args.audit)
