"""Q59 geometry and dependence after the selection lock. Forward = proposal zero."""

import sys
from pathlib import Path

import numpy as np
from nexus_agreement import noise, score_triple
from nexus_controls import counterfactual
from nexus_field import ORIGINAL, lens, path, scale, sign
from q53_data import load
from q55_freeze import digest
from q55b_generate import parse
from q59_direct import verify
from q59_fusion import POWERS, ROOT, development, scores
from q59_results import dump
from turn_field import crossings, field, inputs
from turn_read import readout


def agreement(rows):
    triples = {
        "original": ("first", "cosine", "hard"),
        "native": ("pair_native", "cosine", "hard"),
        "power2": ("pair_two", "cosine", "hard"),
        "power4": ("pair_four", "cosine", "hard"),
        "projected": ("projected", "cosine", "hard"),
        "linear": ("linear", "cosine", "hard"),
    }
    return {
        **{name: score_triple(rows, keys, 2000) for name, keys in triples.items()},
        "random_flip": noise(rows, 0.5),
    }


def rho(z):
    a = ORIGINAL[0]
    return np.sqrt(z[:, a, :][:, :, a].mean((1, 2)))


def track(matrix, target, factor, balanced=True):
    """B-positive log odds; orient observed increments to the labelled actor after inference."""
    r = path(matrix, balanced=balanced, multiplier=factor)
    changes = target[:, None] * r["changes"]
    moves = sign(r["p"])
    hits = moves == target
    static = sign(r["raw"]) == target
    return {
        "moving": int(hits.sum()),
        "static": int(static.sum()),
        "ties": int((moves == 0).sum()),
        "repairs": int((hits & ~static).sum()),
        "harms": int((static & ~hits).sum()),
        "net_true_velocity": float(np.mean(target * r["velocity"])),
        "away_steps": int((changes < -1e-12).sum()),
        "growing_steps": int((r["growth"] > 1e-12).sum()),
        "total_steps": changes.size,
        "mean_winning_mass": float(np.maximum(r["p"], 1 - r["p"]).mean()),
    }


def geometry(g, target):
    baseline = rho(g)
    out = {}
    for tag, p in POWERS.items():
        z = lens(g, p)
        ratio = scale(g) / scale(z)
        out[tag] = {
            "rho": float(rho(z).mean()),
            "lower": int((rho(z) < baseline - 1e-12).sum()),
            "raw": track(z, target, 1.0),
            "matched": track(z, target, ratio),
            "caption": track(z, target, 1.0, False),
        }
    return {"lens": out, "fixed_source_scores": counterfactual(g, target)}


def controls(folder, dev):
    margins, obs, g = scores(dev, folder)
    labels = {digest(r["text"]): r for r in load(folder / "panel.json")}
    selected = load(folder / "selected.json")
    proposals = load(folder / "proposals.json")
    routes = load(folder / "routes.json")
    rows = []
    for o in obs:
        k = o["key"]
        r = labels[k]
        gold = r["gold"]
        f = o["frames"][0]
        if {gold["actor"], gold["recipient"]} != {f["actor"], f["recipient"]}:
            raise ValueError("unavailable actor pair")
        first = int(f["actor"] < f["recipient"])
        row = {
            "group": r["group"],
            "truth": int(r["role"] == 1),
            "voice": r["voice"],
            "order": r["position"] * r["role"],
            "gap": o["gap"],
            "first": first,
            "available": gold in o["frames"],
            "negative": gold["negative"],
            "route": routes[k],
        }
        for tag in ("cosine", "hard"):
            row[tag] = first ^ int(o["choices"][tag] == 5)
        for tag, caption in selected[k].items():
            if caption not in [p["text"] for p in proposals[k]["options"]]:
                raise ValueError("not a deliverable caption")
            fact = parse(caption)
            row[tag] = int(fact["actor"] < fact["recipient"])
            row["fact_" + tag] = fact == gold
        rows.append(row)
    y = np.array([r["truth"] for r in rows])
    target = np.where(y == [r["first"] for r in rows], -1, 1)
    for k, m in margins.items():
        if not np.array_equal(
            -np.sign(m) == target, [r[k] == r["truth"] for r in rows]
        ):
            raise ValueError("locked sign mismatch " + k)
    _, _, gaps = readout(folder, controls=True)

    def hit(tag):
        return int((-np.sign(gaps[tag]) == target).sum())

    f = crossings_for_original(g)
    stats = {}
    for label in ("field", "corrected"):
        a, b = (gaps[f"{label}_original_1_{z}"] for z in (1, 8))
        stats[label] = {
            "changes": int((a * b < 0).sum()),
            "at_one": int((-np.sign(a) == target).sum()),
            "at_eight": int((-np.sign(b) == target).sum()),
        }
    stats["median_crossing"] = float(np.median(f))
    stats["phase_hits"] = [hit(f"phase_{i}") for i in range(8)]
    stats["gain_hits"] = [hit(f"gain_{i}") for i in range(-2, 3)]
    tags = (
        "q56",
        "projected",
        "relative",
        "fusion",
        "q56_fusion",
        "linear",
        "interaction",
        "interaction_lens",
    )
    strata = {}
    for voice, position in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        subset = [
            r
            for r in rows
            if r["voice"] == voice and r["order"] * (2 * r["truth"] - 1) == position
        ]
        strata[f"{voice}/{position}"] = {
            "cases": len(subset),
            "probe_fired": sum(r["route"] for r in subset),
            "probe_changed": sum(r["projected"] != r["relative"] for r in subset),
            "ceiling": sum(r["available"] for r in subset),
            "hits": {
                arm: [
                    sum(r[arm] == r["truth"] for r in subset if r["negative"] == neg)
                    for neg in (False, True)
                ]
                for arm in tags
            },
        }
    return {
        "agreement": agreement(rows),
        "motion": geometry(g, target),
        "prior_and_phase": stats,
        "strata": strata,
        "polarity": {
            label: {
                key: sum(r[key] for r in rows if r["negative"] == neg)
                for key in ("available", "fact_linear", "fact_q56")
            }
            for label, neg in (("affirmative", False), ("negated", True))
        },
        "available": sum(r["available"] for r in rows),
        "differences": {
            a + "__" + b: sum(d[a] != d[b] for d in selected.values())
            for a, b in (
                ("fusion", "gain_fusion"),
                ("fusion", "native_fusion"),
                ("q56_fusion", "q56_gain_fusion"),
                ("interaction_lens", "interaction"),
            )
        },
    }


def crossings_for_original(g):
    h = np.diff(np.exp2(np.arange(15) / 2))

    data = inputs(g, ORIGINAL)
    t = crossings(data, h)
    if np.max(abs(field(data, t, h))) > 1e-10:
        raise ArithmeticError("crossing residual")
    return np.exp(t)


if __name__ == "__main__":
    weights, a, b, folder = map(Path, sys.argv[1:])
    dump(ROOT, "direct", verify(folder, weights, load(folder / "selected.json")))
    dump(ROOT, "controls", controls(folder, development((a, b))))
