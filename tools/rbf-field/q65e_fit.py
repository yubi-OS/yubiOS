"""Q65e construction routing. Training uses only the seven completed C/D studies."""

import json
import re
import sys
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_freeze import digest
from q61_sources import carrier
from q64b_panel import accepted
from q65_reader import PEOPLE, VERBS
from q65c_calibrate import _batches
from q65d_fit import PANELS as C_PANELS
from q65d_fit import ROOT as D

ROOT = D.parent / "q65e"
PANELS = (*C_PANELS, D, D / "confirmation", D / "recovery", D / "validation")
CONSTRUCTIONS = (
    "active_to",
    "dative",
    "fronted",
    "recipient",
    "object_by",
    "object_to",
)


def construction(text, f):
    """Only training data. One transfer with two unambiguous named arguments."""
    a, b = f["actor"], f["recipient"]
    tokens = re.findall(r"\b\w+\b", text)
    if a == b or tokens.count(a) != 1 or tokens.count(b) != 1:
        raise ValueError("ambiguous role supervision")
    reverse = tokens.index(b) < tokens.index(a)
    if re.search(rf"\b{re.escape(b)} was\b", text):
        return 3
    if "were" in tokens:
        return 4 + int(reverse)
    if reverse:
        return 2
    return int("to " + b not in text)


def ridge(z, y, penalty):
    if penalty <= 0 or len(z) != len(y) or not len(z):
        raise ValueError("invalid fit")
    return np.linalg.solve(z.T @ z + penalty * np.eye(z.shape[1]), z.T @ y)


def examples(path, public):
    path = Path(path)
    # Bind all source and span batches to the public receipts before reading labels.
    lock = load(public / "fingerprints.json")
    for filename in ("panel.json", "cuts.json", "lists.json"):
        if sha(path / filename) != lock["inputs"][filename]:
            raise ValueError("changed training kit: " + filename)
    rows = load(path / "panel.json")
    cuts = load(path / "cuts.json")
    texts = sorted([r["text"] for r in rows], key=digest)
    spans = set()
    for text in texts:
        cut = cuts[digest(text)]
        bounds = cut["old"] + [
            m["span"] for m in accepted(cut["prior"]) + accepted(cut["trace"])
        ]
        spans.update(carrier(text, *b) for b in bounds)
    manifest = {}
    raw = _batches(path / "vectors", "source", texts, manifest)
    _batches(
        path / "vectors", "span", sorted(spans.difference(texts), key=digest), manifest
    )
    if digest(json.dumps(manifest, sort_keys=True)) != lock["source_batches"]:
        raise ValueError("changed historical vectors or text order")
    receipt = {"study": str(public.relative_to(D.parent))}
    idx = {t: i for i, t in enumerate(texts)}
    ids = []
    y = []
    for row in rows:
        text = row["text"]
        if row["type"] in ("request", "agenda"):
            style = construction(text, row["facts"][0])
        elif public not in C_PANELS and row["type"] == "single":
            style = -1
        else:
            continue
        (f,) = row["facts"]
        ids.append(idx[text])
        y.append(
            [
                style,
                PEOPLE.index(f["actor"]),
                PEOPLE.index(f["recipient"]),
                VERBS.index(f["verb"]),
                1 if f["negative"] else -1,
            ]
        )
    cats = np.array(y)
    if np.bincount(cats[:, 0] + 1, minlength=7).tolist() != [
        0 if public in C_PANELS else 96,
        192,
        192,
        384,
        384,
        192,
        192,
    ]:
        raise ValueError("training groups changed")
    return unit(raw[ids]), cats, {**receipt, "rows": len(y)}


def fit(x, y):
    styles, a, b, verb, negative = y.T
    use = styles >= 0
    center = x[use].mean(0)
    z = x - center
    d = np.eye(len(PEOPLE))[a] - np.eye(len(PEOPLE))[b]
    targets = np.eye(len(CONSTRUCTIONS))[styles[use]]
    experts = np.stack(
        [ridge(z[styles == g], d[styles == g], 0.05) for g in range(len(CONSTRUCTIONS))]
    )
    values = np.column_stack([np.eye(len(VERBS))[verb], negative])
    weights = np.where(use, 1.0, 4.0)
    mu = np.average(x, axis=0, weights=weights)
    bias = np.average(values, axis=0, weights=weights)
    w = np.sqrt(weights[:, None])
    return {
        "center": center,
        "shared": ridge(z[use], d[use], 0.15),
        "gate": ridge(z[use], targets, 0.05),
        "prior": targets.mean(0),
        "experts": experts,
        "mu": mu,
        "bias": bias,
        "target": ridge((x - mu) * w, (values - bias) * w, 0.1),
    }


def train(paths, out):
    samples = [examples(folder, p) for folder, p in zip(paths, PANELS, strict=True)]
    x, y = (np.vstack([v[i] for v in samples]) for i in (0, 1))
    state = fit(x, y)
    if any(not np.isfinite(v).all() for v in state.values()):
        raise ValueError("nonfinite model")
    out = Path(out)
    out.mkdir(exist_ok=True, parents=True)
    np.savez_compressed(out / "construction.npz", **state)
    info = {
        "training": [v[2] for v in samples],
        "trainer": sha(Path(__file__)),
        "rows": len(y),
        "controlled": int(sum(y[:, 0] >= 0)),
        "authored_weight": 4,
        "categories": list(CONSTRUCTIONS),
        "verbs": list(VERBS),
        "people": list(PEOPLE),
        "model": sha(out / "construction.npz"),
    }
    save(out / "training.json", info)
    return info


if __name__ == "__main__":
    print(train(sys.argv[1:-1], sys.argv[-1]))
