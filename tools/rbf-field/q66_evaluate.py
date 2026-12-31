"""Replay Q66 source judgments. Keep prediction, textual return and scoring separate."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
import q65e_source
import q66_source as reader
from q53_data import load, save, sha
from q64b_panel import accepted

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q66"
DRAWS = 20000
SEED = 66342
ARMS = ("q65e", "direct", "returned")
NAME = "No event asserted."


def records():
    return load(ROOT / "panel.json") + load(ROOT / "natural.json")


def predict(work):
    rows = records()
    base = q65e_source.fit()
    predictions = {}
    captions = []
    if [r["text"] for r in rows] != load(work / "records.json"):
        raise ValueError("record order drift")
    for r in rows:
        t = r["text"]
        old = []
        for _, s in reader.chunks(t):
            if s.strip():
                old.extend(
                    dict(m["frame"], day=None)
                    for m in accepted(q65e_source.infer(base, s))
                )
        trace = reader.extract(
            t,
            anchor=r.get("anchor", r.get("date")),
            author=r.get("author"),
            recipient=r.get("recipient"),
        )
        frames = reader.asserted(trace)
        sentences = [reader.render(f) for f in frames]
        back = [reader.parse_return(s) for s in sentences]
        if trace["verified"] or any(e["verified"] for e in trace["events"]):
            raise ValueError("invalid promotion")
        captions.append(" ".join(sentences) or NAME)
        if r["id"] in predictions:
            raise ValueError("duplicate report ID")
        predictions[r["id"]] = {
            "q65e": old,
            "direct": frames,
            "returned": back,
            "sentences": sentences,
            "trace": trace,
        }
    save(work / "source-picks.json", predictions)
    save(work / "readback.json", captions)
    print("sealed reports", len(predictions), sha(work / "source-picks.json"))


def canonical(f, project=False):
    def normalize(v):
        return " ".join(v.split()).casefold() if isinstance(v, str) else v

    return tuple(normalize(f[k]) for k in reader.FIELDS if not (project and k == "day"))


def counts(gold, pred):
    def matches(project):
        a, b = (Counter(canonical(f, project) for f in s) for s in (gold, pred))
        return sum((a & b).values())

    m = matches(False)
    projected = matches(True)
    # A repeated occurrence can match at most one gold event. Inspect extra
    # projections even when a more specific candidate was also emitted.
    wrong_time = sum(
        any(canonical(f, True) == canonical(g, True) for g in gold)
        and not any(canonical(f) == canonical(g) for g in gold)
        for f in pred
    )
    return {
        "documents": 1,
        "gold": len(gold),
        "proposals": len(pred),
        "matched": m,
        "exact": int(m == len(pred) == len(gold)),
        "projected": int(projected == len(pred) == len(gold)),
        "wrong_time": wrong_time,
        "false_empty": int(not gold and bool(pred)),
    }


def total(rows):
    c = Counter()
    for row in rows:
        c.update(row)
    den = c["gold"] + c["proposals"]
    return {**c, "f1": 2 * c["matched"] / den if den else None}


def interval(rows, metric):
    ids = sorted({r["block"] for r in rows})
    if not ids:
        return {"clusters": 0, "lower": None, "pass": False}
    weights = np.random.default_rng(SEED).multinomial(
        len(ids), np.full(len(ids), 1 / len(ids)), size=DRAWS
    )

    def rates(arm):
        a = []
        for key in ids:
            g = total(r[arm] for r in rows if r["block"] == key)
            a.append(
                [2 * g["matched"], g["proposals"] + g["gold"]]
                if metric == "f1"
                else [g["exact"], g["documents"]]
            )
        n, d = (weights @ np.array(a)).T
        return np.divide(n, d, out=np.full(len(n), np.nan), where=d > 0)

    delta = rates("returned") - rates("q65e")
    valid = delta[np.isfinite(delta)]
    # Show conditional sensitivity. Undefined resamples prevent certification.
    lo = float(np.quantile(valid, 0.0125)) if len(valid) else None
    return {
        "clusters": len(ids),
        "metric": metric,
        "valid_draws": len(valid),
        "lower": lo,
        "pass": bool(len(valid) == DRAWS and lo is not None and lo > 0),
    }


def summarize(rows):
    return {a: total(r[a] for r in rows) for a in ARMS}


def score(work):
    paths = ("panel.json", "natural.json", "natural-gold.json", "switch-model.json")
    rows = records()
    preds = load(work / "source-picks.json")
    gold = load(ROOT / "natural-gold.json")
    overlap = load(work / "overlap.json")["controlled"]
    if set(preds) != {r["id"] for r in rows}:
        raise ValueError("incomplete source predictions")
    buckets = {}
    diagnostics = Counter()
    for r in rows:
        id_ = r["id"]
        p = preds[id_]
        if [reader.parse_return(s) for s in p["sentences"]] != p[
            "returned"
        ] or reader.asserted(p["trace"]) != p["direct"]:
            raise ValueError("return trace drift")
        diagnostics["changed"] += p["returned"] != p["direct"]
        if "collection" in r:
            target = [e for e in gold[id_] if e["status"] == "asserted"]
            labels = [r["collection"], "letters"]
        else:
            target = r["facts"]
            labels = [
                "controlled",
                "family_" + r["family"],
                "case_" + r["case"],
                "lexicon_" + r["predicate"] + "_" + r["people"],
            ]
            if not target:
                labels.append("negative_controls")
            if any(f["day"] is not None for f in target):
                labels.append("qualified")
            if any(f["day"] == reader.UNKNOWN for f in target):
                labels.append("unknown_day")
            if r["predicate"] == "unfamiliar" and target:
                labels.append("external")
            if any(f["verb"] in overlap["verbs"]["absent_from_labels"] for f in target):
                labels.append("unseen_label")
            if id_ not in overlap["projected_seen_reports"]:
                labels.append("no_overlap")
            if len(target) > 1:
                labels.append("multiple")
        record = {"id": id_, "block": r.get("cluster", id_)}
        for arm in ARMS:
            record[arm] = counts(target, p[arm])
        for label in labels:
            buckets.setdefault(label, []).append(record)
    summary = {k: summarize(v) for k, v in buckets.items()}
    bounds = {
        k: interval(buckets[k], "exact" if k in {"qualified", "external"} else "f1")
        for k in ("qualified", "external", "lincoln", "austen")
    }
    influence = {}
    for k in ("lincoln", "austen"):
        group = buckets[k]
        longest = max(group, key=lambda r: r["returned"]["gold"])
        influence[k] = {
            "omitted": longest["id"],
            "without_most_gold": summarize([r for r in group if r != longest]),
            "leave_one_out": {
                r["id"]: total(g["returned"] for g in group if g != r)["f1"]
                for r in group
            },
        }
    main = summary["controlled"]["returned"]
    gates = {
        "safety": main["wrong_time"] == main["false_empty"] == 0,
        **{k: v["pass"] for k, v in bounds.items()},
        "q65e_regression_record": all(load(ROOT.parent / "q65e/gates.json").values()),
    }
    result = {
        "groups": summary,
        "bounds": bounds,
        "influence": influence,
        "readback": dict(diagnostics),
        "gates": gates,
        "joint": all(gates.values()),
        "draws": DRAWS,
        "seed": SEED,
        "hashes": {
            **{f: sha(ROOT / f) for f in paths},
            "source-picks.json": sha(work / "source-picks.json"),
        },
    }
    save(work / "source-results.json", result)
    return gates


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("predict", "score"))
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    if args.action == "predict":
        predict(args.work)
    else:
        print(score(args.work))
