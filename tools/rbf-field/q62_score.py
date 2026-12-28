"""Deterministic comparisons from public frozen choices. Include routing failures."""

from collections import Counter
from functools import lru_cache
from itertools import product
from operator import itemgetter

import numpy as np
from q53_data import HERE, load, sha
from q55_freeze import digest
from q55b_generate import parse
from q61_sources import carrier
from q62_events import summarize
from q62_recount import recount
from q62_reference import ROOT
from q62_run import fixed, read_menus

frame = lru_cache(maxsize=65536)(parse)
roles = itemgetter("actor", "recipient")
payload = itemgetter("count", "item")
METHODS = ("q56", "matched", "roles", "fields", "q62")


def read(folder):
    audit = fixed(folder, "audit")
    for name, h in audit["files"].items():
        if sha(folder / (name + ".json")) != h:
            raise ValueError("changed panel")
    for name, h in audit["scripts"].items():
        if sha(HERE / ("q62_" + name + ".py")) != h:
            raise ValueError("changed script")
    lock = fixed(folder, "choices")
    for name in ("lists", "selected", "return"):
        if sha(folder / (name + ".json")) != lock[name]:
            raise ValueError("changed choice file")
    menus = read_menus(folder)
    picks = fixed(folder, "selected")
    if menus.keys() != picks.keys():
        raise ValueError("incomplete selections")
    for k, m in menus.items():
        if picks[k].keys() != {f"{a}_{w}" for a in METHODS for w in (9, 13)} or any(
            frame(t) is None for t in m
        ):
            raise ValueError("invalid menu or arms")
        for arm, i in picks[k].items():
            if (not m and i is not None) or (
                m and (type(i) is not int or not 0 <= i < int(arm.split("_")[1]))
            ):
                raise ValueError("invalid selection")
    return menus, picks


def choice(menus, picks, k, arm):
    i = picks[k][arm]
    return None if i is None else frame(menus[k][i])


def contrast(delta):
    """Each block supplies exactly 64 competing observations."""
    d = np.array(delta).reshape(16, 64)
    v = d.sum(axis=1)
    draws = np.random.default_rng(620342).choice(v, size=(20000, 16))
    sums = np.array(list(product((-1, 1), repeat=16)), dtype=int) @ v
    return {
        "wins": int((d > 0).sum()),
        "losses": int((d < 0).sum()),
        "p": float((np.abs(sums) >= abs(v.sum())).mean()),
        "delta_pp": 100 * int(d.sum()) / d.size,
        "ci_pp": np.quantile(draws.sum(axis=1) * 100 / d.size, [0.025, 0.975]).tolist(),
    }


def vector(rows, menus, picks):
    independent = recount(rows, menus, picks)
    out = {}
    for panel in ("prefix", "suffix"):
        armresults = out[panel] = {}
        for w in (9, 13):
            for competing in (False, True):
                sample = [
                    r
                    for r in rows
                    if r["panel"] == panel and (r["noise"] != "clean") == competing
                ]
                data = armresults[f"{'competing' if competing else 'clean'}_{w}"] = {}
                data["n"] = len(sample)
                data["offered"] = sum(
                    any(frame(t) == r["gold"] for t in menus[digest(r["text"])][:w])
                    for r in sample
                )
                hits = {}
                for m in METHODS:
                    arm = m + "_" + str(w)
                    flags = hits[m] = {"fact": [], "direction": []}
                    counts = Counter()
                    values = []
                    for r in sample:
                        g = r["gold"]
                        p = choice(menus, picks, digest(r["text"]), arm)
                        values.append(p)
                        good = p == g
                        direct = p is not None and roles(p) == roles(g)
                        flags["fact"].append(int(good))
                        flags["direction"].append(int(direct))
                        counts["fact"] += good
                        counts["direction"] += direct
                        counts[r["style"] + "_fact"] += good
                        counts["deferred"] += p is None
                        counts["payload"] += p is not None and payload(p) == payload(g)
                        counts["polarity"] += (
                            p is not None and p["negative"] == g["negative"]
                        )
                        counts["verb"] += p is not None and p["verb"] == g["verb"]
                        counts["proposed_verb"] += (
                            p is not None and p["verb"] == r["proposal"]
                        )
                    if competing:
                        for i in range(0, len(sample), 2):
                            a, b = sample[i : i + 2]
                            if (
                                (a["noise"], b["noise"]) != ("yes", "no")
                                or b["text"]
                                != a["text"].replace(
                                    "to " + a["proposal"] + " the ",
                                    "not to " + a["proposal"] + " the ",
                                    1,
                                )
                                or a["gold"] != b["gold"]
                            ):
                                raise ValueError("unpaired negation")
                            counts["edit_changes"] += values[i] != values[i + 1]
                            counts["both_signs"] += (
                                values[i] == values[i + 1] == a["gold"]
                            )
                    data[m] = dict(counts)
                if (
                    hits["matched"]["direction"] != hits["fields"]["direction"]
                    or hits["roles"]["direction"] != hits["q62"]["direction"]
                ):
                    raise ValueError("direction drift")
                if competing and w == 13:
                    for control in ("q56", "matched"):
                        for metric in ("fact", "direction"):
                            result = contrast(
                                np.array(hits["q62"][metric]) - hits[control][metric]
                            )
                            result.update(
                                n=len(sample),
                                q62=data["q62"][metric],
                                baseline=data[control][metric],
                            )
                            if result != independent[panel][control][metric]:
                                raise ValueError("paired recount failed")
    comparisons = [v for panel in independent.values() for v in panel.values()]

    def passes(metric):
        return all(
            v[metric]["ci_pp"][0] > 0 and v[metric]["p"] < 0.05 for v in comparisons
        )

    noninferior = all(v["direction"]["ci_pp"][0] > -2 for v in comparisons)
    return {
        "scores": out,
        "paired": independent,
        "gate": {
            "facts": passes("fact"),
            "direction_noninferior": noninferior,
            "primary": passes("fact") and noninferior,
            "both_strict": passes("fact") and passes("direction"),
        },
    }


