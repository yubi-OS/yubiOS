"""Build the Q24 nested-only manifest from the same pinned iD revision as Q22."""
import argparse
import json
from pathlib import Path
import subprocess

from expansion_input import BASE, FAMILIES, PRIMARY, RESERVE, REV, digest

ROOT = BASE.parent/"recovery"


def extract(checkout):
    if subprocess.check_output(["git","-C",checkout,"rev-parse","HEAD"],text=True).strip()!=REV:
        raise ValueError("wrong source revision")
    previous = json.loads((BASE/"presets.json").read_bytes())
    raw = (checkout/"dist/presets.json").read_bytes()
    if digest(raw)!=previous["compiled_sha256"]:
        raise ValueError("compiled fields changed")
    catalog = json.loads(raw)
    prior = {r[1].casefold() for r in previous["rows"]}
    seen = set(prior)
    directory = checkout/"data/presets"
    candidates = {f.relative_to(directory).with_suffix("").as_posix():f for family in FAMILIES
                  for f in (directory/family).rglob("*.json") if len(f.relative_to(directory).parts)>=3}
    rows = []
    for key in sorted(candidates,key=lambda s:digest(("34224/"+s).encode())):
        entry = json.loads(candidates[key].read_bytes())
        title = " ".join(entry.get("name","").split())
        fields = catalog.get(key,{})
        if (not title or title.startswith("{") or title.casefold() in seen or not fields.get("fields")
                or not entry.get("searchable",True) or entry.get("replacement")):
            continue
        seen.add(title.casefold())
        def bits(rules):
            return "".join("1" if set(keys.split()).intersection(fields.get(src,[])) else "0"
                           for _,src,keys in rules)
        rows.append([key,title,bits([(n,"fields",k) for n,_,k in PRIMARY]),bits(RESERVE)])
    return dict(revision=REV,source_sha256=digest(raw),rows=rows)


def receipt(data,raw):
    texts = [row[1] for row in data["rows"]]
    return dict(model="@cf/baai/bge-m3",pooling="cls",shape=[len(texts),1024],encoding="float32-le",
                manifest_sha256=digest((ROOT/"nested.json").read_bytes()),
                names_sha256=digest(json.dumps(texts,ensure_ascii=False).encode()),sha256=digest(raw))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    args.out.write_text(json.dumps(extract(args.checkout),ensure_ascii=False,indent=1)+"\n",encoding="utf8")
