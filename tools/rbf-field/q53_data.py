"""Q53 provenance and split construction. No test labels in the model input."""

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
D = HERE.parents[1] / "papers/data/rbf-field/q53"
FILES = {
    "train.tsv": "266cf8047149bd1d68138dd30439f3122bff30069740ac6705bb6197d9f1b48e",
    "trial.tsv": "5a88cfb62f8c6bd2a3cce0f2421ba2cb8c2be5ab4a800f6f01e2c64aafb7db56",
    "test_annotated.tsv": "2b8aa806658d6fc23c6824c83776c2d4fee7556000817b5ec0f982861413b7d0",
    "conj.tsv": "6dc560fa1d6c0b7377c499db0b9d400761da1e54fece0d64f3f60f4e392b7545",
    "cb.csv": "e06d30b2e197fe88b9917c049c534df74d35d37eddb2a55f6e7112c56e016401",
}
KEYS = ["entails", "contradicts", "unknown"]
LABELS = ["entailment", "contradiction", "neutral"]
PANELS = ["train", "trial", "sick", "conj", "cb", "field", "transfer"]


def sha(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def save(p, d):
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(
        json.dumps(d, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n",
        encoding="utf-8",
    )


def rows(root):
    for name, digest in FILES.items():
        if sha(root / name) != digest:
            raise ValueError(name)
    out = {}
    for name, panel in zip(list(FILES)[:4], PANELS[:3] + ["conj"], strict=True):
        a = []
        with (root / name).open(encoding="utf-8-sig", newline="") as f:
            data = csv.reader(f, delimiter="\t")
            next(data)
            for j, r in enumerate(data):
                if panel == "conj":
                    p, h, y = r
                    rid = str(j)
                    score = None
                else:
                    rid, p, h, s, y = r
                    score = float(s)
                a.append((rid, p, h, LABELS.index(y.lower()), score, ""))
        out[panel] = a
    cb = []
    with (root / "cb.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            ratings = list(map(int, r["Reponses"].split(",")))
            # Custom projection proxy. Do not treat this as official SuperGLUE CB.
            counts = [
                sum(x >= 2 for x in ratings),
                sum(x <= -2 for x in ratings),
                sum(abs(x) < 2 for x in ratings),
            ]
            if max(counts) >= math.ceil(0.8 * len(ratings)):
                context = r["Context"] if r["Context"] != "NA" else ""
                cb.append(
                    (
                        r["uID"],
                        (context + " " + r["Target"]).strip(),
                        r["Prompt"],
                        counts.index(max(counts)),
                        None,
                        r["genre"],
                    )
                )
    out["cb"] = cb
    for panel in ["field", "transfer"]:
        a = load(HERE / f"q53_{panel}.json")
        assert len({x["id"] for x in a}) == len(a) == 48
        out[panel] = [
            (r["id"], r["passage"], r[k], j, None, r["skill"])
            for r in a
            for j, k in enumerate(KEYS)
        ]
    assert all(p.strip() and h.strip() for a in out.values() for _, p, h, *_ in a)
    return out


def inventory(root):
    r = rows(root)
    manifest = {"raw": FILES, "panels": {}, "batches": {}}
    for panel, a in r.items():
        manifest["panels"][panel] = {
            "n": len(a),
            "sha": hashlib.sha256(json.dumps(a).encode()).hexdigest(),
        }
    for prefix, panels, size in [
        ("s", PANELS[:3], 304),
        ("c", ["conj"], 208),
        ("b", ["cb"], 120),
        ("a", ["field", "transfer"], 192),
    ]:
        u = sorted({z for k in panels for row in r[k] for z in row[1:3]})
        for j in range(0, len(u), size):
            name = f"{prefix}{j // size}"
            p = root / f"{name}.json"
            p.write_text(
                json.dumps(u[j : j + size], ensure_ascii=False), encoding="utf-8"
            )
            manifest["batches"][name] = [sha(p), len(u[j : j + size])]
    save(root / "inventory.json", manifest)
    return manifest


def vectors(root, only=None):
    manifest = load(D / "inventory.json")
    out = {}
    for k, (digest, n) in manifest["batches"].items():
        if only is not None and k[0] not in only:
            continue
        f = root / f"{k}.json"
        if sha(f) != digest:
            raise ValueError(k)
        x = np.fromfile(root / f"{k}.f32", "<f4").reshape(n, 1024)
        if not np.isfinite(x).all() or (np.linalg.norm(x, axis=1) < 1e-8).any():
            raise ValueError(k)
        for s, v in zip(load(f), x, strict=True):
            out.setdefault(s, v)
    return out


if __name__ == "__main__":
    print(inventory(Path(sys.argv[1]))["panels"].keys())
