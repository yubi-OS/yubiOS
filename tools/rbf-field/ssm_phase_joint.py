"""Unseen, explicitly enumerated alternatives. The table is supplied, not inferred from raw reports."""

from itertools import product

import numpy as np
from q54_decoder import unit
from q55_data import batches, embeddings
from q55_freeze import digest
from ssm_golden_panel import design
from ssm_incidence import pack, unpack

# Row-major (same/different report identity) x (reverse/forward transfer).
MASKS = (6, 9, 7, 11, 13, 14, 15)
MODES = ("key", "probe", "reordered", "receipt")


def layout():
    for b in design():
        a, v, w = b["events"][0]["reference"][0].split()
        for mask in MASKS:
            key, probe, receipt = [], [], []
            for i, (same, forward) in enumerate(product((True, False), (False, True))):
                if not mask & (1 << i):
                    continue
                u, t = (a, w) if forward else (w, a)
                key.append(
                    ("one incident" if same else "two incidents")
                    + f" with {u} having {v} {t}"
                )
                probe.append(
                    ("the records coincide" if same else "the records are distinct")
                    + f" and {t} was {v} by {u}"
                )
                receipt.append(
                    ("shared" if same else "separate") + f" reports, {u} {v} {t}"
                )
            yield (
                "Only these options remain: " + " or ".join(key) + ".",
                "The possibilities are: " + " or ".join(probe) + ".",
                "The possibilities are: " + " or ".join(probe[::-1]) + ".",
                "Allowed cases: " + " or ".join(receipt) + ".",
            )


def texts():
    out = sorted([t for r in layout() for t in r], key=digest)
    if len(out) != len(set(out)):
        raise ValueError("ambiguous text")
    return out


def prepare(root):
    batches(root, "joint", texts())


def evaluate(ids):
    predicted = np.array(MASKS)[ids]
    gold = np.broadcast_to(MASKS, ids.shape)
    edges = np.array([1, 2, 4, 8])

    def table(a):
        return (a[..., None] & edges) > 0

    x, y = table(predicted), table(gold)
    exact = predicted == gold
    return {
        "exact": int(exact.sum()),
        "exact_by_mask": exact.sum(0).tolist(),
        "equal_spectrum": int((x.sum(-1) == y.sum(-1)).sum()),
        "added": int((x & ~y).sum()),
        "omitted": int((~x & y).sum()),
        "correct_conditional": int((x == y).reshape(-1, 2).all(1).sum()),
        "corner_exact": int(exact[:, 2:6].sum()),
        "corner_shape": int((x[:, 2:6].sum(-1) == 3).sum()),
    }


def run(root):
    bank, manifest = embeddings(root, "joint", texts())
    keys, u, v, r = (
        unit([bank[t] for row in layout() for t in row])
        .reshape(-1, 7, 4, 1024)
        .transpose(2, 0, 1, 3)
    )
    n = len(keys)
    truth = np.broadcast_to(np.arange(len(MASKS)), (n, 7))
    for m in MASKS:
        joint = tuple((str(i // 2), bool(i % 2)) for i in range(4) if m & (1 << i))
        if unpack(pack(joint)) != joint:
            raise ValueError("lost label")
    out = {
        "manifest": manifest,
        "masks": MASKS,
        "n": truth.size,
        "labeled": evaluate(truth),
        "projection": evaluate(np.full_like(truth, 6)),
    }
    for label in ("cosine", "centered"):

        def pick(x, center=label == "centered"):
            def norm(vec):
                return vec / np.linalg.norm(vec, axis=-1, keepdims=True)

            offset = keys.mean(1, keepdims=True) if center else 0
            return (norm(x - offset) @ norm(keys - offset).swapaxes(-2, -1)).argmax(-1)

        a, b, ret = map(pick, (u, v, r))
        final = ret[np.arange(n)[:, None], a]
        out[label] = {
            "probe": evaluate(a),
            "reordered": evaluate(b),
            "receipt": evaluate(ret),
            "returned": evaluate(final),
            "stable_wrong": int(((a == final) & (a != truth)).sum()),
            "order_changes": int((a != b).sum()),
            "ids": [z.tolist() for z in (a, b, ret)],
        }
    return out
