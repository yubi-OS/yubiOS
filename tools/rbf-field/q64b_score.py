"""Score sealed Q64b decisions. A binding failure remains in the denominator."""

from collections import Counter, defaultdict
from functools import lru_cache

from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import parse
from q61_sources import carrier
from q63_predicate import checked
from q64_score import evaluate
from q64b_panel import BLIND, PANELS, accepted, rows
from q64b_recount import recount
from q64b_run import ARMS, frozen
from ssm_arch_reader import paired_test

BRANCHES = (
    "old",
    "stock",
    "q56",
    "q64",
    "q64b",
    "sign",
    "sign_roles",
    "bound",
    "direct",
)


def record(folder):
    info = frozen(folder, "choices")
    receipt = frozen(folder, "lists")
    if info["arms"] != list(ARMS):
        raise ValueError("reader order")
    for name, h in (
        ("picks", info["picks"]),
        ("matched", info["matched"]),
        ("menu", receipt["menu"]),
        ("captions", receipt["keys"]),
        ("cuts", frozen(folder, "design")["cuts"]),
    ):
        if sha(folder / (name + ".json")) != h:
            raise ValueError("changed " + name)
    captions, menu, picks, cuts = [
        load(folder / (name + ".json"))
        for name in ("captions", "menu", "picks", "cuts")
    ]
    parsed = lru_cache(maxsize=None)(parse)
    if (
        set(menu) != set(picks)
        or len(menu) != receipt["observations"]
        or sorted(set(captions), key=digest) != captions
    ):
        raise ValueError("observation roster")
    options = {}
    for k, m in menu.items():
        if m:
            if len(m) != 29 or any(
                type(j) is not int or not 0 <= j < len(captions) for j in m
            ):
                raise ValueError("menu drift")
            checked([{"text": captions[j], "frame": parsed(captions[j])} for j in m])
            if len(picks[k]) != len(ARMS) or any(
                type(i) is not int or not 0 <= i < (29 if a else 9)
                for a, i in enumerate(picks[k])
            ):
                raise ValueError("invalid selection")
        elif picks[k]:
            raise ValueError("invalid non-event")
        options[k] = {
            "offered": [parsed(captions[i]) for i in m],
            "frames": {arm: parsed(captions[m[j]]) for arm, j in zip(ARMS, picks[k])},
        }
    full = []
    expected = set()
    for r in rows():
        t = r["text"]
        k = digest(t)
        c = cuts[k]
        new = accepted(c["trace"])
        keys = {
            "whole": [k],
            "old": [digest(carrier(t, *s)) for s in c["old"]],
            "new": [digest(carrier(t, *m["span"])) for m in new],
        }
        for ids in keys.values():
            expected.update(ids)
        full.append({**r, "branches": keys, "bindings": [m["frame"] for m in new]})
    if expected != set(menu) or len(cuts) != len(full):
        raise ValueError("missing observation")
    return full, options


def groups(data):
    for family in PANELS:
        group = [r for r in data if r["type"] == family]
        yield family, [r for r in group if r["view"] != "clean"]
        for view in ("cue", "neutral", "clean"):
            yield family + "_" + view, [r for r in group if r["view"] == view]
    for kind in (*BLIND, "two", "guard"):
        yield kind, [r for r in data if r["type"] == kind]
    yield "authored", [r for r in data if r["type"] in BLIND]


def predictions(r, bank, method):
    if method == "direct":
        return r["bindings"]
    if method == "old":
        return [bank[k]["frames"].get("q64") for k in r["branches"]["old"]]
    out = []
    for k, b in zip(r["branches"]["new"], r["bindings"], strict=True):
        opts = bank[k]
        f = opts["frames"].get(
            "q64" if method in ("sign", "sign_roles", "bound") else method
        )
        if method == "bound":
            f = b if b in opts["offered"] else None
        elif f and method in ("sign", "sign_roles"):
            f = dict(f, negative=b["negative"])
            if method == "sign_roles":
                f = dict(f, actor=b["actor"], recipient=b["recipient"])
            if f not in opts["offered"]:
                f = None
        out.append(f)
    return out


def measure(r, bank, method):
    fs = predictions(r, bank, method)
    target = r["facts"]
    ids = (
        r["branches"]["old" if method == "old" else "new"] if method != "direct" else []
    )
    count = sum(bool(f) for f in fs)
    v = {
        "exact": int(fs == target),
        "n": 1,
        "emitted": count,
        "missing_slots": max(0, len(target) - count),
        "no_output": int(not count),
        "unsupported": len(fs) - count,
        "false_alarm": int(not target and count > 0),
        "queries": len(ids),
        "feedback": sum(bool(bank[k]["offered"]) for k in ids)
        * (9 if method == "stock" else 29),
    }
    if len(target) == 1:
        f = fs[0] if len(fs) == 1 and fs[0] else {}
        for field in ("negative", "verb", "count", "item"):
            v[field] = int(f.get(field) == target[0][field])
        v["direction"] = int(
            all(f.get(field) == target[0][field] for field in ("actor", "recipient"))
        )
    return v


