"""Follow-up diagnostics after the primary join. Never predict a row using the opposite return."""

import sys
from pathlib import Path

import numpy as np
from coverage_audit import intervals
from coverage_data import block as oldblock
from q48_data import digest, save
from q48_model import load
from q49_model import matrix
from readback_data import LAST, D, N, block
from readback_freeze import EPS


def split(m):
    return (m[:, 0] + m[:, 1]) / 2, (m[:, 0] - m[:, 1]) / 2


def details(y, k):
    # Rows of each pair are in opposite role order. Both margins favor self when positive.
    gram = np.einsum("bqd,bsvd->bqsv", y, k)
    own, other = gram[:, [0, 1], [0, 1]], gram[:, [0, 1], [1, 0]]
    m = own.max(-1) - other.max(-1)
    passive = own[:, :, 1] - other[:, :, 1]
    u = y[:, 0] - y[:, 1]
    v = k[:, 0, 1] - k[:, 1, 1]
    s, b = split(passive)
    np.testing.assert_allclose(s, (u * v).sum(1) / 2, atol=1e-12, rtol=0)
    np.testing.assert_allclose(b, (y.mean(1) * v).sum(1), atol=1e-12, rtol=0)
    cos = 2 * s / (np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1))
    return m, passive, cos


def describe(z):
    s, b = split(z)
    full = (z > EPS).all(1)
    collapse = z[:, 0] * z[:, 1] < 0

    def med(a, mask):
        return float(np.median(a[mask])) if mask.any() else None

    return {
        "pairs": len(s),
        "positive": int((s > EPS).sum()),
        "minSignal": float(s.min()),
        "collapse": int(collapse.sum()),
        "collapsePositive": int((collapse & (s > EPS)).sum()),
        "swaps": int((z < -EPS).all(1).sum()),
        "complete": int(full.sum()),
        "medianSignalComplete": med(s, full),
        "medianSignalCollapse": med(s, collapse),
        "medianAbsBiasComplete": med(abs(b), full),
        "medianAbsBiasCollapse": med(abs(b), collapse),
    }


def panel(root, prior=False):
    folder = LAST if prior else D
    n = 52 if prior else N
    lock = load(folder / "blind.json")
    records = []
    reserved = []
    corrections = []
    for i in range(n):
        assert digest(root / f"{i}.f32") == lock["vectors"][str(i)]
        z = matrix(root, i)
        _, _, states, ids, _ = (oldblock if prior else block)(i)
        ok = np.array([states[t // 2] == "yes" for t in ids[::2]])
        k = z[:100].reshape(5, 20, -1)[:, :4].reshape(5, 2, 2, -1)
        y = z[200:210].reshape(5, 2, -1)
        margins, passive, cos = details(y, k)
        records.append((margins[ok], passive[ok], cos[ok]))
        reserved.append(margins[~ok])
        if not prior:
            # Reference-only mean of both passive paraphrase keys with the renderer prefix.
            # Retrieve the event without knowing its direction and classify each query independently.
            bank = k.reshape(20, -1)
            rows = y.reshape(10, -1)
            event = (rows @ bank.T).reshape(10, 5, 4).max(2).argmax(1)
            anchor = z[250:270].reshape(5, 2, 2, -1)[:, :, 1].mean(1)
            delta = k[:, 0, 1] - k[:, 1, 1]
            score = ((rows - anchor[event]) * delta[event]).sum(1)
            pred = np.where(abs(score) > EPS, 2 * event + (score < 0), -1)
            new = (pred == np.arange(10)).reshape(5, 2)[ok]
            base = margins[ok] > EPS
            corrections.append(
                [
                    int(new.sum()),
                    int((new & ~base).sum()),
                    int((~new & base).sum()),
                    int(new.sum() - base.sum()),
                ]
            )
    m, p, c = [np.concatenate(a) for a in zip(*records, strict=True)]
    result = {
        "nearest": describe(m),
        "passive": describe(p),
        "meanPassiveCosine": float(c.mean()),
        "minPassiveCosine": float(c.min()),
        "meanSquaredPassiveCosine": float((c * c).mean()),
        "unverifiedReferencePairs": describe(np.concatenate(reserved)),
    }
    if not prior:
        ix = np.random.default_rng(62011).integers(n, size=(50000, n))
        z = np.array(corrections)
        result["wrapperOffset"] = {
            "correctRepairsDamages": z.sum(0).tolist()[:3],
            "vsNearest": intervals(z[:, 3], ix),
        }
    return result


def sparse_loss(root):
    plans = load(root / "plans.json")
    blocks = load(root / "blocks.json")
    assert digest(root / "plans.json") == load(D / "blind.json")["plans"]
    assert digest(root / "blocks.json") == load(D / "results.json")["blocks"]
    from readback_audit import choose, pools

    totals = np.zeros(5, int)
    for i, e in enumerate(plans):
        _, _, states, ids, y = block(i)
        subset = next(p for tag, p in pools(y, i) if tag == "both1")[:1]
        chosen, _ = choose(subset, e["plan"], "balanced")
        lost = np.zeros(5, int)
        for j in subset[0]:
            t = y[j]
            if t < 0 or states[t // 2] != "yes":
                continue
            pred = e["plan"]["slots"]["nearest"][j]
            if ids[pred] // 2 != t // 2:
                lost[0] += 1
            elif ids[pred] != t:
                lost[1] += 1
            elif j not in chosen[0]:
                lost[2] += 1
            elif e["returns"]["nearest"][pred] != pred:
                lost[3] += 1
            else:
                lost[4] += 1
        row = blocks[i]["one"]["balanced"]
        assert (
            lost.sum() == 6
            and lost[4] == row["correct"]
            and lost[3] == row["after"]
            and lost[:3].sum() == row["before"]
        )
        totals += lost
    return dict(
        zip(
            (
                "wrongEvent",
                "reverseProposal",
                "notSelectedDespiteCorrectProposal",
                "readback",
                "success",
            ),
            totals.tolist(),
            strict=True,
        )
    )


def fresh(root):
    return {"fresh": panel(root), "sparse": sparse_loss(root)}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    report = fresh(root)
    report["original"] = panel(Path(sys.argv[2]), True)
    save(D / "contrast.json", report)
