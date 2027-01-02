"""Q40 offline scoring and replay. No calls to Workers AI."""

import argparse
import hashlib
import importlib
import json

import numpy as np
from scipy.stats import binomtest
import torch

import condition as c
from grounded import DATA, expand
import reciprocal as ratio

run = importlib.import_module("grounded-run")
signed = importlib.import_module("signed-reciprocal")
read = run.read


def choices(matrix, truth):
    gap = np.diff(np.asarray(matrix), axis=1).ravel()
    pred = np.where(abs(gap) <= 1e-7, -1, (gap > 0).astype(int))
    n = int(sum(pred >= 0))
    k = int(sum(pred == truth))
    return dict(
        correct=k,
        abstain=len(pred) - n,
        selection=pred.tolist(),
        two_sided_p=binomtest(k, n).pvalue if n else 1.0,
    )


def explicit(texts, cases, reverse=False):
    predicted = [ratio.direction(t) for t in texts]
    expected = [
        (int(r["b"] > r["a"]) - int(r["b"] < r["a"])) * (-1 if reverse else 1)
        for r in cases
    ]
    ok = [p == s for p, s in zip(predicted, expected, strict=True)]
    return dict(
        sides=sum(ok[:6]),
        swaps=sum(ok[i] and ok[i + 3] for i in range(3)),
        equality=ok[-1],
        predictions=predicted,
    )


def metrics():
    cards, ix, v = run.panel()
    truth = np.array([z["verified"] for z in cards])
    assert len(cards) == 24 and truth.sum() == 12
    review = read(DATA / "review.json")
    old = read(c.ARCHIVE / "facts.json")
    candidates = ratio.load_bank(DATA, "choices", run.choices()).reshape(24, 2, 1024)
    x = c.unit(v)
    cos = lambda y: np.einsum("nd,nkd->nk", y, candidates)
    result = dict(
        bge=choices(cos(x), truth),
        bge_shifted=choices(cos(np.roll(x, -1, 0)), truth),
        render_only=0,
    )
    cases, banks = run.banks()
    records = [read(DATA / (a + ".json")) for a in "DE"]
    texts = run.prompts(records)
    lookup = dict(zip(texts, ratio.load_bank(DATA, "returns", texts), strict=True))
    f = c.Frame()
    book = run.workbook.inspect(c.ROOT.parents[1] / "ratios-of-ratios.xlsx")[0]
    canonical = [z["templates"][z["verified"]].format(*z["concepts"]) for z in cards]
    result["render_only"] = sum(
        s == expand(z["concepts"], z["templates"])[z["verified"]]
        for z, s in zip(cards, canonical, strict=True)
    )
    for j, r in enumerate(records):
        arm = r["arm"]
        base = read(c.ARCHIVE / (arm + ".json"))["direct"]
        audit = r["audit"]
        for a, b, z in zip(audit, review, cards, strict=True):
            assert a["term"] == b["term"] == z["term"]
            assert hashlib.sha256(a["soft"].encode()).hexdigest() == b["text_sha256"][j]
        stats = {
            key: choices([a[key] for a in audit], truth)
            for key in ("raw", "centered", "shifted")
        }
        stats.update(
            baseline_complete=sum(
                old[a["term"]]["grades"][arm] == "complete" for a in audit
            ),
            soft_complete=sum(z[arm + "_complete"] for z in review),
            soft_changed=sum(
                a["soft"] != base["field"][i] for a, i in zip(audit, ix, strict=True)
            ),
            known=sum(len(a["memory"]) for a in audit),
            unknown=sum(len(a["unseen"]) for a in audit),
            supplied=sum(
                a["licensed"] == s for a, s in zip(audit, canonical, strict=True)
            ),
            flipped_correct=sum(
                a["flipped"] == s for a, s in zip(audit, canonical, strict=True)
            ),
        )
        arm_result = dict(facts=stats)
        for name, bank in banks.items():
            probes = r["probes"][name]
            info = {
                key: explicit([p[key] for p in probes], cases, key == "reversed")
                for key in ("soft", "unordered", "ordered", "reversed")
            }
            info["baseline"] = explicit(base[name], cases)
            statements = [p["ordered"] for p in probes]
            y = np.stack([lookup[t] for t in statements])
            for chart, fn in (("native", lambda a: a), ("powered", f.chart)):
                m = signed.evaluate(fn(bank[:7]), fn(y), cases, statements)
                info[chart] = dict(
                    sides=m["correct_sides"],
                    swaps=m["complete_swaps"],
                    equality_bias=m["equality_score"],
                    null=m["reference_swap_null"],
                    margins=[row["score_log2"] for row in m["rows"]],
                )
            arm_result[name] = info
        checks = []
        for (s, i, a, b), row in zip(book, r["workbook"], strict=True):
            assert (s, i) == (row["sheet"], row["row"])
            checks.append(
                row["text"].startswith(f"A equals {a}. B equals {b}. ")
                and ratio.direction(row["text"]) == int(b > a) - int(b < a)
            )
        assert len(checks) == 70
        arm_result["workbook"] = sum(checks)
        result[arm] = arm_result
    prev = 0.0
    for mult, stat in zip(
        (2, 1),
        sorted(
            [result[a]["facts"]["centered"] for a in "DE"],
            key=lambda d: d["two_sided_p"],
        ),
    ):
        prev = min(1.0, max(prev, mult * stat["two_sided_p"]))
        stat["holm_p"] = prev
    return result


def compare(a, b, path=""):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), path
        for k in a:
            compare(a[k], b[k], path + "/" + k)
    elif isinstance(a, list):
        for i, (u, v) in enumerate(zip(a, b, strict=True)):
            compare(u, v, path + "/" + str(i))
    elif isinstance(a, float):
        assert np.isclose(a, b, atol=2e-5, rtol=1e-6), (path, a, b)
    else:
        assert a == b, (path, a, b)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("write", "check", "replay"))
    args = p.parse_args()
    torch.set_num_threads(1)
    if args.mode == "replay":
        for arm in "DE":
            compare(run.generate(arm), read(DATA / (arm + ".json")), arm)
    result = metrics()
    if args.mode == "write":
        ratio.save(DATA / "results.json", result)
    else:
        compare(result, read(DATA / "results.json"))
    print("Q40", args.mode, "OK")
