"""Q49 post-join audit. Requires a frozen manifest of both inputs and decisions."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q48_model import READERS, load, reference
from q49_data import TEST, D, bridge, digest, save
from q49_freeze import material
from q49_geometry import audit, axis
from q49_model import EPS, read, test_inputs
from q49_paid import pay, summarize
from q49_verify import verify

OUTCOMES = ["both", "collapse", "swap", "wrongEvent", "reject", "tie"]


def classify(p):
    # Local labels for each of five visible events. Both directions called separately.
    a = p.reshape(5, 2, -1)
    y = np.arange(10).reshape(5, 2, 1)
    correct = a == y
    kind = np.where(correct.all(1), 0, np.where(a[:, 0] == a[:, 1], 1, 2))
    kind[(a // 2 != y // 2).any(1)] = 3
    kind[(a == -2).any(1)] = 4
    kind[(a == -1).any(1)] = 5
    return kind, correct


def rate(d, draws):
    return [d.mean(), *np.quantile(d[draws].mean(1), [0.0125, 0.9875])]


def summarize_pairs(groups, draws):
    result = {}
    for name, p in groups.items():
        codes = np.stack([classify(v)[0] for v in p])
        correct = np.stack([classify(v)[1] for v in p])
        both = (codes == 0).mean((1, 2))
        record = {
            "hits": correct.sum(),
            "trials": correct.size,
            "pairs": codes.size,
            "eventHits": (
                np.array(p).reshape(len(p), 10, -1) // 2 == np.arange(10)[None, :, None] // 2
            ).sum(),
            "outcomes": dict(zip(OUTCOMES, np.bincount(codes.ravel(), minlength=6))),
            "paired": rate(both, draws),
            "byBlock": (codes == 0).sum((1, 2)),
        }
        if correct.shape[-1] == 8:
            record["cells"] = correct.reshape(-1, 4).sum(0)
        result[name] = record
    candidate = np.stack([classify(v)[0] for v in groups["full"]])
    for name, p in groups.items():
        codes = np.stack([classify(v)[0] for v in p])
        a, b = (candidate == 0).astype(int), (codes == 0).astype(int)
        result[name]["fullMinus"] = rate((a - b).mean((1, 2)), draws)
        result[name]["toFull"] = np.bincount((codes * 6 + candidate).ravel(), minlength=36).reshape(
            6, 6
        )
    return result


def prose(root):
    records = load(D / "manifest.json")["ewt"]
    votes = load(root / "prose_votes.json")
    groups = defaultdict(list)
    for (doc, sid, last), v in zip(records, votes, strict=True):
        groups[doc].append((last, v))
    rng = np.random.default_rng(4909)
    draw = rng.integers(len(groups), size=(20000, len(groups)))
    result = {"documents": len(groups), "n": len(votes)}
    for name in ("nearest", "scalar", "full"):
        values = []
        for items in groups.values():
            values.append(
                [sum(row[name] == 0 and last == bit for last, row in items) for bit in (0, 1)]
                + [sum(last == bit for last, row in items) for bit in (0, 1)]
            )
        samples = np.array(values)[draw].sum(1)
        ratios = samples[:, :2].sum(1) / samples[:, 2:].sum(1)
        result[name] = {
            "hitsAndTotals": np.sum(values, 0),
            "ci": np.quantile(ratios, [0.0125, 0.9875]),
        }
    return result


def matched(votes):
    _, bank, decisions, cases = bridge()
    target = np.array([bank.index(tuple(c["expected"])) for c in cases])
    valid = np.array([d["proposals"]["full"] == c["expected"] for d, c in zip(decisions, cases)])
    out = {"learnedOrdered": valid.sum(), "n": len(target)}
    for name in ("nearest", "full", "scalar"):
        v = votes["bridge_" + name].reshape(-1, 2)
        learned = (v[:, 0] == target) & valid
        fixed = v[:, 1] == target
        out[name] = {
            "learned": learned.sum(),
            "fixed": fixed.sum(),
            "repaired": (fixed & ~learned).sum(),
            "lost": (learned & ~fixed).sum(),
        }
    return out


def audit_all(root, out):
    lock = load(out / "lock.json")
    assert material(root) == lock["inputs"] and digest(root / "maps.npz") == lock["maps"]
    for k, h in lock["frozen"].items():
        assert digest(root / k) == h
    parity = verify(root)
    print("CPU check", parity, flush=True)
    A = dict(np.load(root / "maps.npz"))
    votes = dict(np.load(root / "votes.npz"))
    simple = lock["fit"]["simple"]
    groups = {k: defaultdict(list) for k in ["main", "transfer", "returns"]}
    panels = {"main": [], "transfer": []}
    gate = Counter()
    diagnostics = defaultdict(list)
    norms = {}
    for name in lock["inputs"]:
        vectors = np.fromfile(root / f"{name}.f32", "<f4").reshape(-1, 1024)
        lengths = np.linalg.norm(vectors.astype(float), axis=1)
        norms[name] = {
            "rows": len(vectors),
            "unique": len(np.unique(vectors, axis=0)),
            "min": lengths.min(),
            "max": lengths.max(),
        }

    transport = defaultdict(list)
    returned = []
    for i in TEST:
        x, b, m, k, _spare, ids = test_inputs(root, i)
        ids = ids.astype(int)
        for tag, name, z in [("a", "main", x), ("b", "transfer", b), ("m", "returns", m)]:
            pre = f"{i}{tag}_"
            idx = ids if tag == "m" else (ids[:, None] * 8 + np.arange(8)).ravel()
            g = groups[name]
            for key, v in votes.items():
                if key.startswith(pre) and v.dtype == np.dtype("int16"):
                    g[key[len(pre) :]].append(v[idx])
            # The candidate policy uses this margin factor as a ranking heuristic.
            # Measure its reliability after the join, never feed it back.
            score = votes[pre + "margin_full"][idx]
            target = np.repeat(np.arange(10), len(idx) // 10)
            assert np.array_equal(g["full"][-1] // 2, target // 2)
            two = score.reshape(5, 2, -1)
            delta = two[:, 0] - two[:, 1]
            diagnostics[name].append(
                {
                    "pairedOracle": (delta > EPS).sum(),
                    "pairedTies": (abs(delta) <= EPS).sum(),
                    "correct": (g["full"][-1] == target),
                    "factor": (1 + np.tanh(abs(score))) / 2,
                }
            )
            if tag == "m":
                returned.append((m[idx], k))
                continue
            panels[name].append((z[idx].reshape(5, 2, 8, 1024), k))
            gate[name + "Grammar"] += int((votes[pre + "grammar"][idx].argmax(1) == idx % 4).sum())
            gate[name + "AnchorZero"] += int(
                (
                    np.linalg.norm(
                        k.reshape(5, 2, 2, -1).mean(2)[:, 0] - k.reshape(5, 2, 2, -1).mean(2)[:, 1],
                        axis=1,
                    )
                    < EPS
                ).sum()
            )
            # Privileged labels here are audit controls only.
            r = (z[idx] @ k.reshape(-1, 1024).T).reshape(len(idx), 10, 2)
            oracle = read(z[idx], k, r, A, np.eye(4)[idx % 4])[0]["full"]
            g["knownGrammar"].append(oracle)
            admit = votes[pre + "admit"]
            g["withGate"].append(np.where(admit[idx], g["full"][-1], -2))
            if tag == "a":
                gate["visible"] += int(admit[idx].sum())
                gate["missing"] += int(admit[:96].sum() - admit[idx].sum())
                gate["nonassertions"] += int(admit[96:].sum())
                gate["replacement"] += sum(
                    int(votes[f"{i}deleted{j}"][idx[j * 16 : (j + 1) * 16]].sum()) for j in range(5)
                )
            # Distinguish bias removal from erasing the role margin.
            right = (g["nearest"][-1].reshape(5, 2, 8) // 2 == np.arange(5)[:, None, None]).all(1)
            row = {}
            for arm in ("noBias", "full"):
                p, q = votes[pre + "margin_" + arm][idx].reshape(5, 2, 8).transpose(1, 0, 2)
                role, bias = (p - q) / 2, abs(p + q) / 2
                actual = classify(g[arm][-1])[0] == 0
                assert np.array_equal(actual, right & (role - bias > EPS))
                row[arm] = [
                    role[right].sum(),
                    bias[right].sum(),
                    (role - bias)[right].sum(),
                    right.sum(),
                ]
            transport[name].append(row)
    draws = np.random.default_rng(4908).integers(len(TEST), size=(20000, len(TEST)))
    pairs = {name: summarize_pairs(calls, draws) for name, calls in groups.items()}
    # Conditional on bank and event, direction is balanced. Merged symbols leave one bit.
    info = {}
    for a in ("nearest", "full", "scalar"):
        p = np.array(groups["returns"][a]).reshape(-1, 2)
        info[a] = float((p[:, 0] == p[:, 1]).mean())
    source = pay(root, votes)
    paid = summarize(source, draws)
    bridge_return = np.stack([m for m, k in returned]).reshape(-1, 2, 1024)
    anchors = np.stack([k for m, k in returned]).reshape(-1, 2, 2, 1024).mean(2)
    geometry = audit(root, reference(root), A, panels)
    geometry["return"] = axis(
        bridge_return[:, 0] - bridge_return[:, 1], anchors[:, 0] - anchors[:, 1]
    )
    gains = [pairs["main"][n]["fullMinus"] for n in READERS]
    gates = {
        "receiver": all(d >= 0.05 and lo > 0 for d, lo, _ in gains)
        and (pairs["main"]["full"]["cells"] >= pairs["main"]["nearest"]["cells"]).all(),
        "transfer": pairs["transfer"][simple]["fullMinus"][1] > 0,
        "delivery": all(
            paid[n]["gainPer100"][0] >= 5 and paid[n]["gainPer100"][1] > 0
            for n in ("value", "gap", "uniform")
        ),
        "safety": all(a["unsafe"] == 0 and a["unsafeBlockUpper95"] <= 0.1 for a in paid.values()),
    }
    calibration = {}
    for panel, rows in diagnostics.items():
        score = np.concatenate([row["factor"] for row in rows])
        ok = np.concatenate([row["correct"] for row in rows])
        bins = np.array_split(np.argsort(score, kind="stable"), 4)
        calibration[panel] = {
            "pairedOracle": sum(r["pairedOracle"] for r in rows),
            "pairedTies": sum(r["pairedTies"] for r in rows),
            "quartiles": [
                {"n": len(i), "hits": ok[i].sum(), "meanFactor": score[i].mean()} for i in bins
            ],
        }
    result = {
        "norms": norms,
        "diagnostics": calibration,
        "readers": pairs,
        "admitted": gate,
        "bias": transport,
        "paid": paid,
        "entropy": info,
        "prose": prose(root),
        "bridge": matched(votes),
        "parity": parity,
        "gates": gates,
        "receipts": digest(root / "receipts.json"),
    }
    return {"results": result, "geometry": geometry, "paidBlocks": source}


def native(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.generic):
        return o.item()
    raise TypeError(type(o))


if __name__ == "__main__":
    root, out = map(Path, sys.argv[1:3])
    for key, obj in audit_all(root, out).items():
        path = out / (key + ".json")
        obj = json.loads(json.dumps(obj, default=native, allow_nan=False))
        if "--write" in sys.argv:
            save(path, obj)
        else:
            assert obj == load(path), key
        print(key, digest(path))
