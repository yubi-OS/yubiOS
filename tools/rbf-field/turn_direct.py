"""Independent archived-vector replay. Run only after both paths are sealed.

    python tools/rbf-field/turn_direct.py turnrun work56/ssm-q56

Reuse the frozen generator, parser and verified batch loader. Recompute
distances, literal name swaps, Q56 voice and projection in all coordinates.
Neither the Gram calculations nor any precomputed scores enter decisions.
"""

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from nexus_projection import batches
from q55b_generate import Generator, parse

ARMS = ("q56", "matched", "projected")
EPS = 1e-12


def require(ok, message):
    if not ok:
        raise ValueError(message)


def roles(f):
    return (f["actor"], f["recipient"]) if f else None


def project(x, mean):
    """Remove the component on the unit center axis. None triggers fallback."""
    length = np.linalg.norm(mean)
    if length**2 <= EPS:
        return None
    normal = mean / length
    return x - normal * (normal @ x)


def decide(x, group, bank, head, receiver=False):
    opts = group["options"]
    names = [o["text"] for o in opts]

    def score(name):
        d = x - bank[name]
        return -0.5 * float(d @ d)

    raw = np.array([score(name) for name in names])
    if group["route"] != "event":
        return dict.fromkeys(ARMS, names[raw.argmax()]), None, "non_event"
    f = opts[0]["frame"]
    a, b = roles(f)
    sides = np.array(
        [
            1
            if roles(o["frame"]) == (a, b)
            else -1
            if roles(o["frame"]) == (b, a)
            else 0
            for o in opts
        ]
    )
    require(
        a != b and len(opts) == 9 and sum(sides == 1) == 8 and sum(sides == -1) == 1,
        "unexpected candidates",
    )
    people = head["people"].tolist()
    centered = x - head["mean"]
    voice = centered @ head["voice"] + head["offset"]
    axes = head["axes"][0] + voice * head["axes"][1]
    axis = axes[:, people.index(a)] - axes[:, people.index(b)]
    anchor = raw.max() >= -0.0005
    base = 0.0 if anchor else 0.025 * float(axis @ centered)
    frozen = raw + base * sides
    gap = float(abs(frozen[sides > 0].max() - frozen[sides < 0].max()))
    choices = dict.fromkeys(ARMS, names[frozen.argmax()])
    if receiver:
        return choices, gap, "receiver"

    lookup = {a: b, b: a}
    pairs = []
    for o in opts:
        if o["frame"] == f:
            t = o["text"]
            u = re.sub(r"\b[A-Za-z]+\b", lambda m: lookup.get(m[0], m[0]), t)
            require(parse(u) == dict(f, actor=b, recipient=a), "bad reversal")
            pairs.append((t, u))
    require(len(pairs) == 6 and pairs[0][1] == names[(sides < 0).argmax()], "bad pairs")
    log_ratios = [
        np.log(np.exp(128 * score(t)) / np.exp(128 * score(u))) for t, u in pairs
    ]
    matched = float(np.mean(log_ratios) / 128 + 2 * base)
    if abs(matched) > EPS:
        choices["matched"] = names[np.where(sides * matched > 0, raw, -np.inf).argmax()]
    if anchor:
        return choices, gap, "anchor"
    z = project(x, np.mean([bank[t] for pair in pairs for t in pair], axis=0))
    if z is None:
        return choices, gap, "degenerate"
    projected = raw + 0.025 * float(axis @ z) * sides
    if abs(projected[sides > 0].max() - projected[sides < 0].max()) <= EPS:
        return choices, gap, "tie"
    choices["projected"] = names[projected.argmax()]
    return choices, gap, "projected"


