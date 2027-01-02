"""Join sealed predictions with held-out labels, then count and compare paired decisions."""

import sys
from pathlib import Path

import numpy as np
from q53_data import D, load, rows, save, sha, vectors
from q53_fit import panels
from q53_model import ARMS, unit
from q53_recount import recount
from scipy.stats import pearsonr, spearmanr


def stats(p, y):
    guess = p.argmax(1)
    grid = np.bincount(3 * y + guess, minlength=9).reshape(3, 3)
    tp = grid.diagonal()
    bins = np.minimum(9, (p.max(1) * 10).astype(int))
    ok = y == guess
    return {
        "hits": int(ok.sum()),
        "confusion": grid.tolist(),
        "macroF1": float((2 * tp / (grid.sum(0) + grid.sum(1)).clip(1)).mean()),
        "balancedRecall": float((tp / grid.sum(1).clip(1)).mean()),
        "nll": float(-np.log(p[np.arange(len(y)), y].clip(1e-15)).mean()),
        "brier": float(((p - np.eye(3)[y]) ** 2).sum(1).mean()),
        "ece10": float(np.abs(np.bincount(bins, weights=p.max(1) - ok)).sum() / len(y)),
    }


def paired(indices, columns):
    ids, group = np.unique(indices, return_inverse=True)
    n = len(ids)
    totals = np.vstack(
        [
            np.bincount(group, weights=v)
            for v in [np.ones(len(group)), *columns.values()]
        ]
    ).T
    rng = np.random.default_rng(530053)
    boot = []
    for _ in range(20):
        s = rng.multinomial(n, np.ones(n) / n, size=500) @ totals
        boot.append(s[:, 1:] / s[:, :1])
    q = np.quantile(np.vstack(boot), [0.025, 0.975], axis=0)
    return {
        k: [float(np.mean(v)), *q[:, i].tolist()]
        for i, (k, v) in enumerate(columns.items())
    }


def readback(root, v, pool, outputs):
    # Blind receiver gets independently re-embedded messages, no gold or source.
    def read(tag):
        return unit(np.fromfile(root / f"{tag}.f32", "<f4").reshape(-1, 1024))

    a = read("anchor")
    m = read("message")
    anchors = a[24:].reshape(24, 3, -1)
    bank = unit([v[h] for p, h in pool])
    idx = (m @ bank.T).argmax(1)
    claim_ok = idx == np.arange(len(pool))
    raw = (m @ unit(anchors.mean(0)).T).argmax(1)
    keys = unit((anchors - a[:24, None, :]).mean(0))
    delta = ((m - bank[idx]) @ keys.T).argmax(1)
    target = np.vstack([outputs[k]["hybrid"] for k in ["field", "transfer"]])
    status = target.argmax(1)
    active = target.max(1) >= np.concatenate(
        [outputs[k]["cut"] for k in ["field", "transfer"]]
    )

    def tally(mask):
        return {
            "n": int(mask.sum()),
            "claim": int(claim_ok[mask].sum()),
            "rawStatus": int((raw[mask] == status[mask]).sum()),
            "status": int((delta[mask] == status[mask]).sum()),
            "joint": int((claim_ok & (delta == status) & mask).sum()),
        }

    return {
        "all": tally(np.ones(len(pool), bool)),
        "selected": tally(active),
        "perSelectedLabel": [tally(active & (status == i)) for i in range(3)],
        "files": {k: sha(root / f"{k}.f32") for k in ["message", "anchor"]},
    }


def retrieval(root, examples, result):
    d = load(root / "retrieved.json")
    n = len(examples)
    rank = np.asarray(d["rank"])
    prob = np.asarray(d["prob"])
    gold = np.arange(n) // 3
    assert len({r[1] for r in examples}) == 96
    out = {}
    for i, name in enumerate(["field", "transfer"]):
        entries = np.arange(i * 144, (i + 1) * 144)
        y = np.array([r[3] for r in examples])
        hit = rank == gold[:, None]
        joint = hit & (prob.argmax(2) == y[:, None])
        found = hit[entries, 0]
        first = joint[entries, 0]
        cut = np.array(result[name]["cut"])
        selected = prob[entries, 0].max(1) >= cut
        out[name] = {
            "n": len(entries),
            "top1": int(found.sum()),
            "top3": int(hit[entries].any(1).sum()),
            "joint": int(first.sum()),
            "jointTop3Oracle": int(joint[entries].any(1).sum()),
            "selected": int(selected.sum()),
            "correctSelected": int((selected & first).sum()),
        }
    return out


