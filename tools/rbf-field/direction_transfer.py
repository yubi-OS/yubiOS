"""New nested subjects in the same public Schema.org examples for the Q20 stress test."""
import argparse
import csv
import json
from pathlib import Path
import re

import numpy as np

from acquire_input import clean
from direction import (ACQ, EXAMPLES, HERE, MODEL, NAMES, PROBES, checked_vectors, datasets,
                       digest, direction, embed, load, probe_bank, score, sealed, write)

TYPES = "27c98363f5a79c269f936f15d2d02eaaf1808750d96e9ed2f3e583f6845760d0"
EXTRA = HERE / "nested"


def walk(item, path=()):
    if isinstance(item, list):
        for i,child in enumerate(item):
            yield from walk(child, path+(i,))
    if isinstance(item, dict):
        for key,child in item.items():
            yield from walk(child, path+(key,))
        if path:
            yield path,item


def extract(folder, reveal=False):
    types = (folder / "schemaorg-current-https-types.csv").read_bytes()
    source = (folder / "schemaorg-all-examples.txt").read_bytes()
    if digest(types)!=TYPES or digest(source)!=EXAMPLES:
        raise ValueError("expecting Schema.org 30.1")
    parent = {r["id"].split("/")[-1]: r["subTypeOf"].split(", ")[0].split("/")[-1]
              for r in csv.DictReader(types.decode().splitlines(keepends=True))}
    seen = {m["sha256"] for m in load(ACQ/"manifest.json")["rows"] if "index" in m}
    blocks = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',source.decode(),re.I|re.S)
    rows, texts, gold = [], [], {}
    for number,block in enumerate(blocks,1):
        try:
            obj = json.loads(block)
        except json.JSONDecodeError:
            continue
        for path, item in walk(obj):
            root = item.get("@type")
            if not isinstance(root,str) or sum(k.isalpha() for k in item)<3:
                continue
            while parent.get(root) and parent[root]!="Thing":
                root = parent[root]
            if root not in {"Event","Action","Organization","CreativeWork","Place","Intangible"}:
                continue
            parts = [clean(item[k]) for k in ("name","headline","description") if isinstance(item.get(k),str)]
            text = " ".join(filter(None, parts))[:240].strip()
            sha = digest(text.encode())
            if not text or sha in seen:
                continue
            seen.add(sha)
            key = f"N{len(rows)+1:03}"
            rows.append(dict(id=key,block=number,path=list(path),sha256=sha))
            texts.append(text)
            if reveal:
                gold[key] = dict(family=root, yes=[name for name,_,fields in PROBES if set(fields)&item.keys()])
    return rows, texts, gold


def archive(out, raw):
    manifest = out/"manifest.json"
    n = len(load(manifest))
    if len(raw)!=4096*n:
        raise ValueError("wrong byte count")
    parts = []
    for j,pos in enumerate(range(0,len(raw),4096*32)):
        chunk = raw[pos:pos+4096*32]
        name = f"nested-{j:02}.f32"
        (out/name).write_bytes(chunk)
        parts.append(dict(file=name,sha256=digest(chunk)))
    write(out/"receipt.json",dict(model=MODEL, pooling="cls", encoding="float32-le", shape=[n,1024],
          manifest_sha256=digest(manifest.read_bytes()),sha256=digest(raw),parts=parts))


def prepare(folder=EXTRA):
    rows=load(folder/"manifest.json")
    meta=load(folder/"receipt.json")
    if (meta["manifest_sha256"] != digest((folder/"manifest.json").read_bytes()) or
            meta["model"]!=MODEL or meta["pooling"]!="cls" or meta["encoding"]!="float32-le" or
            meta["shape"] != [len(rows),1024]):
        raise ValueError("manifest mismatch")
    chunks=[]
    for i,part in enumerate(meta["parts"]):
        if part["file"]!=f"nested-{i:02}.f32":
            raise ValueError("shard name mismatch")
        raw=(folder/part["file"]).read_bytes()
        if digest(raw)!=part["sha256"]:
            raise ValueError("bad nested shard")
        chunks.append(raw)
    raw=b"".join(chunks)
    if digest(raw)!=meta["sha256"]:
        raise ValueError("nested order changed")
    x=checked_vectors(np.frombuffer(raw,dtype="<f4").reshape(-1,1024),len(rows))
    bank,labels,_,_=datasets()
    d=direction(bank,labels,x,probe_bank())
    return rows,d,sealed([r["id"] for r in rows],d)


def inputs(folder=EXTRA):
    rows,d,requests=prepare(folder)
    if load(folder/"requests.json")!=requests:
        raise ValueError("nested requests changed")
    answers=load(folder/"answers.json")
    truth=np.array([answers[r["id"]]["family"] for r in rows])
    ans=np.array([[k in answers[r["id"]]["yes"] for k in NAMES] for r in rows])
    return rows,d,requests,ans,truth


def nested_readings(folder=EXTRA):
    from direction import readings
    return readings(*inputs(folder))


def evaluate(folder=EXTRA):
    rows,d,requests,ans,truth=inputs(folder)
    keep=np.sort(np.unique([r["block"] for r in rows],return_index=True)[1])
    sub=dict(pair=d["pair"][keep],prior=d["prior"][keep],
             weights={k:v[keep] for k,v in d["weights"].items()})
    return dict(nested=score(d,ans,truth),one_per_block=score(sub,ans[keep],truth[keep]))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("release",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--live",action="store_true")
    args=p.parse_args()
    rows,texts,_=extract(args.release)
    args.out.mkdir(parents=True,exist_ok=False)
    write(args.out/"manifest.json",rows)
    if args.live:
        archive(args.out,embed(texts).tobytes())
        write(args.out/"requests.json",prepare(args.out)[2])
        write(args.out/"answers.json",extract(args.release,True)[2])
        write(args.out/"results.json",evaluate(args.out))
