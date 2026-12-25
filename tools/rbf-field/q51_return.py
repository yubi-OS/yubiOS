"""Independent re-embedding check on the union of actual primary positive deliveries."""

import sys
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q48_model import load
from q49_model import matrix
from q51_data import block
from q51_model import D, features, margin, slots


def prepare(root, block=block):
    rows = []
    groups = []
    for i, log in enumerate(load(root / "receipts.json")):
        texts, events, _, ids, *_ = block(i)
        sets = [
            {u for _, u, reply, _ in log["primary_" + arm] if reply == "yes"}
            for arm in ["base", "new"]
        ]
        for u in sorted(set.union(*sets)):
            a, v, b = events[ids[u]]
            message = f"Report — {b} was {v} by {a}."
            assert message == texts[242 + u]
            rows.append(message)
            groups.append([i, u, u in sets[0], u in sets[1]])
    assert len(rows) == len(set(rows))
    save(root / "rendered.json", groups)
    for j in range(0, len(rows), 240):
        save(root / f"retry{j}.json", rows[j : j + 240])
    return len(rows)


def check(root, split=None):
    groups = load(root / "rendered.json")
    model = load(D / "model.json")
    arms = ["base", model["receiver"]]
    means = np.load(root / "means.npy")
    vectors = []
    hashes = {}
    for j in range(0, len(groups), 240):
        f = f"retry{j}"
        hashes[f] = [digest(root / (f + ".json")), digest(root / (f + ".f32"))]
        vectors.append(matrix(root, f))
    x = np.vstack(vectors)
    assert x.shape == (len(groups), 1024)
    previous = -1
    correct = np.zeros((2, 2), int)
    changed = correct.copy()
    panels = np.zeros((2, 2, 2), int)
    flips = []
    cos = []
    exact = 0
    for j, (i, u, old, new) in enumerate(groups):
        if i != previous:
            z = matrix(root, i)
            k = z[:100].reshape(5, 20, -1)
            saved = load(root / f"{i}.blind")["read"]
            previous = i
        f = features(x[j : j + 1], k, means, True)
        cos.append(float(x[j] @ z[242 + u]))
        exact += int(np.array_equal(x[j], z[242 + u]))
        for a, arm in enumerate(arms):
            s = int(slots(f, margin(f, model["fit"][1], arm))[0])
            if split is not None and s != saved[arm][u]:
                flips.append([i, u, arm, saved[arm][u], s, old, new])
            for p, buy in enumerate([old, new]):
                correct[p, a] += int(buy and s == u)
                if split is not None:
                    panels[int(i >= split), p, a] += int(buy and s == u)
                changed[p, a] += int(buy and s != saved[arm][u])
    result = {
        "vectors": len(x),
        "unchangedNormalized": exact,
        "minCosine": min(cos),
        "medianCosine": float(np.median(cos)),
        "correct": correct.tolist(),
        "changedDecisions": changed.tolist(),
        "hashes": hashes,
        "rendered": digest(root / "rendered.json"),
    }
    if split is not None:
        result.update(panelCorrect=panels.tolist(), flips=flips)
    save(root / "retry.json", result)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    if sys.argv[2] == "prepare":
        print(prepare(root))
    else:
        check(root)