def compare(a, b, draws):
    """a and b are block-ordered baseline and projected hit indicators."""
    delta = b.astype(int) - a.astype(int)
    blocks = delta.reshape(64, 8).sum(1)
    sample = blocks[draws].sum((1, 2)) / 512
    return {
        "baseline": int(a.sum()),
        "correct": int(b.sum()),
        "repairs": int((delta == 1).sum()),
        "harms": int((delta == -1).sum()),
        "delta": float(delta.mean()),
        "interval": np.percentile(sample, [2.5, 97.5]).tolist(),
        "partition_delta": (blocks.reshape(2, 32).sum(1) / 256).tolist(),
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
        "checkpoint",
    )
    with np.load(archive, allow_pickle=False) as data:
        head = dict(data)
    gen = Generator(weights)
    proposed = load("proposals")
    choices, status = {}, Counter()
    for text, x in source.items():
        key = hashlib.sha256(text.encode()).hexdigest()
        group = gen.propose(x)
        require(group["options"] == proposed[key]["options"], "proposal mismatch")
        choices[key], _, mode = decide(x, group, bank, head)
        status[mode] += 1
    bank.update(batches(root, load("delivery-lock")["keys"]))
    returns = {}
    for t in sorted({s for q in choices.values() for s in q.values()}):
        x = bank[t]
        r, gap, _ = decide(x, gen.propose(x), bank, head, receiver=True)
        returns[t] = (r["q56"], gap)

    require(len(choices) == 512 and load("selected") == choices, "selected mismatch")
    received = load("received")
    require(set(received) == set(returns), "return coverage")
    errors = []
    for t, (caption, gap) in returns.items():
        require(received[t]["text"] == caption, "returned text")
        other = received[t]["gap"]
        if gap is None or other is None:
            require(gap == other, "unsupported receiver")
        else:
            errors.append(abs(gap - other))
    require(max(errors, default=0) < 1e-11, "return margin")

    panel = load("panel")
    keys = [hashlib.sha256(r["text"].encode()).hexdigest() for r in panel]
    require(len(keys) == 512 and set(keys) == set(choices), "incomplete scoring")
    groups = np.array([r["group"] for r in panel]).reshape(64, 8)
    require(
        len(set(groups[:, 0])) == 64 and np.all(groups == groups[:, :1]), "block order"
    )
    draws = np.random.default_rng(271230).integers(32, size=(20000, 2, 32)) + np.array(
        [[0], [32]]
    )
    summary = {}
    for arm in ARMS:
        frames = [parse(choices[k][arm]) for k in keys]
        after = [parse(returns[choices[k][arm]][0]) for k in keys]
        gold = [r["gold"] for r in panel]
        roles_ok = np.array(
            [roles(f) == roles(g) for f, g in zip(frames, gold, strict=True)]
        )
        facts_ok = np.array([f == g for f, g in zip(frames, gold, strict=True)])
        summary[arm] = {
            "role": int(roles_ok.sum()),
            "fact": int(facts_ok.sum()),
            "complete_swaps": int(facts_ok.reshape(64, 2, 4).all(1).sum()),
            "complete_cubes": int(facts_ok.reshape(64, 8).all(1).sum()),
            "returned_facts": sum(f == g for f, g in zip(after, gold, strict=True)),
            "same_frame": sum(
                f is not None and f == g for f, g in zip(after, frames, strict=True)
            ),
        }
        summary[arm]["hits"] = {"role": roles_ok, "fact": facts_ok}
    hits = {k: v.pop("hits") for k, v in summary.items()}
    contrasts = {
        k: {m: compare(hits[k][m], hits["projected"][m], draws) for m in hits[k]}
        for k in ARMS[:2]
    }
    return {
        "sources": len(source),
        "unique_returns": len(returns),
        "max_receiver_error": max(errors, default=0.0),
        "status": dict(status),
        "arms": summary,
        "projected_vs": contrasts,
        "passed": all(
            c["interval"][0] > 0 and min(c["partition_delta"]) >= 0
            for arm in contrasts.values()
            for c in arm.values()
        ),
    }


if __name__ == "__main__":
    folder, directory = map(Path, sys.argv[1:])
    report = verify(folder, directory)
    (folder / "direct.json").write_text(
        json.dumps(report, allow_nan=False, sort_keys=True, indent=2) + "\n"
    )
