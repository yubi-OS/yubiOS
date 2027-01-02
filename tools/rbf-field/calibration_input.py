"""New wording, fixed subjects. Only the English term strings go to Cloudflare."""
import argparse
import json
from pathlib import Path
import subprocess

from expansion_input import BASE, FAMILIES, REV, digest
from recovery_input import ROOT as NESTED

ROOT = BASE.parent/"calibration"


def extract(checkout):
    if subprocess.check_output(["git","-C",checkout,"rev-parse","HEAD"],text=True).strip()!=REV:
        raise ValueError("wrong iD revision")
    old = json.loads((BASE/"presets.json").read_bytes())["rows"]
    nested = json.loads((NESTED/"nested.json").read_bytes())["rows"]
    seen = {" ".join(r[1].casefold().split()) for r in old+nested}
    rows = []
    for i,(key,*_) in enumerate(nested):
        source = json.loads((checkout/"data/presets"/(key+".json")).read_bytes())
        terms = [" ".join(v.split()) for v in source.get("terms",[])]
        name = ", ".join(v for v in terms if v and v.casefold() not in FAMILIES)
        if not name or name.casefold() in seen:
            continue
        seen.add(name.casefold())
        rows.append([i,name])
    return dict(revision=REV,nested_sha256=digest((NESTED/"nested.json").read_bytes()),rows=rows)


def receipt(data,raw):
    texts = [row[1] for row in data["rows"]]
    return dict(model="@cf/baai/bge-m3",pooling="cls",shape=[len(texts),1024],encoding="float32-le",
                manifest_sha256=digest((ROOT/"terms.json").read_bytes()),
                inputs_sha256=digest(json.dumps(texts,ensure_ascii=False).encode()),sha256=digest(raw))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    args.out.write_text(json.dumps(extract(args.checkout),ensure_ascii=False,indent=1)+"\n",encoding="utf8")
