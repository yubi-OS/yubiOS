"""Join frozen Q55 returns with truth. A good verdict alone cannot certify the arguments."""

import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from q53_data import HERE, load, save, sha
from q53_model import LABELS
from q54_data import triplet
from q54_decoder import metrics, unit
from q54_freeze import models
from q54_judgments import judgment_stats, paired
from q54_model import classify
from q55_contrasts import summarize
from q55_data import D, embeddings, panels
from q55_frames import FIELDS, ITEMS, NUMBERS, PAST, PEOPLE, fact, render
from q55_freeze import all_candidates, digest, sources
from q55_logic import solve

ARMS = ("q54_first", "q54", "q55_first", "q55")


def parse(s):
    """Same strict semantic readout for both generators, only for canonical strings."""
    active = re.fullmatch(r"(\w+) (did not \w+|\w+) (\d+) (\w+) to (\w+)\.", s)
    passive = re.fullmatch(r"(\d+) (\w+) were (not )?(\w+) to (\w+) by (\w+)\.", s)
    if active:
        a, v, n, t, b = active.groups()
        neg = v.startswith("did not ")
        verb = v[8:] if neg else next((k for k, p in PAST.items() if p == v), None)
    elif passive:
        n, t, sign, v, b, a = passive.groups()
        neg = bool(sign)
        verb = next((k for k, p in PAST.items() if p == v), None)
    else:
        return None
    if not (
        a in PEOPLE
        and b in PEOPLE
        and a != b
        and verb in PAST
        and t in ITEMS
        and int(n) in NUMBERS
    ):
        return None
    f = {
        "actor": a,
        "recipient": b,
        "verb": verb,
        "item": t,
        "count": int(n),
        "negative": neg,
    }
    return f if render({**f, "voice": "active" if active else "passive"}) == s else None


def collect(old, prior, root):
    seal = load(root / "seal.json")
    for f, h in seal["sha256"].items():
        if sha(root / f) != h:
            raise ValueError(f)
    for f, h in seal["panel_files"].items():
        if sha(HERE / f) != h:
            raise ValueError(f)
    texts, bank, inputs = sources(old, prior, root)
    original = load(root / "proposals.json")
    if sha(root / "proposals.json") != load(D / "candidates.json")["proposals"]:
        raise ValueError("proposals")
    candidates, batch = embeddings(root, "pick", all_candidates(original))
    if inputs != seal["eval"] or batch != seal["pick"]:
        raise ValueError("changed inputs")
    groups = dict(zip(texts, original, strict=True))
    picks = load(root / "returns.json")
    maps = {name: {} for name in ARMS}
    for t, g in groups.items():
        for k, q in g.items():
            s = picks[digest(t)][k]
            v = q["options"][s["index"]]
            if v["text"] != s["caption"] or s["frame"] != v["frame"]:
                raise ValueError("misaligned return")
            if q["route"] == "event":
                assert all(o["frame"] == parse(o["text"]) for o in q["options"])
            maps[k][t] = s["caption"]
            maps[k + "_first"][t] = q["options"][0]["text"]
    return groups, bank, candidates, maps


def text_metrics(strings, out, bank, cache):
    r = metrics(strings, out, set())
    del r["seen_in_train"]
    r["cosine"] = float(
        np.mean(
            np.sum(
                unit(np.stack([bank[s] for s in strings]))
                * unit(np.stack([cache[s] for s in out])),
                1,
            )
        )
    )
    return r


def role_stats(rows, out):
    y = [fact(r) for r in rows]
    pred = [parse(t) for t in out]

    def match(i, fields):
        return bool(pred[i] and all(pred[i][k] == y[i][k] for k in fields))

    exact = np.array([match(i, FIELDS) for i in range(len(rows))])
    slots = {k: sum(match(i, [k]) for i in range(len(rows))) for k in FIELDS}
    swaps = sum(
        bool(p and p["actor"] == t["recipient"] and p["recipient"] == t["actor"])
        for p, t in zip(pred, y, strict=True)
    )
    return {
        "typed": sum(f is not None for f in pred),
        "fields": slots,
        "swapped": swaps,
        "ordered_pair": sum(match(i, ("actor", "recipient")) for i in range(len(rows))),
        "frame": int(exact.sum()),
    }, exact


