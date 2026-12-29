"""Learn ordered participant and verb contrasts only from the three closed Q65c panels."""

import re
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_freeze import digest
from q65_reader import PEOPLE, VERBS
from q65c_calibrate import PUBLIC, _batches, _example_block

ROOT = PUBLIC.parent / "q65d"
PANELS = (PUBLIC, PUBLIC / "confirmation", PUBLIC / "final")
ROLE = 0.05
PREDICATE = 0.08


def supervision(records):
    """Read signed roles and literal order. Multiple background verbs are allowed."""
    y = np.zeros((len(records), 40))
    for i, (text, f) in enumerate(records):
        tokens = re.findall(r"\b\w+\b", text)
        a, b = f["actor"], f["recipient"]
        if a == b or tokens.count(a) != 1 or tokens.count(b) != 1:
            raise ValueError("ambiguous training mentions")
        y[i, PEOPLE.index(a)] = 1
        y[i, PEOPLE.index(b)] = -1
        y[i, 32 + VERBS.index(f["verb"])] = 1
        y[i, 39] = 1 if tokens.index(a) < tokens.index(b) else -1
    return y


def training(folder, public):
    folder = Path(folder)
    fit = load(folder / "fit.json")
    _, _, receipt = _example_block(folder, public, fit["base"], fit["model"])
    rows = load(folder / "panel.json")
    texts = sorted((r["text"] for r in rows), key=digest)
    vectors = folder / "vectors" if (folder / "vectors").is_dir() else folder
    x = _batches(vectors, "source", texts, {})
    idx = {k: i for i, k in enumerate(texts)}
    triples = {}
    for row in rows:
        if row["type"] not in ("request", "agenda"):
            continue
        k = (
            row["type"],
            row["block"],
            row["form"],
            row["flip"],
            row["facts"][0]["negative"],
        )
        triples.setdefault(k, {})[row["view"]] = row
    if len(triples) != 512:
        raise ValueError("training groups")
    records = []
    for views in triples.values():
        for v in ("clean", "neutral", "cue"):
            r = views[v]
            if r["facts"] != views["clean"]["facts"]:
                raise ValueError("mismatched triple")
            records.append((r["text"], r["facts"][0]))
    return (
        unit(x[[idx[t] for t, _ in records]]),
        supervision(records),
        dict(receipt, rows=len(records)),
    )


def fit(x, y, center, base, offset):
    """Dual ridge on the observed pair. Never treat absent people as receivers."""
    z = x - center
    pairs = y[:, :16]
    k = (z @ z.T) * (pairs @ pairs.T)
    k.flat[:: len(k) + 1] += ROLE
    rhs = np.stack((np.ones(len(k)), y[:, 39]), axis=1)
    coeff = np.linalg.solve(k, rhs)
    axes = np.stack([z.T @ (pairs * w[:, None]) for w in coeff.T])
    # Fitted fields predict the same verb and role order in each matched triple.
    # Fit a correction to the historical scores, with an unpenalized intercept.
    means = z.reshape(-1, 3, z.shape[1]).mean(1, keepdims=True)
    within = (z.reshape(means.shape[0], 3, -1) - means).reshape(z.shape)
    avg = z.mean(0)
    xc = z - avg
    truth = np.column_stack((y[:, 32:38], y[:, 39]))
    gram = xc.T @ xc + within.T @ within
    delta = np.linalg.solve(
        gram + PREDICATE * np.eye(xc.shape[1]),
        xc.T @ (truth - truth.mean(0)) - gram @ base,
    )
    intercept = truth.mean(0) - avg @ (base + delta) - offset
    return {"roles": axes, "delta": delta, "bias": intercept}


def prior():
    with np.load(PUBLIC.parent / "q65/q65.npz", allow_pickle=False) as w:
        columns = [*range(32, 38), 39]
        return w["center"], w["axes"][:, columns], w["offset"][columns]


def train(paths, out):
    blocks = [training(path, p) for path, p in zip(paths, PANELS, strict=True)]
    state = fit(
        np.vstack([x for x, _, _ in blocks]),
        np.vstack([y for _, y, _ in blocks]),
        *prior(),
    )
    if any(not np.isfinite(a).all() for a in state.values()):
        raise ValueError("nonfinite model")
    out = Path(out)
    out.mkdir(exist_ok=True, parents=True)
    np.savez_compressed(out / "pair.npz", **state)
    info = {
        "training": [b[2] for b in blocks],
        "model": sha(out / "pair.npz"),
        "trainer": sha(Path(__file__)),
        "base": sha(PUBLIC.parent / "q65/q65.npz"),
        "role_penalty": ROLE,
        "predicate_penalty": PREDICATE,
        "verbs": list(VERBS),
        "rows": sum(len(b[0]) for b in blocks),
    }
    save(out / "training.json", info)
    return info


if __name__ == "__main__":
    import sys

    print(train(sys.argv[1:-1], sys.argv[-1]))
