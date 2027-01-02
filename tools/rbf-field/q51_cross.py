"""Exploratory decompositions. Paired interventions are evaluator-only ceilings/diagnostics."""

import sys
from pathlib import Path

import numpy as np
from q48_data import save
from q48_model import load
from q49_data import bridge
from q49_model import matrix
from q50_model import margins
from q51_audit import aggregate, paired
from q51_data import N, block
from q51_model import EPS, D, features, margin, slots


def decomposition(x, z, valid):
    # Hybrid margins are deliberately forbidden to the decision paths.
    b = x.mean(1)
    s = (x[:, 0] - x[:, 1]) / 2
    b1 = z.mean(1)
    s1 = (z[:, 0] - z[:, 1]) / 2
    out = {}
    base = (x * np.array([1, -1]) > EPS) & valid[:, None]
    for key, c, t in [
        ("before", b, s),
        ("commonOnly", b1, s),
        ("differentialOnly", b, s1),
        ("joint", b1, s1),
    ]:
        hit = np.column_stack([c + t > EPS, c - t < -EPS]) & valid[:, None]
        out[key] = {
            "hits": int(hit.sum()),
            "both": int(hit.all(1).sum()),
            "repairs": int((hit & ~base).sum()),
            "losses": int((base & ~hit).sum()),
            "swaps": int((valid & (t < -abs(c) - EPS)).sum()),
        }
    out["valid"] = int(valid.sum())
    return out


def group(i, root, log, model):
    out = load(root / f"{i}.blind")
    _, _, _, ids, y, _first, qs = block(i)
    p, r = paired(i)
    truth = np.array([ids.index(y[j]) for j in p[:, 0]])
    good = (np.asarray(out["events"])[p] == (truth // 2)[:, None]).all(1)
    d = {
        "proposal": decomposition(
            np.array(out["m"]["base"])[p],
            np.array(out["m"][model["proposal"]])[p],
            good,
        ),
        "receiver": decomposition(
            np.array(out["returnMargins"]["uncorrected"])[r],
            np.array(out["returnMargins"][model["receiver"]])[r],
            (np.array(out["read"]["base"])[r] // 2 == r // 2).all(1),
        ),
    }
    for v, key in enumerate(["active", "passive"]):
        use = np.array([qs[j][3] == v for j in p[:, 0]])
        d[key] = decomposition(
            np.array(out["m"]["base"])[p[use]],
            np.array(out["m"][model["proposal"]])[p[use]],
            good[use],
        )

    # Pairwise changes in the exact ordered sets on the sparse task.
    def hits(tag, key):
        return {
            u
            for _, u, reply, _ in log["primary_" + tag]
            if reply == "yes" and out["read"][key][u] == u
        }

    base = hits("base", "base")
    cand = hits("new", model["receiver"])
    d["jointChanges"] = {
        "added": len(cand - base),
        "lost": len(base - cand),
        "kept": len(cand & base),
        "won": int(len(cand) > len(base)),
        "tied": int(len(cand) == len(base)),
        "lostFamily": int(len(cand) < len(base)),
    }
    for tag in ["base", "new", "new_otherOrder"]:
        arms = {}
        old = hits(tag, "base")
        for key in out["read"]:
            pool = hits(tag, key)
            arms[key] = [len(pool), len(pool - old), len(old - pool)]
        d[tag + "Receivers"] = arms
    # Signed and squared spectra on matched panels. Reverse the keys, not the inputs.
    z = matrix(root, i)
    j = p.ravel()
    x = z[100 + j]
    f = z[:100].reshape(5, 20, -1)[:, 4:].reshape(5, 2, 8, -1)
    k = f[np.asarray(out["events"])[j]].reshape(-1, 8, 1024)
    u = x.repeat(2, axis=0)
    s, prod, rel, uv, share, _ = margins(u, k)
    rev = margins(u, np.roll(k, 4, 1))
    np.testing.assert_allclose(s * s, rev[0] ** 2, atol=1e-12)
    np.testing.assert_allclose(prod, -rev[1], atol=1e-12)
    np.testing.assert_allclose(rel, -rev[2], atol=1e-9)
    # Average the two constructions with equal weights.
    votes = {}
    for tag, scores in [
        ("raw", prod),
        ("relative", rel),
        ("balance", uv[:, :, 0]),
        ("share", share),
    ]:
        value = scores.reshape(len(x), 2, 3).mean(1)
        vote = value * np.tile([1, -1], len(p))[:, None] > EPS
        votes[tag] = (vote & good.repeat(2)[:, None]).sum(0).tolist()
    d["products"] = votes
    return d


def closed(root, model):
    text, bank, decisions, cases = bridge()
    truth = np.array([bank.index(tuple(c["expected"])) for c in cases])
    valid = np.array(
        [
            a["proposals"]["full"] == b["expected"]
            for a, b in zip(decisions, cases, strict=True)
        ]
    )
    z = matrix(root, "bridge")
    k = np.concatenate(
        [z[:288].reshape(-1, 4, 1024), matrix(root, "extra").reshape(-1, 16, 1024)],
        axis=1,
    )
    f = features(z[288::2], k, np.load(root / "means.npy"), True)
    codes = [
        "dual" if ". " in t else "passive" if " is " in t else "active"
        for t in text[288::2]
    ]
    out = {}
    for tag in sorted(set(codes)):
        m = np.array(codes) == tag
        counts = {"total": int(m.sum()), "order": int((m & valid).sum())}
        for arm in ["base", "uncorrected", model["receiver"]]:
            score = f["m"] if arm == "uncorrected" else margin(f, model["fit"][1], arm)
            counts[arm] = int(((slots(f, score) == truth) & m & valid).sum())
        out[tag] = counts
    return out


def run(root):
    model = load(D / "model.json")
    logs = load(root / "receipts.json")
    assert len(logs) == N
    rows = [group(i, root, log, model) for i, log in enumerate(logs)]
    save(
        root / "cross.json",
        {"matched": aggregate(rows), "learned": closed(root, model)},
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
