"""Q64 scoring from published menu indices. Never load a classifier to rerank."""

import json
from collections import Counter
from functools import lru_cache

from q53_data import load, save, sha
from q55_frames import fact, reference
from q55_freeze import digest
from q55b_generate import parse
from q61_sources import carrier
from q63_predicate import checked
from q64_ledger import review
from q64_panel import PANELS, PROSE, ROOT, generate
from q64_run import ARMS, frozen
from ssm_arch_reader import paired_test

READERS = ("stock", "q56", "refit", "wide", "q64")
FRESH = ("single", "dual", "empty", "open")


def record(root):
    """Check input, vocabulary, menu widths and choice alignment."""
    receipt = frozen(root, "choices")
    design = frozen(root, "design")
    lists = frozen(root, "lists")
    if receipt["arms"] != list(ARMS) or tuple(ARMS) != READERS:
        raise ValueError("unexpected readers")
    for file, h in (
        ("picks", receipt["picks"]),
        ("menu", lists["menu"]),
        ("cuts", design["cuts"]),
        ("captions", lists["keys"]),
    ):
        if sha(root / (file + ".json")) != h:
            raise ValueError("changed " + file)
    picks, menus, cuts, captions = [
        load(root / (name + ".json")) for name in ("picks", "menu", "cuts", "captions")
    ]
    if (
        set(menus) != set(picks)
        or len(picks) != design["keys"]
        or sorted(set(captions), key=digest) != captions
    ):
        raise ValueError("unmatched data")
    parsed = lru_cache(maxsize=None)(parse)
    bank = {}
    for k, m in menus.items():
        if m:
            opts = [{"text": captions[i], "frame": parsed(captions[i])} for i in m]
            checked(opts)
            if (
                len(m) != 29
                or len(picks[k]) != len(ARMS)
                or picks[k][0] >= 9
                or any(type(i) is not int or not 0 <= i < 29 for i in picks[k])
            ):
                raise ValueError("wrong menu")
        elif picks[k]:
            raise ValueError("invalid non-event")
        bank[k] = {
            "offered": [parsed(captions[i]) for i in m],
            "frames": {a: parsed(captions[m[j]]) for a, j in zip(ARMS, picks[k])},
        }
    inputs = list(generate())
    if (
        sha(PROSE) != design["prose"]
        or digest(json.dumps(inputs, sort_keys=True))
        != load(ROOT / "labels.json")["rows"]
    ):
        raise ValueError("changed answers")
    rows = []
    for r in inputs:
        text = r["text"]
        c = cuts[r["id"]]
        branches = {
            "whole": [digest(text)],
            **{
                tag: [digest(carrier(text, *interval)) for interval in c[tag]]
                for tag in ("boundary", "accepted")
            },
        }
        rows.append({**r, "branches": branches})
    if digest("\n".join(r["text"] for r in rows)) != design["reports"]:
        raise ValueError("source drift")
    return rows, bank


def groups(rows):
    for panel in PANELS:
        p = [r for r in rows if r["type"] == panel]
        yield panel, [r for r in p if r["noise"] != "clean"]
        yield panel + "_clean", [r for r in p if r["noise"] == "clean"]
    for typ in (*FRESH, "literal"):
        yield typ, [r for r in rows if r["type"] == typ]
    yield "authored", [r for r in rows if r["type"] in FRESH]
    training = load(ROOT.parent / "q63/panel.json")
    dyads = {frozenset((r["gold"]["actor"], r["gold"]["recipient"])) for r in training}
    old = [fact(r) for r in reference()]
    yield (
        "screened_singles",
        [
            r
            for r in rows
            if r["type"] == "single"
            and frozenset([r["facts"][0]["actor"], r["facts"][0]["recipient"]])
            not in dyads
            and r["facts"][0] not in old
        ],
    )


