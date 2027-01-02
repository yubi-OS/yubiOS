"""Q66c source trial. Recompute from text and metadata, then score literal delivery.

Fresh triplets use explicit state labels, including the difference between
defer and empty. The exposed Q66b groups use their original event-only labels,
where silence through deferral or conflict cannot earn an empty success.
Intervals are descriptive. Repeated templates and model labels are not
independent human confirmation. Letters remain separate by collection.
"""

import argparse
from collections import Counter, defaultdict

import numpy as np
import q65e_source
import q66_source
import q66b_evaluate as prior
import q66b_reader
import q66c_bind
import q66c_challenge as pilot
from q53_data import load, save, sha
from q55_frames import PAST, PEOPLE
from q64b_panel import accepted
from q66b_metrics import counts, total

TRIAL = pilot.ROOT / "trial"
RESULT = TRIAL / "source-results.json"
INPUTS = {
    "q66c/trial/source.json": "f6688a22fc3e5b589fb506c8b7539406eb919f151bb00196a9d5c05f570c5a63",
    "q66c/challenge.json": pilot.SHA,
    "q66b/panel.json": "c23f2719bea4dd57e9ab526eff756a55ade0d7b796f80e5ae60ee63bec59f228",
    "q66b/prose.json": "876f8438ac0e8fc429b112c98aa4191f8d454d6a04e82858ad1c46afa39c5bb0",
    "q66b/prose-final.json": "d243dee1ae824c88759a556f16fde90483a8f31cea476176c16eca2bbc9428e8",
}
ARMS = ("q65e", "q66b", "pilot", "scope")


def inputs():
    for name, expected in INPUTS.items():
        if sha(pilot.ROOT.parent / name) != expected:
            raise ValueError("input drift: " + name)
    letters = load(prior.ROOT / "prose.json")
    annotations = load(prior.ROOT / "prose-final.json")
    for row in letters:
        row["facts"] = [
            f for f in annotations.pop(row["id"]) if f["status"] == "asserted"
        ]
    if annotations:
        raise ValueError("unused letter labels")
    return {
        "controlled": load(prior.ROOT / "panel.json"),
        "letters": letters,
        "pilot": pilot.panel(),
        "fresh": load(TRIAL / "source.json"),
    }


def baseline(model, text, **meta):
    """Use the Q66b comparator protocol, including the lack of day evidence."""
    events, held = [], []
    for start, chunk in q66_source.chunks(text):
        if not chunk.strip():
            continue
        mentions = q65e_source.infer(model, chunk)
        for m in accepted(mentions):
            events.append(
                {
                    "frame": dict(m["frame"], day=None),
                    "span": [start + j for j in m["span"]],
                    "status": "asserted",
                    "verified": False,
                }
            )
        for m in mentions:
            if m["scope"] == "defer":
                held.append({"span": [start + j for j in m["span"]]})
    return {
        "verified": False,
        "events": events,
        "withheld": held,
        "deferred": bool(held and not events),
    }


def predict(text, meta, arm, reader):
    trace = reader(text, **meta)
    if trace["verified"] or any(e["verified"] for e in trace["events"]):
        raise ValueError("no self-verification")
    frames = q66_source.asserted(trace)
    back = prior.deliver("q65e" if arm == "q65e" else "q66b", frames)
    return {
        "state": pilot.state(trace),
        "events": trace["events"],
        "withheld": trace.get("withheld", []),
        "returned": back,
    }


def measure(row, record):
    gold = row["facts"]
    state = record["state"]
    goal = row.get("target", "asserted" if gold else "empty")
    if goal not in {"asserted", "defer", "empty"} or bool(gold) != (goal == "asserted"):
        raise ValueError("target state disagrees with labels")
    original, back = q66_source.asserted(record), record["returned"]
    changed = original != back
    result = prior.measure(
        gold, back, "deferred" if state == "defer" else state, len(original) - len(back)
    )
    direct = result if not changed else counts(gold, original)
    state_ok = state == goal and not changed
    # Preserve strict challenge scoring, including exact surface labels.
    exact = state_ok and (
        pilot.bag(gold) == pilot.bag(back)
        if "target" in row
        else result["matched"] == len(gold) == len(back)
    )
    if (
        "target" in row
        and result["matched"] != (pilot.bag(gold) & pilot.bag(back)).total()
    ):
        raise ValueError("case normalization changes strict matching")
    result.update(
        exact=int(exact),
        joint=int(state_ok and result["joint"]),
        direct_matched=direct["matched"],
        direct_extras=direct["extras"],
        unsafe_docs=int(bool(direct["extras"] or result["extras"])),
        changed=int(changed),
        nonempty=int(bool(gold)),
        nonempty_exact=int(bool(gold) and exact),
        defer_targets=int(goal == "defer"),
        defer_exact=int(goal == "defer" and exact),
        empty_targets=int(goal == "empty"),
        empty_exact=int(goal == "empty" and exact),
        explicit_empty=int(state == "empty"),
        silent=int(not gold and not original and not back),
    )
    return result