def run(root):
    if not __debug__:
        raise RuntimeError("assertions required")
    assert sha(root / "seal.json") == sha(D / "seal.json")
    seal = load(D / "seal.json")
    for name, h in seal["files"].items():
        assert sha(root / name) == h, name
    for name, h in seal["source"].items():
        assert sha(D / name) == h, name
    out = load(root / "predictions.json")
    data = rows(root)
    pairs, _, components = panels(data)
    check = recount(root)
    results = {"recount": check, "seal": sha(D / "seal.json"), "panels": {}}
    gates = {}
    for name, record in out.items():
        original = "sick" if name == "disjoint" else name
        a = data[original]
        y = np.array([r[3] for r in a])
        n = len(y)
        pred = {k: np.asarray(record[k]) for k in ARMS}
        p = pred["hybrid"]
        ok = (p.argmax(1) == y).astype(int)
        groups = components[-n:] if original == "sick" else [r[1] for r in a]
        cnt = np.unique(groups, return_counts=True)[1]
        stats_arm = {k: stats(prob, y) for k, prob in pred.items()}
        activation = p.max(1) >= np.asarray(record["cut"])
        for key in ("macroF1", "hits", "confusion"):
            np.testing.assert_allclose(
                stats_arm["hybrid"][key], check[name][key], rtol=0, atol=1e-12
            )
        assert check[name]["selected"] == int(activation.sum())
        assert check[name]["correctSelected"] == int(ok[activation].sum())
        assert check[name]["cosineHits"] == stats_arm["cosine"]["hits"]
        assert check[name]["eligible"] == n
        delta = paired(
            groups,
            {
                "hybrid": ok,
                **{
                    k: ok - (prob.argmax(1) == y)
                    for k, prob in pred.items()
                    if k != "hybrid"
                },
            },
        )
        r = {
            "n": n,
            "groups": len(cnt),
            "maxGroup": int(max(cnt)),
            "models": stats_arm,
            "delta": delta,
            "coverage": float(activation.mean()),
            "selectiveAccuracy": float(ok[activation].mean())
            if activation.any()
            else None,
            "meanConfidence": float(p.max(1).mean()),
            "selectedByLabel": np.bincount(
                p[activation].argmax(1), minlength=3
            ).tolist(),
            "reversedChanged": int(
                (p.argmax(1) != np.argmax(record["reversed"], 1)).sum()
            ),
            "shuffledOldHits": int((np.argmax(record["shuffled"], 1) == y).sum()),
        }
        if original == "sick":
            seen = {s for k in ["train", "trial"] for pair in pairs[k] for s in pair}
            known = {pair for k in ["train", "trial"] for pair in pairs[k]}
            keep = groups != np.bincount(groups).argmax()
            novel = np.array(
                [u not in seen and v not in seen for u, v in pairs["sick"]]
            )
            fresh = np.array(
                [(u, v) not in known and (v, u) not in known for u, v in pairs["sick"]]
            )
            sim = np.array([r[4] for r in a])
            r["sensitivity"] = {}
            for part, mask in [
                ("excludingLargest", keep),
                ("bothNew", novel),
                ("pairNew", fresh),
            ]:
                r["sensitivity"][part] = {
                    "n": int(mask.sum()),
                    "modelHits": {
                        k: int((v[mask].argmax(1) == y[mask]).sum())
                        for k, v in pred.items()
                    },
                }
            r["relatedness"] = {
                k: {
                    "pearson": float(pearsonr(record[k], sim).statistic),
                    "spearman": float(spearmanr(record[k], sim).statistic),
                }
                for k in ["similarity", "relatedness"]
            }
            r["relatedness"]["mae"] = float(abs(sim - record["relatedness"]).mean())
            r["relatedness"]["rmse"] = float(
                np.sqrt(np.mean((sim - record["relatedness"]) ** 2))
            )
        if name in ("field", "transfer"):
            r["completeTriplets"] = int(ok.reshape(-1, 3).all(1).sum())
            r["skills"] = {}
            for k in sorted({a_i[-1] for a_i in a}):
                ix = np.array([row[-1] == k for row in a])
                r["skills"][k] = [
                    int(ix.sum()),
                    int(ok[ix].sum()),
                    int(ok[ix].reshape(-1, 3).all(1).sum()),
                ]
        results["panels"][name] = r
        if name != "sick":
            gates[name] = {
                "macro": stats_arm["hybrid"]["macroF1"] >= 0.60,
                "cosine": delta["cosine"][1] > 0,
                "claim": delta["claim"][1] > 0,
                "coverage": r["coverage"] >= 0.25,
                "precision": (r["selectiveAccuracy"] or 0) >= 0.85,
            }
    results["retrieval"] = retrieval(root, data["field"] + data["transfer"], out)
    for k in ["field", "transfer"]:
        gates[k].update(
            triplets=results["panels"][k]["completeTriplets"] >= 16,
            joint=results["retrieval"][k]["joint"] >= 0.60 * 144,
        )
    results["return"] = readback(
        root, vectors(root), pairs["field"] + pairs["transfer"], out
    )
    gates["receiver"] = {
        "allStatuses": all(
            m["n"] > 0 and m["joint"] >= 0.95 * m["n"]
            for m in results["return"]["perSelectedLabel"]
        )
    }
    results["gates"] = gates
    results["passed"] = all(all(g.values()) for g in gates.values())
    save(root / "results.json", results)
    return results


if __name__ == "__main__":
    run(Path(sys.argv[1]))