def evaluate(r, bank, branch, arm):
    ids = r["branches"][branch]
    frames = [bank[k]["frames"].get(arm) for k in ids]
    target = r["facts"]
    width = 9 if arm == "stock" else 29
    # Do not credit a missed source slot or an unparsed extra slot as an
    # exact report. A non-event *whole* route emits no transfer proposal.
    if branch == "whole" and frames == [None]:
        frames = []
    same = len(target) == len(frames)
    offered = len(ids) == len(target) and all(
        g in bank[k]["offered"][:width] for g, k in zip(target, ids)
    )
    calls = sum(bool(bank[k]["offered"]) for k in ids)
    c = {
        "n": 1,
        "queries": len(ids),
        "feedback": width * calls,
        "offered": int(bool(target) and offered),
        "exact": int(target == frames),
        "returned": sum(f is not None for f in frames),
        "false_alarm": int(not target and any(frames)),
    }
    if len(target) == 1:
        f = frames[0] if same and frames[0] else {}
        g = target[0]
        c["direction"] = int(all(f.get(k) == g[k] for k in ("actor", "recipient")))
        for k in ("verb", "negative", "count", "item"):
            c[k] = int(f.get(k) == g[k])
        c["only_verb"] = int(bool(f) and f != g and dict(f, verb=g["verb"]) == g)
        c["reversed"] = int(
            f.get("actor") == g["recipient"] and f.get("recipient") == g["actor"]
        )
    return c


def compare(rset, bank):
    out = {}
    for arm in READERS[:-1]:
        result = {}
        for metric in ("exact", "direction"):
            counts = [[0, 0, 0] for _ in range(16)]
            gains = losses = 0
            for r in rset:
                a, b = [
                    evaluate(r, bank, "whole", model)[metric] for model in (arm, "q64")
                ]
                totals = counts[r["block"]]
                totals[0] += a
                totals[1] += b
                totals[2] += 1
                gains += b > a
                losses += a > b
            result[metric] = {**paired_test(counts), "repairs": gains, "losses": losses}
        out[arm] = result
    return out


def switches(rows, bank):
    counts = {}
    for a in ("q56", "wide", "q64"):
        pairs = {}
        signs = {}
        for r in rows:
            b, f, neg, flip, noise = r["id"].split("-")[1:]
            pred = bank[digest(r["text"])]["frames"].get(a)
            pairs.setdefault((b, f, neg, noise), []).append(
                evaluate(r, bank, "whole", a)
            )
            signs.setdefault((b, f, neg, flip), []).append(pred)
        if any(len(p) != 2 for p in (*pairs.values(), *signs.values())):
            raise ValueError("incomplete reversals")
        counts[a] = {
            "pairs": len(pairs),
            "both": sum(all(v["exact"] for v in p) for p in pairs.values()),
            "both_direction": sum(
                all(v["direction"] for v in p) for p in pairs.values()
            ),
            "both_reversed": sum(all(v["reversed"] for v in p) for p in pairs.values()),
            "sign_changes": sum(p != q for p, q in signs.values()),
        }
    return counts


def summarize(root):
    rows, bank = record(root)
    totals = {}
    contrasts = {}
    pairs = {}
    for name, group in groups(rows):
        totals[name] = {}
        for branch in ("whole", "boundary", "accepted"):
            scores = {}
            for arm in READERS:
                counts = Counter()
                for r in group:
                    counts.update(evaluate(r, bank, branch, arm))
                scores[arm] = dict(counts)
            totals[name][branch] = scores
        if name in PANELS:
            contrasts[name] = compare(group, bank)
            pairs[name] = switches(group, bank)
    gates = {}
    for name in PANELS:
        clean = totals[name + "_clean"]["whole"]
        gates[name] = {
            arm: bool(
                res["exact"]["pass_gain"]
                and res["direction"]["interval"][0] >= -0.02
                and clean["q64"]["exact"] >= clean[arm]["exact"]
            )
            for arm, res in contrasts[name].items()
        }
    singles = totals["single"]["whole"]
    gates["single"] = {
        arm: singles["q64"]["exact"] > singles[arm]["exact"] for arm in READERS[:-1]
    }
    gate = all(group[arm] for group in gates.values() for arm in ("q56", "refit"))
    literal = {}
    for arm in READERS:
        c = Counter()
        for r in rows:
            if r["type"] == "literal":
                frame = bank[digest(r["text"])]["frames"].get(arm)
                match = review(r["text"], [frame])["source_match"]
                if match != (r["facts"] == [frame]):
                    raise ValueError("wrong source match")
                c["source_match"] += match
                c["accepted_quote"] += review('"' + r["text"] + '"', [frame])[
                    "source_match"
                ]
        literal[arm] = dict(c)
    results = {
        "summary": totals,
        "gates": gates,
        "primary_pass": gate,
        "contrasts": contrasts,
        "literal": literal,
        "pairs": pairs,
    }
    save(root / "results.json", results)
    return results