def asserted(out):
    return [m["span"] for m in out["mentions"] if m["scope"] == "asserted"]


def audit_scope(rows, outputs):
    """Span-matched confusion. Exact report does not give credit for unbound repeats."""
    scope, identity, counts, methods = Counter(), Counter(), Counter(), {}
    for r in rows:
        status = outputs[digest(r["text"])]["joint"]
        gold = r["mentions"]
        names = {tuple(m["span"]): m for m in status["mentions"]}
        counts["reports"] += 1
        counts["mentions"] += len(gold)
        counts["proposed"] += len(names)
        counts["detected"] += sum(tuple(m["span"]) in names for m in gold)
        exact = [(m["span"], m["scope"]) for m in gold] == [
            (m["span"], m["scope"]) for m in status["mentions"]
        ]
        counts["exact_scope_report"] += exact
        counts["joint"] += exact and status["identity"] == r["identity"]
        if len(gold) == 2:
            identity[r["identity"] + "->" + status["identity"]] += 1
            counts["pairs"] += 1
            counts["identity"] += r["identity"] == status["identity"]
        for m in gold:
            pred = names.get(tuple(m["span"]), {}).get("scope", "miss")
            scope[m["scope"] + "->" + pred] += 1
            counts["scope"] += pred == m["scope"]
    for name in ("q61", "aug", "joint"):
        a = Counter()
        for r in rows:
            out = outputs[digest(r["text"])]
            pred = asserted(out[name]) if name == "joint" else out[name]
            target = asserted(r)
            n = len(set(map(tuple, target)) & set(map(tuple, pred)))
            a["exact"] += pred == target
            a["true"] += len(target)
            a["found"] += n
            a["extras"] += len(pred) - n
            a["missed"] += len(target) - n
            a["empty"] += not target
            a["false_alarm"] += not target and bool(pred)
        methods[name] = dict(a)
    return {
        "context": dict(counts),
        "scope": dict(scope),
        "identity": dict(identity),
        "asserted_spans": methods,
    }


def source(rows, outputs, menus, picks):
    result = audit_scope(rows, outputs)
    for name, reader in product(("q61", "aug", "joint"), ("q56", "q62")):
        counts = Counter()
        arm = reader + "_13"
        for r in rows:
            t = r["text"]
            truth = [m["gold"] for m in r["mentions"] if m["scope"] == "asserted"]
            ctx = outputs[digest(t)][name]
            spans = [m["span"] for m in ctx["mentions"]] if name == "joint" else ctx
            frames = [choice(menus, picks, digest(carrier(t, *s)), arm) for s in spans]
            counts["reads"] += len(frames)
            pred = frames
            if name == "joint":
                mentions = [
                    dict(m, frame=f)
                    for m, f in zip(ctx["mentions"], frames, strict=True)
                ]
                report = summarize(mentions, ctx["identity"])
                target = summarize(
                    [dict(m, frame=m["gold"]) for m in r["mentions"]], r["identity"]
                )
                pred = [frames[i] for i in report["asserted_indices"]]
                counts["conflicts"] += report["same_event_check"] == "polarity-conflict"
                counts["true_conflicts"] += (
                    target["same_event_check"] == "polarity-conflict"
                )
                counts["matched_conflicts"] += (
                    target["same_event_check"]
                    == report["same_event_check"]
                    == "polarity-conflict"
                )
                counts["all_mentions_exact"] += frames == [
                    m["gold"] for m in r["mentions"]
                ]
                counts["joint_exact"] += (
                    report == target
                    and all(
                        m["span"] == g["span"]
                        and m["scope"] == g["scope"]
                        and m["frame"] == g["gold"]
                        for m, g in zip(mentions, r["mentions"])
                    )
                    and len(mentions) == len(r["mentions"])
                )
            counts["assertion_reports"] += truth == pred
            counts["supported_exact"] += bool(truth) and truth == pred
            counts["empty_false_alarms"] += not truth and bool(pred)
            counts["dual_asserted"] += len(truth) == 2
            counts["dual_exact"] += len(truth) == 2 and pred == truth
        result[name + "_" + reader] = dict(counts)
    return result


def challenge():
    import q61_boundary
    import q61_modifier
    import q62_context

    rows = load(HERE / "q62_challenge.json")
    base, aug, ctx = q61_boundary.fit(), q61_modifier.fit(), q62_context.fit()
    outputs = {}
    for r in rows:
        t = r["text"]
        if any(t[s["span"][0] : s["span"][1]] != s["core"] for s in r["mentions"]):
            raise ValueError("challenge offset")
        outputs[digest(t)] = {
            "q61": list(map(list, q61_boundary.spans(base, t))),
            "aug": list(map(list, q61_boundary.spans(aug, t))),
            "joint": q62_context.infer(ctx, t),
        }
    return audit_scope(rows, outputs)


def evaluate(folder=ROOT):
    menus, picks = read(folder)
    if sha(HERE / "q62_challenge.json") != fixed(folder, "audit")["challenge"]:
        raise ValueError("changed challenge")
    return {
        "vector": vector(fixed(folder, "panel"), menus, picks),
        "source": source(fixed(folder, "reports"), fixed(folder, "cuts"), menus, picks),
        "challenge": challenge(),
    }
