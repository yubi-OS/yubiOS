"""Build a standalone Q53 replay. Embed only authored passages and aggregate benchmarks."""

import hashlib
import json
import random
import sys
from pathlib import Path

import numpy as np
from q53_data import HERE, KEYS, D, load, sha

NAMES = {
    "sick": "SICK test",
    "disjoint": "SICK · disjoint linked-sentence holdout",
    "conj": "ConjNLI dev",
    "cb": "CommitmentBank proxy",
    "field": "Authored · field",
    "transfer": "Authored · transfer",
}
AUTHORED = ("field", "transfer")


def check(ok, detail):
    if not ok:
        raise ValueError(f"Q53 replay mismatch in {detail}")


def probabilities(p, n):
    a = np.asarray(p)
    check(a.shape == (n, 3) and (a >= 0).all() and (a <= 1).all(), "probabilities")
    np.testing.assert_allclose(a.sum(1), 1, atol=1e-8, rtol=0)
    return a


def summary(name, record, results):
    report = results["panels"][name]
    check_row = results["recount"][name]
    n = report["n"]
    check(n == check_row["eligible"], name)
    for model, key in [("cosine", "cosineHits"), ("hybrid", "hits")]:
        p = probabilities(record[model], n)
        counts = report["models"][model]
        c = np.asarray(counts["confusion"])
        np.testing.assert_array_equal(c.sum(0), np.bincount(p.argmax(1), minlength=3))
        check(c.trace() == counts["hits"] == check_row[key], name)
        f1 = (2 * c.diagonal() / (c.sum(0) + c.sum(1)).clip(1)).mean()
        np.testing.assert_allclose(f1, counts["macroF1"], atol=1e-12, rtol=0)
    p = np.asarray(record["hybrid"])
    active = p.max(1) >= record["cut"]
    check(active.sum() == check_row["selected"], name)
    check(active.mean() == report["coverage"], name)
    check(
        round(active.sum() * (report["selectiveAccuracy"] or 0))
        == check_row["correctSelected"],
        name,
    )
    np.testing.assert_array_equal(
        np.bincount(p[active].argmax(1), minlength=3), report["selectedByLabel"]
    )
    np.testing.assert_array_equal(
        report["models"]["hybrid"]["confusion"], check_row["confusion"]
    )
    return {
        "name": NAMES[name],
        "n": n,
        "hits": check_row["hits"],
        "baseline": check_row["cosineHits"],
        "macro": report["models"]["hybrid"]["macroF1"],
    }


def examples(predictions, results, retrieved):
    source = {name: load(HERE / f"q53_{name}.json") for name in AUTHORED}
    inventory = load(D / "inventory.json")["panels"]
    bank = source["field"] + source["transfer"]
    check(
        len({r["id"] for r in bank})
        == len({r["passage"] for r in bank})
        == len(bank)
        == 96,
        "passages",
    )
    rank = np.asarray(retrieved["rank"])
    scores = np.asarray(retrieved["cosines"])
    probs = np.asarray(retrieved["prob"])
    check(
        rank.shape == scores.shape == (288, 3) and probs.shape == (288, 3, 3),
        "retrieval shapes",
    )
    check(
        ((rank >= 0) & (rank < 96)).all()
        and (np.diff(np.sort(rank, axis=1), axis=1) > 0).all(),
        "distinct ranks",
    )
    check(
        (np.abs(scores) <= 1.000001).all() and (np.diff(scores, axis=1) <= 0).all(),
        "cosines",
    )
    probabilities(probs.reshape(-1, 3), 864)
    rows = []
    for num, name in enumerate(AUTHORED):
        part = predictions[name]
        report = results["panels"][name]
        triplets = [
            (r["id"], r["passage"], r[key], j, None, r["skill"])
            for r in source[name]
            for j, key in enumerate(KEYS)
        ]
        check(
            len(triplets) == 144
            and hashlib.sha256(json.dumps(triplets).encode()).hexdigest()
            == inventory[name]["sha"],
            name,
        )
        gold = np.array([t[3] for t in triplets])
        p = np.asarray(part["hybrid"])
        active = p.max(1) >= part["cut"]
        correct = p.argmax(1) == gold
        check(
            correct[active].sum() == results["recount"][name]["correctSelected"], name
        )
        check(correct.reshape(-1, 3).all(1).sum() == report["completeTriplets"], name)
        for arm in ("hybrid", "cosine"):
            matrix = np.bincount(
                gold * 3 + np.asarray(part[arm]).argmax(1), minlength=9
            ).reshape(3, 3)
            np.testing.assert_array_equal(matrix, report["models"][arm]["confusion"])
        ix = slice(num * 144, (num + 1) * 144)
        found = rank[ix] == np.arange(num * 48, (num + 1) * 48).repeat(3)[:, None]
        joint = found & (probs[ix].argmax(2) == gold[:, None])
        chosen = probs[ix, 0].max(1) >= part["cut"]
        np.testing.assert_allclose(probs[ix][found], p[found.any(1)], rtol=0, atol=1e-6)
        expected = {
            "n": 144,
            "top1": found[:, 0].sum(),
            "top3": found.any(1).sum(),
            "joint": joint[:, 0].sum(),
            "jointTop3Oracle": joint.any(1).sum(),
            "selected": chosen.sum(),
            "correctSelected": joint[chosen, 0].sum(),
        }
        check(expected == results["retrieval"][name], name + " retrieval")
        for j, (pid, passage, claim, label, _, skill) in enumerate(triplets):
            i = num * 144 + j
            top = [
                {
                    "id": bank[k]["id"],
                    "passage": bank[k]["passage"],
                    "score": float(c),
                    "pred": int(q.argmax()),
                    "prob": q.tolist(),
                }
                for k, c, q in zip(rank[i], scores[i], probs[i], strict=True)
            ]
            rows.append(
                {
                    "id": pid,
                    "source": name,
                    "skill": skill,
                    "passage": passage,
                    "claim": claim,
                    "gold": label,
                    "pred": int(p[j].argmax()),
                    "prob": p[j].tolist(),
                    "cut": part["cut"][j],
                    "select": bool(active[j]),
                    "top": top,
                }
            )
    check(len({r["claim"] for r in rows}) == 288, "unique claims")
    random.Random(530013).shuffle(rows)
    return rows


def build(root, path):
    root = Path(root)
    results = load(root / "results.json")
    check(results["seal"] == sha(D / "seal.json"), "seal")
    seal = load(D / "seal.json")
    for name in ("predictions.json", "retrieved.json"):
        check(sha(root / name) == seal["files"][name], name)
    check(sha(D / "inventory.json") == seal["source"]["inventory.json"], "inventory")
    predictions = load(root / "predictions.json")
    panels = [summary(name, predictions[name], results) for name in NAMES]
    rows = examples(predictions, results, load(root / "retrieved.json"))
    passed = all(
        all(results["gates"][name].values())
        for name in ("conj", "cb", "field", "transfer")
    )
    data = {
        "labels": ["supported", "contradicted", "unknown"],
        "panels": panels,
        "examples": rows,
        "macroLabel": "Macro F1",
        "transferPassed": passed,
    }
    payload = json.dumps(
        data, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", r"\u003c")
    html = (HERE / "q53_reader.html").read_text(encoding="utf-8")
    check(html.count("@@DATA@@") == 1, "template")
    Path(path).write_text(html.replace("@@DATA@@", payload), encoding="utf-8")


if __name__ == "__main__":
    build(*sys.argv[1:])
