"""Q40 post-primary reversal checks. Archive request order and raw BGE-M3 bytes."""

import hashlib
import importlib
import json
from pathlib import Path
import sys

import numpy as np
import torch

import condition as c
from grounded import DATA, Grounded
import reciprocal as ratio

run = importlib.import_module("grounded-run")
score = importlib.import_module("grounded-score")
signed = score.signed
PAIRS = [
    (2, 7),
    (3, 11),
    (5, 16),
    (7, 19),
    (9, 20),
    (11, 25),
    (15, 16),
    (31, 32),
    (2, 3),
    (4, 5),
    (13, 17),
    (97, 101),
]
AMOUNTS = PAIRS + [(b, a) for a, b in PAIRS] + [(5, 5)]
NAMES = ["Alex", "Jordan"]


def roles():
    rows = []
    for line in (DATA / "REVERSAL.md").read_text().splitlines():
        if line.startswith("| ") and not line.startswith("| Candidate"):
            verb, query = map(str.strip, line.strip("|").split("|"))
            for x, y in (NAMES, NAMES[::-1]):
                rows.append((verb, query.replace("X", x).replace("Y", y)))
    assert len(rows) == 24
    return rows


def candidates(verb):
    return [f"{x} {verb} {y}." for x, y in (NAMES, NAMES[::-1])]


def sources():
    return (
        [
            f"The measured amounts for A and B are {a} and {b}, respectively."
            for a, b in AMOUNTS
        ]
        + [q for _, q in roles()]
        + [s for verb, _ in roles()[::2] for s in candidates(verb)]
    )


def generate(g):
    bank = ratio.load_bank(DATA, "challenge", sources())
    original = run.banks()[1]["q16"][7:]

    def both(v, a, b):
        return [run.measurement(g, v, "swap test", u, w) for u, w in ((a, b), (b, a))]

    amounts = [both(v, a, b) for v, (a, b) in zip(bank[:25], AMOUNTS, strict=True)]
    old = [
        both(v, r["a"], r["b"]) for v, r in zip(original, run.banks()[0], strict=True)
    ]
    paired = bank[25:49]
    role = []
    for i, (verb, q) in enumerate(roles()):
        s = g.scores(paired, candidates(verb), NAMES)
        role.append(
            dict(raw=s[i].tolist(), centered=((s[i] - s.mean(0)) * 24 / 23).tolist())
        )
    return dict(fresh=amounts, original=old, roles=role)


def returns(records):
    return list(
        dict.fromkeys(
            s
            for r in records.values()
            for k in ("fresh", "original")
            for pair in r[k]
            for s in pair
        )
    )


def summarize(pred, truth):
    n = len(truth) // 2
    ok = pred == truth
    return dict(
        sides=int(ok[: 2 * n].sum()),
        swaps=int(sum(ok[:n] & ok[n : 2 * n])),
        equality=bool(ok[-1]),
    )


def numbers(pairs, lines, lookup, f, ref):
    truth = np.sign([b - a for a, b in pairs])

    def check(pair, a, b):
        assert pair[0].startswith(f"A equals {a}. B equals {b}. ")
        assert pair[1].startswith(f"A equals {b}. B equals {a}. ")
        assert ratio.direction(pair[1]) == -ratio.direction(pair[0])
        return ratio.direction(pair[0])

    pred = np.array([check(t, a, b) for (a, b), t in zip(pairs, lines, strict=True)])
    result = dict(explicit=summarize(pred, truth))
    for key, fn in (("native", lambda a: a), ("powered", f.chart)):
        z = fn(np.stack([lookup[s] for pair in lines for s in pair]))
        u = fn(ref)
        raw, rev = signed.side_scores(z, u[:3], u[3:6]).reshape(-1, 2).T
        antisymmetric = (raw - rev) / 2
        result[key] = dict(
            raw=summarize(signed.signs(raw), truth),
            corrected=summarize(signed.signs(antisymmetric), truth),
            margins=raw.tolist(),
            counterfactual=rev.tolist(),
            corrected_margins=antisymmetric.tolist(),
        )
    return result


def role_summary(scores):
    gaps = np.diff(scores, axis=1).ravel()
    pred = np.where(np.abs(gaps) <= 1e-7, -1, (gaps > 0).astype(int))
    ok = pred == np.arange(24) % 2
    return dict(
        correct=int(ok.sum()),
        swaps=int(sum(ok[::2] & ok[1::2])),
        abstain=int(sum(pred < 0)),
        selection=pred.tolist(),
        gaps=gaps.tolist(),
    )


def measure(records):
    bank = ratio.load_bank(DATA, "challenge", sources())
    lookup = dict(
        zip(
            returns(records),
            ratio.load_bank(DATA, "counter", returns(records)),
            strict=True,
        )
    )
    f = c.Frame()
    cases, banks = run.banks()
    original = [(r["a"], r["b"]) for r in cases]
    sims = [
        bank[49 + 2 * (i // 2) : 51 + 2 * (i // 2)] @ q
        for i, q in enumerate(bank[25:49])
    ]
    result = dict(bge=role_summary(sims))
    for arm, r in records.items():
        result[arm] = {
            k: role_summary([v[k] for v in r["roles"]]) for k in ("raw", "centered")
        }
        for k, pairs in (("fresh", AMOUNTS), ("original", original)):
            result[arm][k] = numbers(pairs, r[k], lookup, f, banks["q16"][:7])
    return result


def receipt(name, texts):
    data = (DATA / (name + ".f32")).read_bytes()
    assert len(data) == 4096 * len(texts)
    ratio.save(
        DATA / (name + "-receipt.json"),
        dict(
            texts=texts,
            shape=[len(texts), 1024],
            model="@cf/baai/bge-m3",
            sha256=hashlib.sha256(data).hexdigest(),
        ),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    mode = sys.argv[1]
    if mode == "sources":
        ratio.save(Path(sys.argv[2]), sources())
    elif mode == "generate":
        receipt("challenge", sources())
        records = {a: generate(Grounded(a)) for a in "DE"}
        ratio.save(DATA / "reversal.json", records)
        ratio.save(Path(sys.argv[2]), returns(records))
    elif mode in ("write", "check", "replay"):
        records = run.read(DATA / "reversal.json")
        if mode == "write":
            receipt("counter", returns(records))
            ratio.save(DATA / "reversal-results.json", measure(records))
        else:
            if mode == "replay":
                for arm in "DE":
                    score.compare(generate(Grounded(arm)), records[arm])
            score.compare(measure(records), run.read(DATA / "reversal-results.json"))
            print("Q40 reversal", mode, "OK")
    else:
        raise SystemExit("choose sources, generate, write, check or replay")
