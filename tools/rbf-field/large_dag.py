"""Transfer the retrieval control to a graph split without a parent-selected candidate bank."""

import hashlib, json, sys, zipfile
from collections import Counter
from pathlib import Path
import numpy as np
from glosses import read
from ordered_reader import output
from ordered_train import digest
from integration_data import get
from ontology_open import ancestors


def run(w):
    parents, text = read(w)
    parts = {}
    with zipfile.ZipFile(w / "wordnet.zip") as z:
        for line in z.read("wordnet/data.noun").decode().splitlines():
            if not line[:1].isdigit():
                continue
            a = line.split(" | ", 1)[0].split()
            k = 5 + 2 * int(a[3], 16)
            parts[a[0]] = [
                a[j + 1] for j in range(k, k + 4 * int(a[k - 1]), 4) if a[j] == "%p"
            ]
    counts = Counter(text.values())
    keys = {s: k for k, s in text.items() if counts[s] == 1}
    ids = []
    x = []
    for meta in get("integration/pretraining.json"):
        p = w / "glosses" / meta["start"]
        assert digest(p.with_suffix(".txt")) == meta["textSHA"]
        assert digest(p.with_suffix(".f32")) == meta["sha256"]
        x.append(np.fromfile(p.with_suffix(".f32"), "<f4").reshape(-1, 1024))
        ids.extend(keys.get(s) for s in json.loads(p.with_suffix(".txt").read_text()))
    X = np.vstack(x)
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    # Partition first. Never choose reference IDs based on a test node's edges.
    ids = np.array(ids, dtype=object)
    idx = sorted(
        [i for i, k in enumerate(ids) if k],
        key=lambda i: hashlib.sha256(("transfer" + ids[i]).encode()).digest(),
    )
    ref = idx[5000:]
    pool = idx[:5000]
    R = X[ref]
    bank = set(ids[ref])
    path = ancestors(parents)
    report = {}
    for task, edges in [
        ("allParents", parents),
        ("multiple", parents),
        ("hasPart", parts),
    ]:
        q = [i for i in pool if len(set(edges[ids[i]])) > int(task == "multiple")][:500]
        found = []
        for j in range(0, len(q), 32):
            sim = X[q[j : j + 32]] @ R.T
            ii = np.argpartition(-sim, 9, axis=1)[:, :10]
            order = np.argsort(-np.take_along_axis(sim, ii, axis=1), axis=1)
            found.extend(ids[ref][np.take_along_axis(ii, order, axis=1)])
        truth = [set(edges[ids[i]]) for i in q]
        row = dict(
            n=len(q),
            available=sum(t <= bank for t in truth),
            anyAvailable=sum(bool(t & bank) for t in truth),
        )
        for k in [1, 2, 10]:
            hits = [set(a[:k]) for a in found]
            row[str(k)] = dict(
                exact=sum(h == t for h, t in zip(hits, truth)),
                any=sum(bool(h & t) for h, t in zip(hits, truth)),
                setF1=float(
                    np.mean(
                        [
                            2 * len(h & t) / (len(h) + len(t))
                            for h, t in zip(hits, truth)
                        ]
                    )
                ),
            )
        if task != "hasPart":
            row["ancestorAt1"] = sum(a[0] in path(ids[i]) for a, i in zip(found, q))
        report[task] = row
    return dict(
        reference=len(ref), excluded=len(ids) - len(idx), pool=len(pool), results=report
    )


if __name__ == "__main__":
    output(Path(sys.argv[2]), run(Path(sys.argv[1])))
