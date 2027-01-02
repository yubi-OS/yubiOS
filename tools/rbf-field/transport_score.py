"""Outcome join for frozen decisions. The only input to the final reader is the re-embedded text."""

from collections import Counter
from importlib import import_module
import re
import numpy as np
from transport_data import (
    ROOT,
    PANELS,
    data,
    r,
    inputs,
    load,
    hypotheses,
    records,
    prior,
    surfaces,
)
from transport_roles import read
from transport_free import choices, bank, measures
from transport import Field
from full_circle import readout
import condition as c


def interval(draw, a, b):
    return np.percentile((a.astype(float) - b)[draw].sum(1), [2.5, 97.5]).tolist()


def roles(panel, cache):
    qs, x, _, A, names = inputs(panel)
    rows = data.read(ROOT / (panel + "-decisions.json"))
    assert [a["hash"] for a in rows] == [data.digest(q.encode()) for q in qs]
    inverse = {
        s: (list(t), j) for t in hypotheses(names) for j, s in enumerate(surfaces(t))
    }
    assert len(inverse) == 4 * len(A)
    reader = r.Reader()
    decoded = {k: read(reader, v, names, A) for k, v in cache.items() if k in inverse}
    gold = records() if panel == "new" else prior.records()
    assert [z[0] for z in gold] == qs
    target = [list(z[1:4]) for z in gold]
    index = {(a, v, b, j): i for i, (_, a, v, b, j) in enumerate(gold)}
    mate = np.array([index[b, v, a, j] for _, a, v, b, j in gold])
    blocks = np.array([[i for i, t in enumerate(gold) if t[2] == v] for v in r.VERBS])
    draw = blocks[np.random.default_rng(4404).integers(12, size=(9999, 12))].reshape(
        -1, len(rows)
    )
    scores = {}
    hits = {}
    audit = []
    for i, row in enumerate(rows):
        audit.append(dict(query=qs[i], expected=target[i], returned={}, nearest={}))
    for k in rows[0]["text"]:
        wording = [row["text"][k] for row in rows]
        proposed = [inverse[t][0] if t else None for t in wording]
        key = k.removesuffix("Active") if k != "excludeActive" else "full"
        assert proposed == [row["proposals"][key] for row in rows]
        pooled = [decoded[s][0] if s else None for s in wording]
        near = [decoded[s][1] if s else None for s in wording]
        for i, item in enumerate(audit):
            item["returned"][k] = pooled[i]
            item["nearest"][k] = near[i]
        hit = lambda arr: np.array([a == b for a, b in zip(arr, target, strict=True)])
        d, h, l = map(hit, (proposed, pooled, near))
        joint = d & h
        hits[k] = joint
        scores[k] = dict(
            decoded=int(d.sum()),
            returned=int(h.sum()),
            preserved=int(joint.sum()),
            both=int((joint & joint[mate]).sum() // 2),
            lost=int(sum(d & ~h)),
            lucky=int(sum(~d & h)),
            nearest=int(sum(d & l)),
            abstain=wording.count(None),
            faithful=sum(p is not None and p == v for p, v in zip(proposed, pooled)),
            styles=[
                sum(s is not None and inverse[s][1] == j for s in wording)
                for j in range(4)
            ],
            byVerb=joint[blocks].sum(1).tolist(),
            names=sum(
                bool(p) and set(p[::2]) == set(t[::2]) for p, t in zip(proposed, target)
            ),
            action=sum(bool(p) and p[1] == t[1] for p, t in zip(proposed, target)),
        )
    for k, s in scores.items():
        s.update(
            fullWins=int(sum(hits["full"] & ~hits[k])),
            fullLosses=int(sum(hits[k] & ~hits["full"])),
            fullMinus=interval(draw, hits["full"], hits[k]),
        )
    if panel == "prior":
        old = data.read(prior.ROOT / "predictions.json")
        assert all(
            a["proposals"]["plain"] == b["pred"]["D-layer2"]
            and a["proposals"]["memory"] == b["pred"]["D-memory"]
            for a, b in zip(rows, old, strict=True)
        )
    data.save(ROOT / (panel + "-audit.json"), audit)
    pos = np.array([z["growth"] > 0 for z in rows])
    writes = np.array([z["writes"]["full"] for z in rows])
    targetScore = np.array([z["source"][-1] for z in rows])
    return dict(
        arms=scores,
        positive=int(pos.sum()),
        meanAbsoluteDeviation=np.mean(
            abs(writes - targetScore[:, None]), axis=0
        ).tolist(),
        changedByCap=sum(
            z["proposals"]["full"] != z["proposals"]["constant"] for z in rows
        ),
    )


def open_scores():
    x = bank()
    fs = c.Frame()
    field = Field(fs, prior="empirical")
    gen = choices()
    picks = data.read(ROOT / "open-decisions.json")
    inputs = {k: (t, np.stack([table[a] for a in t])) for k, (t, table) in gen.items()}
    for k, route in picks["routes"].items():
        inputs[k] = (
            [inputs[a][0][i] for i, a in enumerate(route)],
            np.stack([inputs[a][1][i] for i, a in enumerate(route)]),
        )
    texts, Y = inputs["selected"]
    assert texts == picks["selected"]
    table = load("echo", list(dict.fromkeys(texts)))
    inputs["echo"] = (texts, np.stack([table[t] for t in texts]))
    rows, _, refs, held = c.bank()
    true = np.array([fs.topics.index(rows[i]["family"]) for i in held])
    targets = [rows[i]["text"] for i in held]
    center = r.unit(fs.hot.T @ fs.x)
    orig = (x @ center.T).argmax(1)
    correct = orig == true
    p, s, b = measures(fs, field, x)
    tokens = lambda t: tuple(re.findall("[a-z0-9]+", t.lower()))
    training = {tokens(rows[i]["text"]) for i in refs}
    f1 = import_module("decoder-ablation").token_f1
    scores = {}
    hits = {}
    preserved = {}
    audit = []
    for i, q in enumerate(held):
        audit.append(
            dict(
                term=rows[q]["term"],
                expected=int(true[i]),
                source=int(orig[i]),
                returned={},
            )
        )
    for k, (texts, v) in inputs.items():
        pred = (v @ center.T).argmax(1)
        h = pred == true
        hits[k] = h
        preserved[k] = h & correct
        q, t, a = measures(fs, field, v)
        for i, z in enumerate(pred):
            audit[i]["returned"][k] = int(z)
        # Preserve historical reference order for the Q39 powered pattern vote.
        points = np.vstack([fs.x, x, v])
        ids = np.arange(len(fs.x))
        labs = np.array(fs.topics)[fs.labels]
        votes, keys, *_ = readout(
            fs.chart(points), ids, np.arange(len(x) * 2) + len(ids), labs
        )
        scores[k] = dict(
            centroid=int(sum(h)),
            preserved=int(sum(h & correct)),
            losses=int(sum(~h & correct)),
            repairs=int(sum(h & ~correct)),
            same=int(sum(pred == orig)),
            cosine=float(np.mean((x * v).sum(1))),
            f1=float(np.mean([f1(i, j) for i, j in zip(targets, texts)])),
            exact=sum(tokens(i) == tokens(j) for i, j in zip(targets, texts)),
            referenceCopies=sum(
                tokens(i) != tokens(j) and tokens(j) in training
                for i, j in zip(targets, texts)
            ),
            signedAgreement=float(np.mean(np.sign(s) == np.sign(t))),
            walshAgreement=float(np.mean(a == b)),
            occupancyTV=float(np.abs(p - q).sum(1).mean() / 2),
            q39Family=int(
                sum(
                    np.array(votes[len(x) :], dtype=object) == np.array(fs.topics)[true]
                )
            ),
            q39Pattern=sum(i == j for i, j in zip(keys[: len(x)], keys[len(x) :])),
        )
    draw = np.random.default_rng(4405).integers(len(x), size=(9999, len(x)))
    for k, t in scores.items():
        t["echoMinusPreserved"] = interval(draw, preserved["echo"], preserved[k])
        t["echoWins"] = int(sum(preserved["echo"] & ~preserved[k]))
        t["echoLosses"] = int(sum(~preserved["echo"] & preserved[k]))
    data.save(ROOT / "open-audit.json", dict(key=fs.topics, items=audit))
    oracle = np.logical_or.reduce([hits[a] for a in picks["arms"]])
    return dict(
        arms=scores,
        source=int(sum(correct)),
        routes=dict(Counter(picks["routes"]["selected"])),
        oracle=int(sum(oracle)),
        oraclePreserved=int(sum(oracle & correct)),
        minRepeatCos=float((Y * inputs["echo"][1]).sum(1).min()),
    )


if __name__ == "__main__":
    cache = load("readback")
    results = {panel: roles(panel, cache) for panel in PANELS}
    results["open"] = open_scores()
    data.save(ROOT / "results.json", results)
    for panel, values in results.items():
        print(panel, {k: v for k, v in values.items() if k != "arms"})
        for name, s in values["arms"].items():
            print(
                name,
                *[
                    s[k]
                    for k in (
                        [
                            "decoded",
                            "returned",
                            "preserved",
                            "both",
                            "nearest",
                            "fullMinus",
                        ]
                        if panel != "open"
                        else [
                            "centroid",
                            "preserved",
                            "cosine",
                            "f1",
                            "q39Family",
                            "echoMinusPreserved",
                        ]
                    )
                ]
            )
