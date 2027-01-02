"""Offline audit of the two native readers in all 1,024 coordinates.

Run python tools/rbf-field/powers_direct.py powrun work56/ssm-q56.
Reuse the frozen generator and the hashed batch loader. Rebuild the role head,
all swaps, Euclidean likelihoods and winner indices independently of the Gram
scores. Only open the answers and cube labels after generating both paths.
"""

import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
from nexus_projection import batches
from q55b_generate import Generator, parse

ARMS = ("q56", "matched")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def roles(f):
    return f["actor"], f["recipient"]


def decide(x, options, bank, head, paired):
    f = options[0]["frame"]
    a, b = roles(f)
    texts = [o["text"] for o in options]
    same = [j for j, o in enumerate(options) if roles(o["frame"]) == (a, b)]
    reverse = [j for j, o in enumerate(options) if roles(o["frame"]) == (b, a)]
    require(len(same) == 8 and len(reverse) == 1 and a != b, "event layout")

    def score(t):
        v = x - bank[t]
        return -0.5 * float(v @ v)

    front = max((texts[j] for j in same), key=score)
    back = texts[reverse[0]]
    h = x - head["mean"]
    v = h @ head["voice"] + head["offset"]
    names = head["people"].tolist()
    axes = head["axes"][0] + v * head["axes"][1]
    offset = 0.05 * float(h @ (axes[:, names.index(a)] - axes[:, names.index(b)]))
    if max(score(front), score(back)) >= -0.0005:
        offset = 0.0
    margins = {"q56": score(front) - score(back) + offset}
    if paired:
        swap = {a: b, b: a}
        forms = [o["text"] for o in options if o["frame"] == f]
        ratios = []
        for t in forms:
            other = re.sub(r"\b[A-Za-z]+\b", lambda m: swap.get(m[0], m[0]), t)
            require(parse(other) == dict(f, actor=b, recipient=a), "bad swap")
            ratios.append(np.exp(128 * score(t)) / np.exp(128 * score(other)))
        require(
            len(ratios) == 6 and parse(back) == dict(f, actor=b, recipient=a),
            "pair layout",
        )
        loggap = np.log(ratios) / 128
        margins.update(
            pair=loggap[0], matched=loggap.mean() + offset, pair_head=loggap[0] + offset
        )
    require(
        all(abs(m) > 1e-12 for m in margins.values()), "ties require explicit audit"
    )
    return {
        k: (front if m > 0 else back, float(m) if a < b else -float(m))
        for k, m in margins.items()
    }


def summarize(hits, groups):
    idx = {g: j for j, g in enumerate(sorted(set(groups)))}
    a, b = np.asarray(hits, dtype=int).T
    deltas = np.zeros(64, dtype=int)
    for key, diff in zip(groups, b - a, strict=True):
        deltas[idx[key]] += diff
    rng = np.random.default_rng(271228)
    draws = rng.choice(deltas, size=(10000, 64), replace=True)
    return {
        "baseline": int(a.sum()),
        "correct": int(b.sum()),
        "repairs": int((b > a).sum()),
        "harms": int((a > b).sum()),
        "interval": np.percentile(draws.sum(1) / 512, [2.5, 97.5]).tolist(),
    }


def verify(root, weights):
    def load(tag):
        return json.loads((root / (tag + ".json")).read_text())

    lists, rank = load("lists"), load("rank")
    source = batches(root, lists["source"])
    bank = batches(root, rank["feedback"] | rank["mirrors"])
    archive = weights / "direction.npz"
    require(
        hashlib.sha256(archive.read_bytes()).hexdigest() == lists["weights"],
        "parameters",
    )
    with np.load(archive, allow_pickle=False) as data:
        head = dict(data)
    generator = Generator(weights)
    proposed = load("proposals")
    decisions = {}
    for text, x in source.items():
        key = hashlib.sha256(text.encode()).hexdigest()
        opts = generator.propose(x)["options"]
        require(opts == proposed[key]["options"], "regenerated options")
        decisions[key] = decide(x, opts, bank, head, True)
    bank.update(batches(root, load("delivery-lock")["keys"]))
    returned = {}
    for t in {q[k][0] for q in decisions.values() for k in ARMS}:
        x = bank[t]
        opts = generator.propose(x)["options"]
        returned[t] = decide(x, opts, bank, head, False)["q56"]

    selected, received, results = load("selected"), load("received"), load("results")
    require(
        len(source) == len(selected) == 512 and set(returned) == set(received),
        "coverage",
    )
    for t, (out, gap) in returned.items():
        require(
            out == received[t]["text"] and abs(abs(gap) - received[t]["gap"]) < 1e-11,
            "return",
        )
    groups, errors = [], []
    hits = {"role": [], "fact": []}
    for row, s in zip(load("panel"), load("signals"), strict=True):
        key = hashlib.sha256(row["text"].encode()).hexdigest()
        q = decisions[key]
        require(selected[key] == {k: q[k][0] for k in ARMS}, "assignment")
        require(row["id"] == s["id"], "signal order")
        groups.append(row["group"])
        frames = [parse(q[k][0]) for k in ARMS]
        hits["role"].append([roles(f) == roles(row["gold"]) for f in frames])
        hits["fact"].append([f == row["gold"] for f in frames])
        for k in ("q56", "matched", "pair", "returned"):
            signed = returned[q["q56"][0]][1] if k == "returned" else q[k][1]
            errors.append(abs(signed - s["signals"][k]))
    require(
        max(errors) < 1e-11 and len(groups) == 512 and len(set(groups)) == 64,
        "signed margins",
    )
    summary = {name: summarize(hit, groups) for name, hit in hits.items()}
    for metric, report in summary.items():
        require(
            report["baseline"] == results["arms"]["q56"][metric]["correct"], "baseline"
        )
        for name, val in report.items():
            if name != "baseline":
                require(
                    val == results["arms"]["matched"][metric][name], "paired result"
                )
    return {
        "sources": len(source),
        "unique_returns": len(returned),
        "literal_swaps": 6 * len(source),
        "max_signed_error": max(errors),
        "matched_vs_pair_head_changes": sum(
            q["matched"][0] != q["pair_head"][0] for q in decisions.values()
        ),
        **summary,
    }


if __name__ == "__main__":
    folder, directory = map(Path, sys.argv[1:])
    (folder / "direct.json").write_text(
        json.dumps(verify(folder, directory), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )
