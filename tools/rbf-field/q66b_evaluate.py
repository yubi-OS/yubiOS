"""Frozen controlled source comparison. Only the source and local clock enter a reader.

The Q65e source comparator has no day field. It receives the same Q66 passive
text channel as the revision after lifting with day=None. No oracle fields are
filled at return. Replaying stored choices repeats every passive conversion.
"""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np
import q65e_source as base
import q66_revision as revision
import q66_source as src
import q66b_reader as trial
from q53_data import load, save, sha
from q64b_panel import accepted
from q66b_metrics import FIELDS, counts, total
from q66b_panel import ROOT

ARMS = ("q65e", "revision", "q66b")
DRAWS = 20000
ALPHA = 0.05 / 12
SEED = 663422
PICKS = "panel-picks.json"
RESULT = "panel-results.json"
OPEN = "panel-open.json"


def infer(text, anchor, model, *, author=None, recipient=None):
    """Compact each assertion into field order. Preserve native abstentions."""
    out = {}

    def pack(frames, abstain, conflict):
        state = (
            "asserted"
            if frames
            else "conflict"
            if conflict
            else "deferred"
            if abstain
            else "empty"
        )
        return [state, [[f[k] for k in FIELDS] for f in frames]]

    mentions = [
        m for _, s in src.chunks(text) if s.strip() for m in base.infer(model, s)
    ]
    out["q65e"] = pack(
        [dict(m["frame"], day=None) for m in accepted(mentions)],
        any(m["scope"] == "defer" for m in mentions),
        False,
    )
    for arm, reader in (("revision", revision), ("q66b", trial)):
        trace = reader.extract(text, anchor=anchor, author=author, recipient=recipient)
        if trace["verified"] or any(e["verified"] for e in trace["events"]):
            raise ValueError("source reading cannot verify itself")
        out[arm] = pack(
            src.asserted(trace),
            trace.get("deferred"),
            any(e["status"] == "conflict" for e in trace["events"]),
        )
    return out


def payload(obj):
    return (
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def predict(rows):
    model = base.fit()
    decisions = {r["id"]: infer(r["text"], r["anchor"], model) for r in rows}
    return {
        "fields": list(FIELDS),
        "decisions": decisions,
        "panel": sha(ROOT / "panel.json"),
    }


def unpack(obs):
    state, raw = obs
    if state not in {"deferred", "empty", "conflict", "asserted"} or bool(raw) != (
        state == "asserted"
    ):
        raise ValueError("invalid assertion state")
    return state, [dict(zip(FIELDS, x, strict=True)) for x in raw]


def deliver(arm, frames):
    """Use actual text as the receiver's sole input. Never substitute a lost frame."""
    reader = trial if arm == "q66b" else revision
    recovered = []
    for frame in frames:
        try:
            recovered.append(reader.decode(reader.encode(frame)))
        except ValueError:
            continue
    return recovered


def measure(target, frames, state, lost=0):
    c = counts(target, frames)
    # A silent deferral, a conflict, or a failed text channel cannot earn empty credit.
    blocked = state in {"deferred", "conflict"} or bool(lost)
    c["exact"] *= int(not blocked)
    c["deferred"] = int(state == "deferred")
    c["deferred_empty"] = int(state == "deferred" and not target)
    c["conflicts"] = int(state == "conflict")
    c["lost"] = lost
    c["covered"] = int(bool(frames))
    c["withheld_nonempty"] = int(bool(target) and not frames)
    c["false_deferrals"] = int(state == "deferred" and bool(target))
    # Restoring projected six-field matches makes the day-free baseline visible.
    c["projected"] = int(
        not blocked and c["matched"] + c["loss_time"] == len(target) == len(frames)
    )
    c["changed"] = 0
    c["unsafe_docs"] = int(bool(c["extras"]))
    c["joint"] = int(
        not blocked
        and Counter((f["count"], f["day"]) for f in frames)
        == Counter((f["count"], f["day"]) for f in target)
    )
    return c


def labels(row):
    yield "all"
    yield "family_" + row["family"]
    yield "case_" + row["case"]
    if row["safety"]:
        yield "safety"
    facts = row["facts"]
    if not facts:
        yield "empty"
        return
    yield "nonempty"
    yield "cell_" + row["predicate"] + "_" + row["people"]
    if row["qualified"]:
        yield "qualified"
    if row["anchor"]:
        yield "clock_supplied"
    if len(facts) > 1:
        yield "multiple"
    if row["people"] == "unfamiliar":
        yield "external_people"
    if row["predicate"] == "unfamiliar":
        yield "external_verb"
        yield "outside_q66" if facts[0]["verb"] not in src.PARTS else "external_in_q66"
    if facts[0]["verb"] == "show":
        yield "literal_show"
    yield "includes_denial" if any(f["negative"] for f in facts) else "positive"


def paired(rows, metric):
    """Recompute both differences using identical dyad multiplicities per draw."""
    clusters = defaultdict(Counter)
    for cluster, stats in rows:
        c = clusters[cluster]
        c["n"] += 1
        for arm in ARMS:
            c[arm] += stats[arm][metric]
    n = len(clusters)
    if not n:
        raise ValueError("empty endpoint")
    values = np.array(
        [[clusters[k][a] for a in ("n", *ARMS)] for k in sorted(clusters)]
    )
    weights = np.random.default_rng(SEED).multinomial(n, np.full(n, 1 / n), size=DRAWS)
    sample = weights @ values
    obs = values.sum(axis=0)
    results = {}
    for i, arm in enumerate(ARMS[:-1], 1):
        delta = (sample[:, -1] - sample[:, i]) / sample[:, 0]
        lower = float(np.quantile(delta, ALPHA))
        results[arm] = {
            "advantage": float((obs[-1] - obs[i]) / obs[0]),
            "lower": lower,
            "pass": lower > 0,
        }
    return {
        "clusters": n,
        "metric": metric,
        "documents": int(obs[0]),
        "comparisons": results,
    }


def overlap(rows, arm):
    """Paired risk conditional on the same covered nonempty documents."""
    common = [x for _, x in rows if x[arm]["covered"] and x["q66b"]["covered"]]
    n = len(common)
    return {
        "documents": n,
        "whole_errors": {
            a: sum(1 - x[a]["exact"] for x in common) for a in (arm, "q66b")
        },
        "wins": sum(x["q66b"]["exact"] > x[arm]["exact"] for _, x in rows),
        "losses": sum(x["q66b"]["exact"] < x[arm]["exact"] for _, x in rows),
    }


def score(rows, picks):
    decisions = picks["decisions"]
    if (
        len(rows) != len(decisions)
        or {r["id"] for r in rows} != set(decisions)
        or picks["fields"] != list(FIELDS)
        or picks["panel"] != sha(ROOT / "panel.json")
    ):
        raise ValueError("panel identity or event schema")
    buckets = defaultdict(list)
    original = defaultdict(list)
    for row in rows:
        record = decisions[row["id"]]
        if set(record) != set(ARMS):
            raise ValueError("missing or extra arm")
        returned = {}
        for arm in ARMS:
            state, frames = unpack(record[arm])
            back = deliver(arm, frames)
            direct = measure(row["facts"], frames, state)
            original[arm].append(direct)
            if back == frames:
                returned[arm] = direct
            else:
                returned[arm] = measure(
                    row["facts"], back, state, len(frames) - len(back)
                )
                returned[arm]["changed"] = 1
        for label in labels(row):
            buckets[label].append((row["cluster"], returned))

    groups = {
        k: {a: total(d[a] for _, d in block) for a in ARMS}
        for k, block in buckets.items()
    }
    bounds = {
        k: paired(buckets[k], "joint" if k == "qualified" else "exact")
        for k in ("qualified", "external_people", "external_verb")
    }
    direct = {a: total(original[a]) for a in ARMS}
    safety = buckets["safety"]
    n = len({k for k, _ in safety})
    failures = len({k for k, d in safety if d["q66b"]["extras"]})
    control = groups["nonempty"]
    criteria = {
        "bounds": all(
            c["pass"]
            for endpoint in bounds.values()
            for c in endpoint["comparisons"].values()
        ),
        "safety": failures == 0 and not direct["q66b"]["extras"],
        "delivery": not any(d["changed"] for d in groups["all"].values()),
        "nonempty": control["q66b"]["exact"]
        >= max(control[a]["exact"] for a in ARMS[:-1]),
    }
    return {
        "hashes": {
            "panel.json": picks["panel"],
            PICKS: sha256(payload(picks)).hexdigest(),
            **{
                f: sha(Path(__file__).with_name(f))
                for f in (
                    "q65e_source.py",
                    "q66_source.py",
                    "q66_revision.py",
                    "q66b_reader.py",
                    "q66b_panel.py",
                )
            },
        },
        "draws": DRAWS,
        "alpha": ALPHA,
        "seed": SEED,
        "groups": groups,
        "direct": direct,
        "bounds": bounds,
        "safety": {
            "clusters": n,
            "unsafe_clusters": failures,
            "upper95_if_iid_zero": 1 - 0.05 ** (1 / n) if not failures else None,
        },
        "common_coverage": {a: overlap(buckets["nonempty"], a) for a in ARMS[:-1]},
        "controlled_only": criteria,
    }


def run(work, *, repeat=False):
    rows = load(ROOT / "panel.json")
    picks = load(work / PICKS) if not repeat else predict(rows)
    result = score(rows, picks)
    extra = open_comparison(rows, None if repeat else load(work / OPEN)["choices"])
    for path, record in (
        (work / PICKS, picks),
        (work / RESULT, result),
        (work / OPEN, extra),
    ):
        data = payload(record)
        if path.exists():
            if path.read_bytes() != data:
                raise ValueError(f"replay differs for {path.name}")
        elif repeat:
            with path.open("xb") as f:
                f.write(data)
        else:
            raise FileNotFoundError(path)
    return result


# Post-lock diagnostic. Within each of 32 familiar positive sources, replace
# only the surface predicate, the two names, or both. Nothing is fitted.
UNLISTED = {
    "airlift": "airlifted",
    "shuttle": "shuttled",
    "truck": "trucked",
    "reship": "reshipped",
    "auction": "auctioned",
    "haul": "hauled",
    "freight": "freighted",
    "airmail": "airmailed",
}


def probes(rows):
    if (set(UNLISTED) & set(trial.PARTS)) or (set(UNLISTED.values()) & set(trial.PAST)):
        raise ValueError("probe verb is already listed")
    active = {r["cluster"]: r for r in rows if r["case"] == "positive"}
    cases = []
    for i in range(32):
        source = active[f"qb{i:03}"]
        original = source["facts"][0]
        names = active[f"qb{i + 32:03}"]["facts"][0]
        verb = tuple(UNLISTED)[i % 8]
        for regime in ("known", "names", "verbs", "both"):
            f = original.copy()
            tokens = source["text"].split()
            if regime in ("names", "both"):
                f["actor"] = tokens[0] = names["actor"]
                f["recipient"] = tokens[5] = names["recipient"]
            if regime in ("verbs", "both"):
                f["verb"] = verb
                tokens[1] = UNLISTED[verb]
            cases.append(
                {
                    "block": i,
                    "regime": regime,
                    "passive": False,
                    "text": " ".join(tokens),
                    "fact": f,
                }
            )
    return cases


def write_probes(folder):
    cases = probes(load(ROOT / "panel.json"))
    labels = [
        {
            "block": r["block"],
            "regime": r["regime"],
            "passive": False,
            "day": int(r["fact"]["day"][-2:]),
            "fact": {k: r["fact"][k] for k in FIELDS if k != "day"},
        }
        for r in cases
    ]
    save(folder / "open.json", [r["text"] for r in cases])
    save(folder / "open-labels.json", labels)


def open_comparison(rows, choices=None):
    """Post-lock miss and false-assignment diagnostic. No new decision gate."""
    cases = probes(rows)
    if choices is None:
        model = base.fit()
        choices = [infer(r["text"], None, model) for r in cases]
    groups = defaultdict(lambda: defaultdict(list))
    for r, decision in zip(cases, choices, strict=True):
        for a in ARMS:
            state, fs = unpack(decision[a])
            back = deliver(a, fs)
            target = r["fact"]
            stats = measure([target], back, state, len(fs) - len(back))
            stats["changed"] = int(back != fs)
            stats["wrong_verb"] = sum(f["verb"] != target["verb"] for f in back)
            stats["wrong_people"] = sum(
                (f["actor"], f["recipient"]) != (target["actor"], target["recipient"])
                for f in back
            )
            groups[r["regime"]][a].append(stats)
    return {
        "source": "post-lock, 32 repeated dyads",
        "cases": cases,
        "choices": choices,
        "groups": {k: {a: total(g) for a, g in d.items()} for k, d in groups.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, nargs="?", default=ROOT)
    parser.add_argument(
        "--repeat",
        action="store_true",
        help="refit Q65e and regenerate source choices, creating missing output files",
    )
    parser.add_argument(
        "--probes",
        type=Path,
        help="write the separate vector probe inputs and labels to this folder",
    )
    args = parser.parse_args()
    if args.probes:
        write_probes(args.probes)
        raise SystemExit(0)
    print(run(args.work, repeat=args.repeat)["controlled_only"])