def paired(group, first, second):
    counts = [[0, 0, 0] for _ in range(16)]
    wins = losses = 0
    for r in group:
        x, y = first(r), second(r)
        block = counts[r["block"]]
        block[0] += x
        block[1] += y
        block[2] += 1
        wins += x < y
        losses += x > y
    return {**paired_test(counts), "repairs": wins, "losses": losses}


def reversals(group, bank, arm):
    d = defaultdict(list)
    for r in group:
        d[r["block"], r["form"], r["facts"][0]["negative"], r["view"]].append(
            evaluate(r, bank, "whole", arm)
        )
    if any(len(pair) != 2 for pair in d.values()):
        raise ValueError("missing reverse")
    return {
        "pairs": len(d),
        **{
            "both_" + m: sum(all(x[m] for x in pair) for pair in d.values())
            for m in ("direction", "exact", "negative")
        },
    }


def summarize(folder):
    data, bank = record(folder)
    audit = recount(folder)
    save(folder / "recount.json", audit)
    out = {}
    paired_results = {}
    rev = {}
    for label, group in groups(data):
        whole = {arm: Counter() for arm in ARMS}
        source = {arm: Counter() for arm in BRANCHES}
        for r in group:
            for arm in ARMS:
                whole[arm].update(evaluate(r, bank, "whole", arm))
            for arm in BRANCHES:
                source[arm].update(measure(r, bank, arm))
        for arm, counts in whole.items():
            if any(counts[k] != v for k, v in audit["counts"][label][arm].items()):
                raise ValueError("whole-vector audit")
        out[label] = {"whole": whole, "source": source}
        if label not in PANELS:
            continue
        rev[label] = {arm: reversals(group, bank, arm) for arm in ARMS}
        paired_results[label] = {
            "source": paired(
                group,
                lambda r: measure(r, bank, "old")["exact"],
                lambda r: measure(r, bank, "bound")["exact"],
            )
        }
        for control in ARMS[:-1]:
            for metric in ("exact", "direction", "cue_negative"):
                g = (
                    [r for r in group if r["view"] == "cue"]
                    if metric == "cue_negative"
                    else group
                )
                field = "negative" if metric == "cue_negative" else metric
                test = paired(
                    g,
                    lambda r, a=control, f=field: evaluate(r, bank, "whole", a)[f],
                    lambda r, f=field: evaluate(r, bank, "whole", "q64b")[f],
                )
                check = audit["contrasts"][label][control][metric]
                if any(
                    test[m] != check[m]
                    for m in ("gain", "two_sided", "interval", "repairs", "losses")
                ):
                    raise ValueError("paired audit")
                paired_results[label].setdefault(control, {})[metric] = test
    vector = {}
    source = {}
    controls = ("q56", "refit", "q64")
    for label in PANELS:
        p = paired_results[label]
        clean = out[label + "_clean"]["whole"]
        for arm in controls:
            vector[label + "_" + arm] = (
                p[arm]["exact"]["pass_gain"]
                and p[arm]["direction"]["interval"][0] >= -0.02
                and clean["q64b"]["exact"] >= clean[arm]["exact"]
            )
        vector[label + "_polarity"] = p["q64"]["cue_negative"]["pass_gain"]
        source[label] = p["source"]["pass_gain"]
    singles = out["single"]["whole"]
    vector["single"] = all(
        singles["q64b"]["exact"] > singles[a]["exact"] for a in controls
    )
    for group in ("authored", "single", "dual"):
        s = out[group]["source"]
        source[group] = s["bound"]["exact"] > s["old"]["exact"]
    source["authored_stock"] = (
        out["authored"]["source"]["bound"]["exact"]
        > out["authored"]["source"]["stock"]["exact"]
    )
    for name in ("guard", "empty"):
        source[name] = not out[name]["source"]["bound"]["false_alarm"]
    replication = {}
    for f in PANELS:
        m = audit["matched"][f]["affirmative"]["negative"]
        replication[f] = m["interval"][0] > 0 and m["two_sided"] <= 0.05
    result = {
        "summary": out,
        "paired": paired_results,
        "pairs": rev,
        "vector": vector,
        "source": source,
        "replication": replication,
        "vector_pass": all(vector.values()),
        "source_pass": all(source.values()),
    }
    save(folder / "results.json", result)
    return result