def analyze(name, rows, groups, bank, cache, maps):
    strings = [r["text"] for r in rows]
    out = {
        "n": len(rows),
        "routes": dict(Counter(groups[t]["q55"]["route"] for t in strings)),
    }
    labels = {}
    for arm, m in maps.items():
        returned = [m[t] for t in strings]
        stat = text_metrics(strings, returned, bank, cache)
        options = [[o["text"] for o in groups[t][arm[:3]]["options"]] for t in strings]
        stat["exact_available"] = sum(
            t in opt for t, opt in zip(strings, options, strict=True)
        )
        stat["offered"] = sum(map(len, options))
        if name in ("factorial", "phrases"):
            scores, labels[arm] = role_stats(rows, returned)
            stat.update(scores)
            stat["frame_available"] = sum(
                any(parse(s) == fact(r) for s in opt)
                for r, opt in zip(rows, options, strict=True)
            )
            stat["by_polarity"] = [
                int(labels[arm][[r["negative"] == b for r in rows]].sum())
                for b in (False, True)
            ]
            if name == "factorial":
                stat["contrasts"] = summarize(rows, [parse(t) for t in returned])
        out[arm] = stat
    if labels:
        groups_ix = (
            np.arange(len(rows)) // 16 if name == "factorial" else np.arange(len(rows))
        )
        for other in ("q54", "q55_first"):
            delta = labels["q55"].astype(int) - labels[other].astype(int)
            out["vs_" + other] = {
                **paired(delta, groups_ix),
                "fixed": int((delta > 0).sum()),
                "broken": int((delta < 0).sum()),
            }
    return out


def open_world(old, prior, rows, bank, cache, maps):
    hybrid, fits = models(old, prior)
    pairs = [(p, h, i) for r in rows for i, (p, h) in enumerate(triplet(r))]

    def decide(p, h, vectors):
        a, b = parse(p), parse(h)
        if a and b:
            return LABELS.index(solve([a], b)["prediction"])
        return LABELS.index(
            classify(p, h, vectors, hybrid, fits["contrast"])["prediction"]
        )

    pred = [[decide(p, h, bank) for p, h, _ in pairs]]
    for arm in ("q54", "q55_first", "q55"):
        m = maps[arm]
        pred.append([decide(m[p], m[h], cache) for p, h, _ in pairs])
    y = np.array([i for _, _, i in pairs])
    stats = judgment_stats(np.array(pred), y, np.arange(len(y)) // 3)
    names = {
        "source": "source",
        "greedy": "q54",
        "beam": "q55_first",
        "feedback": "q55",
        "feedback_vs_greedy": "vs_q54",
        "feedback_vs_beam": "vs_q55_first",
        "changed_from_greedy": "changed_from_q54",
    }
    results = {names[k]: v for k, v in stats.items()}
    for k, values in zip(("source", "q54", "q55_first", "q55"), pred, strict=True):
        correct = (np.asarray(values) == y).reshape(-1, 3)
        results[k]["both_difficult"] = int(correct[:, 1:].all(1).sum())
        results[k]["complete_triplets"] = int(correct.all(1).sum())
    return results, pred


def run(old, prior, root):
    groups, bank, cache, maps = collect(old, prior, root)
    a, b, c = panels()
    english = [
        {"text": r[k]} for r in c for k in ("claim", "support", "conflict", "missing")
    ]
    fresh = {r["text"] for r in [*a, *b, *english]}
    captions = [{"text": s} for s in groups if s not in fresh]
    scores = {}
    for name, records in (
        ("factorial", a),
        ("phrases", b),
        ("open", english),
        ("caption_regression", captions),
    ):
        scores[name] = analyze(name, records, groups, bank, cache, maps)
        print(name, scores[name]["routes"])
        for arm in ARMS:
            d = scores[name][arm]
            print(
                arm,
                d["exact"],
                round(d["mean_token_f1"], 4),
                d.get("frame"),
                d.get("frame_available"),
                d.get("fields"),
            )
    scores["judgments"], pred = open_world(old, prior, c, bank, cache, maps)
    print(
        "judgments",
        [
            (k, d["agreement"], d["gold"])
            for k, d in scores["judgments"].items()
            if isinstance(d, dict) and "gold_confusion" in d
        ],
    )
    save(root / "results.json", scores)
    save(
        root / "open-decisions.json",
        [
            {
                "id": r["id"],
                "skill": r["skill"],
                "gold": i,
                **{
                    k: col[3 * j + i]
                    for k, col in zip(
                        ("source", "q54", "q55_first", "q55"), pred, strict=True
                    )
                },
            }
            for j, r in enumerate(c)
            for i in range(3)
        ],
    )
    save(
        root / "authored-returns.json",
        [
            {
                "input": s,
                "route": groups[s]["q55"]["route"],
                **{k: m[s] for k, m in maps.items()},
            }
            for s in sorted(fresh)
        ],
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
