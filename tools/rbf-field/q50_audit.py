"""Outcome join for Q50. Verify the pre-join record and independent tensor run first."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q49_audit import classify, native, rate, summarize_pairs
from q49_data import bridge
from q50_data import block
from q50_freeze import MODEL, D, N, inputs, load, reference, vote
from q50_geometry import scan
from q50_paid import pay, summarize
from q50_verify import verify
from q50_voice import measure


def pair_report(g, draws):
    g["full"] = g[MODEL["candidate"]]
    summary = summarize_pairs(g, draws)

    def hits(seq):
        return np.array([classify(v)[1].mean() for v in seq])

    baseline = hits(g["full"])
    for name, z in g.items():
        h = hits(z)
        summary[name].update(
            accuracy=rate(h, draws),
            hitDelta=rate(baseline - h, draws),
            blockHits=np.rint(h * len(z[0])).astype(int),
        )
    del summary["full"]
    return summary


def prose(root):
    docs = defaultdict(list)
    votes = load(root / "prose_votes.json")
    for (doc, _, last), row in zip(load(D / "manifest.json")["ewt"], votes, strict=True):
        docs[doc].append(row)
    counts = np.array([len(v) for v in docs.values()])
    draws = np.random.default_rng(5020).integers(len(docs), size=(20000, len(docs)))
    out = {}
    for key in votes[0]:
        h = np.array([sum(row[key] == 0 for row in group) for group in docs.values()])
        out[key] = [h.sum(), *np.quantile(h[draws].sum(1) / counts[draws].sum(1), [0.0125, 0.9875])]
    return {
        "n": len(votes),
        "docs": len(docs),
        "actorLast": sum(r[2] for r in load(D / "manifest.json")["ewt"]),
        "scores": out,
    }


def matched(v):
    _, bank, decisions, cases = bridge()
    target = np.array([bank.index(tuple(c["expected"])) for c in cases])
    valid = np.array(
        [d["proposals"]["full"] == c["expected"] for d, c in zip(decisions, cases, strict=True)]
    )
    out = {"ordered": valid.sum(), "n": len(target)}
    for key, p in v.items():
        if key.startswith("bridge_"):
            learned, fixed = p.reshape(-1, 2).T == target
            learned &= valid
            out[key] = {
                "learned": learned.sum(),
                "fixed": fixed.sum(),
                "rescued": (fixed & ~learned).sum(),
                "lost": (learned & ~fixed).sum(),
            }
    return out


def select(p):
    return np.concatenate(p, axis=0)


def diagnostic(rows):
    y = np.tile(np.repeat(np.arange(10), 8), N)
    pred = select([r["gated"] for r in rows])
    prod = select([r["product"] for r in rows])
    nearest = select([r["nearest"] for r in rows])
    u = select([r["d_unit"][:, 0] for r in rows])
    last = np.arange(len(y)) % 2
    badp = (u[:, 1] < 0) != last
    bado = (u[:, 2] < 0) != (last ^ (y % 2))
    matched = pred // 2 == y // 2

    def compare(mask):
        return {
            "n": mask.sum(),
            "product": (mask & (prod == y)).sum(),
            "gated": (mask & (pred == y)).sum(),
            "nearest": (mask & (nearest == y)).sum(),
            "rescued": (mask & (prod != y) & (pred == y)).sum(),
            "lost": (mask & (prod == y) & (pred != y)).sum(),
        }

    groups = {
        key: compare(mask & matched)
        for key, mask in (
            ("neither", ~badp & ~bado),
            ("position", badp & ~bado),
            ("order", ~badp & bado),
            ("both", badp & bado),
            ("disagree", prod != nearest),
            ("wasCorrect", prod == y),
        )
    }
    risk = {}
    for name, conf in [
        ("margin", abs(select([r["m_gated"] for r in rows]))),
        ("position", abs(u[:, 1])),
    ]:
        order = np.argsort(-conf, kind="stable")
        risk[name] = []
        for pct in (25, 50, 75, 100):
            keep = order[: len(order) * pct // 100]
            risk[name].append(
                [pct, len(keep), (pred[keep] == y[keep]).sum(), (prod[keep] == y[keep]).sum()]
            )
    s = select([r["d_signed"] for r in rows])
    uv = select([r["d_uv"] for r in rows])
    share = select([r["d_share"] for r in rows])
    energy = (s * s).sum(2)
    pair = s[:, :, 1::2] ** 2 + s[:, :, 2::2] ** 2
    good = pair > 0
    ratio = share * uv[:, :, :, 1]
    return {
        "groups": groups,
        "coverage": risk,
        "meanPower": (s * s).mean(0),
        "meanUV": uv.mean(0),
        "meanShare": share.mean(0),
        "undefined": (~good).sum(),
        "unitCircleError": abs((uv**2).sum(-1)[good] - 1).max(),
        "projectorError": abs(ratio - 2 * s[:, :, 1::2] * s[:, :, 2::2] / energy[:, :, None]).max(),
        "varianceError": max(float(r["d_varianceError"][0]) for r in rows),
        "meanRoute": select([r["d_router"] for r in rows]).mean(0),
    }


def decision(scores, paid):
    main = scores["former"]
    chosen = main[MODEL["candidate"]]
    comp = MODEL["comparison"]
    gates = {
        "chance": chosen["accuracy"][1] > 0.5,
        "cells": all(chosen["cells"] >= main[comp]["cells"]),
    }
    for key in ("product", "nearest"):
        c = main[key]
        gates[key + "Complete"] = c["fullMinus"][0] >= 0.05 and c["fullMinus"][1] > 0
        gates[key + "Calls"] = c["hitDelta"][1] > 0
        gates[key + "Swaps"] = chosen["outcomes"]["swap"] <= c["outcomes"]["swap"]
    return {
        "recognition": gates,
        "allRecognition": all(gates.values()),
        "mechanism": {key: main[key]["fullMinus"][1] > 0 for key in (MODEL["single"], "direct")},
        "transfer": scores["arrival"][comp]["fullMinus"][1] > 0,
        "delivery": {
            key: paid[key]["gainPer100"][0] >= 5 and paid[key]["gainPer100"][1] > 0
            for key in ("value", "gap", "uniform")
        },
        "safety": all(z["unsafe"] == 0 and z["unsafeBlockUpper95"] <= 0.10 for z in paid.values()),
    }


def audit(root, folder):
    lock = load(folder / "frozen.json")
    assert (
        digest(D / "model.json") == lock["model"]
        and digest(D / "manifest.json") == lock["manifest"]
    )
    for name, h in lock["inputs"].items():
        assert digest(root / (name + ".f32")) == h
    for name, h in lock["frozen"].items():
        assert digest(root / name) == h
    for name, h in load(D / "manifest.json")["text"].items():
        assert digest(root / (name + ".json")) == h
    check = verify(root)
    draws = np.random.default_rng(5019).integers(N, size=(20000, N))
    v = dict(np.load(root / "votes.npz"))
    maps = dict(np.load(root / "voice.npz"))
    panels = []
    scores = {}
    info = Counter()
    residual = []
    norms = []
    duplicates = 0
    for name in lock["inputs"]:
        a = np.fromfile(root / (name + ".f32"), "<f4").reshape(-1, 1024)
        norms.extend(np.linalg.norm(a, axis=1))
        duplicates += len(a) - len(np.unique(a, axis=0))
    for label in ("former", "names", "arrival", "passive"):
        groups = defaultdict(list)
        rows = []
        voice = defaultdict(list)
        for i in range(N):
            _, _, states, ids = block(i)
            ix = {
                "former": (8 * ids[:, None] + np.arange(8)).ravel(),
                "names": np.arange(100, 180),
                "arrival": np.arange(180, 260),
                "passive": np.arange(260, 270),
            }[label]
            row = {key.split("_", 1)[1]: z for key, z in v.items() if key.startswith(str(i) + "_")}
            a = {key: z[ix] for key, z in row.items() if len(z) == 270}
            a["d_varianceError"] = row["d_varianceError"]
            rows.append(a)
            for key, z in a.items():
                if z.ndim == 1 and z.dtype.kind == "i":
                    groups[key].append(z)
            groups["admitted"].append(np.where(a["admit"], a["gated"], -2))
            if label in ("former", "names"):
                f = int(label == "names")
                e = a["oldNearest"] // 2
                s = a["d_signed"][:, f]
                matchedNN = a["d_matched"][:, f]
                groups["matchedNearest"].append(vote(e, matchedNN[:, 0] - matchedNN[:, 1]))
                groups["matchedProduct"].append(vote(e, 2 * s[:, 1] * s[:, 2] / (s * s).sum(1)))
                info[label + "Routed"] = info[label + "Routed"] + int(
                    (a["d_router"].argmax(1) == f).sum()
                )
            if label == "former":
                x, k, r, _ = inputs(root, i)
                panels.append((x[ix], k, r))
                residual.append(row["residual"])
                missing = states.index("missing")
                info["missing"] += row["admit"][16 * missing : 16 * missing + 16].sum()
                for j, name in enumerate(("negated", "noAgent", "denied", "question")):
                    info[name] += row["admit"][96 + j]
                for j in range(5):
                    info["wrongPredicate"] += row["removed" + str(j)][
                        ix[j * 16 : j * 16 + 16]
                    ].sum()
                for j, t in enumerate(ids):
                    info[states[t // 2]] += a["admit"][8 * j : 8 * j + 8].sum()
                for key, z in measure(x[ix], k, r, maps, (np.arange(80) // 2) % 2).items():
                    voice[key].append(z)
        summary = pair_report(groups, draws)
        if label == "passive":
            for key, z in groups.items():
                if key != "full":
                    p = np.array(z).reshape(-1, 2)
                    # Uniform true directions within event. Ties treated as observed silence.
                    summary[key]["conditionalBits"] = (p[:, 0] == p[:, 1]).mean()
        if label == "former":
            diag = diagnostic(rows)
            voiceResults = {}
            for key, z in voice.items():
                if np.ndim(z) == 1:
                    voiceResults[key] = np.mean(z)
                else:
                    a = np.array([classify(u)[0] for u in z])
                    identity = (
                        voice[key.removesuffix("map") + "identity"] if key.endswith("map") else z
                    )
                    b = np.array([classify(u)[0] for u in identity])
                    voiceResults[key] = [
                        sum(classify(u)[1].sum() for u in z),
                        (a == 0).sum(),
                        (a == 2).sum(),
                        ((b != 2) & (a == 2)).sum(),
                    ]
        scores[label] = summary
    paid = summarize(pay(root, v), draws)
    return {
        "results": scores,
        "diagnostics": {
            "parity": check,
            "gates": decision(scores, paid),
            "nVectors": len(norms),
            "normRange": [min(norms), max(norms)],
            "withinFileDuplicates": duplicates,
            "massError": np.max(residual, 0),
            "admissions": dict(info),
            "voice": voiceResults,
            "prose": prose(root),
            "bridge": matched(v),
            "spectra": diag,
            "receipts": digest(root / "receipts.json"),
        },
        "geometry": scan(root, reference(root), panels),
        "delivery": paid,
    }


if __name__ == "__main__":
    root, folder = map(Path, sys.argv[1:3])
    for name, data in audit(root, folder).items():
        save(
            folder / (name + ".json"), json.loads(json.dumps(data, default=native, allow_nan=False))
        )
