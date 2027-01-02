"""Separate class, vocabulary and hierarchy controls. No Q51 labels or calibration."""

import hashlib
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from integration_data import chart, kernel, unit
from ontology_open import deregister, open_set
from q48_data import digest, save
from q48_model import load
from q49_model import matrix
from q51_model import D


def offsets(mu):
    k = unit(mu)
    r = np.linalg.norm(mu, axis=1)
    b = (r[:, None] - r[None, :]) * (1 - k @ k.T) / 2
    return b, b.mean(1)


def classify(x, labels):
    groups, state = np.array(labels).T
    ref = np.isin(state, ["ref", "reference"])
    test = np.isin(state, ["field", "test"])
    names, y = np.unique(groups, return_inverse=True)
    assert set(groups[test]) == set(groups[ref])
    mu = np.stack([x[ref & (y == i)].mean(0) for i in range(len(names))])
    k = unit(mu)
    b, phi = offsets(mu)
    score = x[test] @ k.T
    truth = y[test]
    raw = score.argmax(1)
    out = {
        "reference": int(ref.sum()),
        "test": int(test.sum()),
        "classes": names.tolist(),
    }
    for arm, shift in [
        ("native", np.zeros(len(names))),
        ("length", phi),
        ("center", k @ x[ref].mean(0)),
    ]:
        v = score - shift
        pred = v.argmax(1)
        pairs = []
        for i, j in combinations(range(len(names)), 2):
            assert abs((mu[i] + mu[j]) @ (k[i] - k[j]) / 2 - b[i, j]) < 1e-12
            m = v[:, i] - v[:, j]
            pairs.append((m[truth == i].mean() + m[truth == j].mean()) / 2)
        hit = pred == truth
        out[arm] = {
            "hits": int(hit.sum()),
            "repair": int((hit & (raw != truth)).sum()),
            "damage": int((~hit & (raw == truth)).sum()),
            "macro": float(
                np.mean([hit[truth == i].mean() for i in range(len(names))])
            ),
            "confusion": np.bincount(
                truth * len(names) + pred, minlength=len(names) ** 2
            )
            .reshape(len(names), -1)
            .tolist(),
            "rmse": float(np.mean(np.square(pairs)) ** 0.5),
        }
    return out


def registry(x, o):
    v = np.array(o["vocab"])
    y = np.array(o["concept"])
    ref = np.flatnonzero(np.array(o["split"]) == "reference")
    a = deregister(x, v, ref)
    out = {}
    for arm, z in [
        ("native", x),
        ("lens", chart(x, ref)),
        ("center", a),
        ("centerLens", chart(a, ref)),
    ]:
        hits = []
        test = np.setdiff1d(np.arange(len(x)), ref)
        for i in test:
            if not y[i]:
                continue
            choices = ref[(v[ref] != v[i]) & np.array([bool(t) for t in y[ref]])]
            if y[i] in y[choices]:
                hits.append(y[choices[(z[choices] @ z[i]).argmax()]] == y[i])
        out[arm] = {
            "concept": int(sum(hits)),
            "n": len(hits),
            "field": len(test),
            "vocabulary": int(
                (v[ref[(z[test] @ z[ref].T).argmax(1)]] == v[test]).sum()
            ),
        }
    return out


def measure(root):
    groups = load(root / "groups.json")
    banks = load(D.parent / "integration/banks.json")
    out = {name: classify(matrix(root, name), items) for name, items in groups.items()}
    onto = load(root / "onto.json")
    assert (
        onto["provenance"]["content_sha256"]
        == "f23a1debb1e974a27751b0a24aaffe2050acabe54069f1285ec01e5efe16ffd6"
    )
    for name in ["onto", "word"]:
        text = load(root / (name + "-rows.json"))
        assert (
            hashlib.sha256(json.dumps(text, separators=(",", ":")).encode()).hexdigest()
            == banks[name]["textSha256"]
        )
        h = digest(root / (name + "-rows.f32"))
        out[name] = {"sha256": h, "exactVectorMatch": h == banks[name]["sha256"]}
    assert onto["texts"] == load(root / "onto-rows.json")
    out["onto"]["current"] = registry(matrix(root, "onto-rows"), onto)
    out["onto"]["original"] = load(D.parent / "integration/register.json")
    old = load(D.parent / "integration/word.json")
    ids = old["references"] + old["queries"]
    train = np.arange(len(old["references"]))
    x = matrix(root, "word-rows")
    graph = load(root / "word-graph.json")
    out["word"]["original"] = old["score"]
    out["word"]["current"] = open_set(
        kernel(x, train[len(train) // 4 :]),
        train,
        np.arange(len(train), len(ids)),
        ids,
        graph,
    )
    out["hashes"] = {
        k: digest(root / k)
        for k in ["groups.json", "word-graph.json", "onto.json"]
        + [s + ".f32" for s in groups]
    }
    return json.loads(json.dumps(out, default=lambda a: a.tolist()))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "ontology.json", measure(root))