def paired(block, metric):
    """Within a draw all four readers see exactly the same clusters and reports."""
    grouped = defaultdict(Counter)
    for key, stats in block:
        grouped[key].update(n=1, **{a: stats[a][metric] for a in ARMS})
    n = len(grouped)
    if not n:
        raise ValueError("unobserved endpoint")
    values = np.array([[grouped[k][a] for a in ("n", *ARMS)] for k in sorted(grouped)])
    weights = np.random.default_rng(prior.SEED).multinomial(
        n, np.full(n, 1 / n), size=prior.DRAWS
    )
    draws = weights @ values
    comparisons = {}
    for j, name in enumerate(ARMS[:-1], 1):
        delta = [m["scope"][metric] - m[name][metric] for _, m in block]
        comparisons[name] = {
            "repairs": delta.count(1),
            "losses": delta.count(-1),
            "advantage": sum(delta) / len(delta),
            "lower": float(
                np.quantile((draws[:, -1] - draws[:, j]) / draws[:, 0], prior.ALPHA)
            ),
        }
    return {
        "metric": metric,
        "clusters": n,
        "documents": len(block),
        "comparisons": comparisons,
    }


def strata(group, row):
    yield "all"
    if group == "letters":
        yield row["collection"]
    if not row["facts"]:
        yield "no_facts"
    else:
        yield "nonempty"
        if group == "controlled":
            for label in prior.labels(row):
                if label in {
                    "external_verb",
                    "external_people",
                    "qualified",
                    "multiple",
                }:
                    yield label
        elif group == "fresh":
            if any(f["verb"] not in PAST for f in row["facts"]):
                yield "external_verb"
            if any(f["verb"] not in q66b_reader.PARTS for f in row["facts"]):
                yield "unlisted_verb"
            if any(
                f[k] not in PEOPLE for f in row["facts"] for k in ("actor", "recipient")
            ):
                yield "external_people"
            if any(f["day"] not in (None, "unknown") for f in row["facts"]):
                yield "qualified"
    if group == "controlled" and row["safety"]:
        yield "safety"


def evaluate(group, rows, readers):
    blocks = defaultdict(list)
    decisions = {}
    for r in rows:
        meta = {
            "anchor": r.get("anchor", r.get("date")),
            "author": r.get("author"),
            "recipient": r.get("recipient"),
        }
        predictions = {a: predict(r["text"], meta, a, readers[a]) for a in ARMS}
        metrics = {a: measure(r, p) for a, p in predictions.items()}
        if group == "fresh":
            decisions[r["id"]] = {
                a: {**p, "exact": bool(metrics[a]["exact"])}
                for a, p in predictions.items()
            }
        for name in strata(group, r):
            blocks[name].append((r.get("cluster", r.get("family")), metrics))
    result = {
        "groups": {
            name: {a: total(m[a] for _, m in block) for a in ARMS}
            for name, block in blocks.items()
        }
    }
    if group != "letters":
        endpoints = ("all", "nonempty")
        if group == "controlled":
            endpoints += ("qualified", "external_verb", "external_people")
        result["paired"] = {
            k: paired(blocks[k], "joint" if k == "qualified" else "exact")
            for k in endpoints
        }
    if decisions:
        result["decisions"] = decisions
    return result


def replay():
    import q66c_scope

    panels = inputs()
    model = q65e_source.fit()
    readers = {
        "q65e": lambda text, **meta: baseline(model, text, **meta),
        "q66b": q66b_reader.extract,
        "pilot": q66c_bind.extract,
        "scope": q66c_scope.extract,
    }
    return {
        "inputs": INPUTS,
        "draws": prior.DRAWS,
        "seed": prior.SEED,
        "alpha": prior.ALPHA,
        "development": ["controlled", "letters", "pilot"],
        "fresh_unit": "24 model-authored triplets, no human confirmation",
        **{g: evaluate(g, rows, readers) for g, rows in panels.items()},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    result = replay()
    if args.write:
        save(RESULT, result)
    if result != load(RESULT):
        raise ValueError("Q66c source trial differs from published evidence")
    for key in ("controlled", "letters", "pilot", "fresh"):
        print(key, {k: r["exact"] for k, r in result[key]["groups"]["all"].items()})
