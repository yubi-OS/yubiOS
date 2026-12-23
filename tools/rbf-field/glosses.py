"""Construct a reproducible external WordNet DAG panel and disjoint scale shards."""

import hashlib, json, sys, zipfile
from pathlib import Path
import numpy as np
from integration_data import c, save, unit, kernel
from ontology_open import open_set


def read(folder):
    path = folder / "wordnet.zip"
    if (
        hashlib.sha256(path.read_bytes()).hexdigest()
        != "cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59"
    ):
        raise ValueError("WordNet input")
    parents = {}
    text = {}
    with zipfile.ZipFile(path) as archive:
        for line in archive.read("wordnet/data.noun").decode().splitlines():
            if not line[:1].isdigit():
                continue
            row, definition = line.split(" | ", 1)
            f = row.split()
            start = 5 + 2 * int(f[3], 16)
            parents[f[0]] = [
                f[j + 1]
                for j in range(start, start + 4 * int(f[start - 1]), 4)
                if f[j] in ("@", "@i")
            ]
            text[f[0]] = definition.strip()
    return parents, text


def sample(parents, text):
    # Fixed multi-parent cases, close relatives as references. No identifier in the embedding.
    many = sorted(
        (k for k, p in parents.items() if len(p) > 1),
        key=lambda k: hashlib.sha256(k.encode()).digest(),
    )
    field = many[:24]
    train = sorted(set(p for i in field for p in parents[i]) - set(field))
    return train, field


def prepare(folder):
    parents, text = read(folder)
    ref, test = sample(parents, text)
    (folder / "word.json").write_text(json.dumps([text[i] for i in ref + test]))
    exclude = {text[i].casefold() for i in ref + test}
    exclude.update(r["text"].strip().casefold() for r in c.bank()[0])
    items = []
    for key in sorted(
        text, key=lambda k: hashlib.sha256(("gloss" + k).encode()).digest()
    ):
        s = text[key]
        if not 20 <= len(s) <= 240 or s.casefold() in exclude:
            continue
        exclude.add(s.casefold())
        items.append(s)
        if len(items) == 50000:
            break
    if len(items) != 50000:
        raise ValueError("insufficient distinct definitions")
    path = folder / "glosses"
    path.mkdir(exist_ok=True)
    for start in range(0, len(items), 1000):
        (path / f"{start:05}.txt").write_text(json.dumps(items[start : start + 1000]))


def score(folder):
    parents, text = read(folder)
    ref, test = sample(parents, text)
    ids = ref + test
    x = unit(
        np.fromfile(folder / "word.f32", "<f4").reshape(len(ids), 1024).astype(float)
    )
    train = np.arange(len(ref))
    graph = {"Thing": []}

    def add(k):
        if k in graph:
            return
        graph[k] = parents[k] or ["Thing"]
        for a in graph[k]:
            add(a)

    for k in ids:
        add(k)
    z = open_set(
        kernel(x, train[len(train) // 4 :]),
        train,
        np.arange(len(ref), len(ids)),
        ids,
        graph,
    )
    save("word.json", dict(references=ref, queries=test, score=z))


if __name__ == "__main__":
    {"prepare": prepare, "score": score}[sys.argv[1]](Path(sys.argv[2]))
