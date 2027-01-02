"""Post-hoc syntax stress test on the two Q52 rosters. Keep fits and banks fixed."""

import sys
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q48_model import load
from q52_data import SPLIT, N, block
from q52_freeze import raw
from q52_model import D, Reader, compare, unit

TAGS = ["met_and", "spoke_and", "met_then", "spoke_then"]
BATCH = 6


def variants(i):
    _, pools, events, _states, _ids, q = block(i)
    rows = [j for j in pools["former"] if q[j][1] >= 0]
    assert len(rows) == 12
    texts = []
    for tag in TAGS:
        verb, join = tag.split("_")
        for j in rows:
            _, t, _, voice, last = q[j]
            a, v, b = events[t]
            l, r = (b, a) if last else (a, b)
            agent, patient = (
                ("the latter", "the former") if last else ("the former", "the latter")
            )
            action = (
                f"{patient} was {v} by {agent}" if voice else f"{agent} {v} {patient}"
            )
            link = ", and " if join == "and" else ". Then "
            texts.append(f"Earlier that day, {l} and {r} {verb}{link}{action}.")
    assert len(set(texts)) == 48
    return texts, rows


def generate(root):
    hashes = {}
    prior = {s for i in range(N) for s in block(i)[0]}
    for i in range(0, N, BATCH):
        path = root / f"syntax{i}.json"
        texts = [s for j in range(i, i + BATCH) for s in variants(j)[0]]
        assert not prior.intersection(texts) and len(set(texts)) == 48 * BATCH
        prior.update(texts)
        save(path, texts)
        hashes[i] = digest(path)
    save(
        root / "bridge-plan.json",
        {
            "purpose": "Post-hoc paired sensitivity only on existing names and predicates. Earlier that day + met/spoke x comma-and/sentence-Then. Same actors, voice, roster, support and keys. Score all 6 eligible per family; recompute no purchases. Compare verb effect at fixed link and link effect at fixed verb on raw orientation, paired family percentile intervals within panel. No retuning.",
            "reader": digest(root / "reader.npz"),
            "tags": TAGS,
            "inputs": hashes,
        },
    )


def run(root):
    plan = load(D / "bridge-plan.json")
    assert digest(root / "reader.npz") == plan["reader"]
    w = Reader(root / "reader.npz").w
    seals = load(D / "blind.json")["blocks"]
    hashes = {}
    predictions = []
    for i in range(0, N, BATCH):
        path = root / f"syntax{i}.json"
        assert digest(path) == plan["inputs"][str(i)]
        assert load(path) == [s for j in range(i, i + BATCH) for s in variants(j)[0]]
        f = path.with_suffix(".f32")
        hashes[i] = digest(f)
        for j, x in enumerate(np.fromfile(f, "<f4").reshape(BATCH, 48, 1024), i):
            assert digest(root / f"pair{j - j % 2}.f32") == seals[str(j)][0]
            bank = unit(raw(root, j)[:100].reshape(5, 20, 1024))
            sl, _, _, _, switch, g, _ = compare(unit(x), bank, w)
            predictions.append(
                {
                    k: a.reshape(4, 12).tolist()
                    for k, a in {
                        "nearest": sl["nearest"],
                        "residual": sl["residual"],
                        "selector": sl["selector"],
                        "switch": switch,
                        "grammar": (g >= 0.45),
                    }.items()
                }
            )
    save(root / "bridge-rows.json", predictions)
    report = {"inputs": hashes, "rows": digest(root / "bridge-rows.json"), "tags": TAGS}
    for panel, start in [("primary", 0), ("replication", SPLIT)]:
        tally = []
        for i in range(start, start + SPLIT):
            _, _, _, states, ids, q = block(i)
            target = np.array(
                [
                    ids.index(t) if states[t // 2] == "yes" else -1
                    for j in variants(i)[1]
                    for t in [q[j][1]]
                ]
            )
            use = target >= 0
            assert use.sum() == 6
            tally.append(
                {
                    k: (
                        (np.array(a)[:, use] == target[use])
                        if k not in ("switch", "grammar")
                        else np.array(a)[:, use]
                    ).sum(1)
                    for k, a in predictions[i].items()
                }
            )
        data = {k: np.array([row[k] for row in tally]) for k in tally[0]}
        counts = np.random.default_rng(520053).multinomial(
            SPLIT, np.ones(SPLIT) / SPLIT, size=50000
        )
        effects = {}
        for k in ["nearest", "residual", "selector"]:
            effects[k] = {}
            for a, b in [(1, 0), (3, 2), (2, 0), (3, 1)]:
                d = data[k][:, a] - data[k][:, b]
                effects[k][TAGS[a] + "-minus-" + TAGS[b]] = [
                    int(d.sum()),
                    *np.quantile(counts @ d, [0.025, 0.975]).tolist(),
                ]
        report[panel] = {
            "eligible": 6 * SPLIT,
            "counts": {k: a.sum(0).tolist() for k, a in data.items()},
            "deltaAnd95": effects,
        }
    save(root / "bridge.json", report)


if __name__ == "__main__":
    (generate if "--prepare" in sys.argv else run)(Path(sys.argv[1]))
