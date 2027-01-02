"""Independent whole-report Q65e inventory audit. Publish counts only.

An event route emits at most one fact, even with two gold occurrences. Empty
menus do not establish absence. Never treat auxiliary span cuts as reports.
"""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q55_data import SIZE
from q55_frames import FIELDS, ITEMS, NUMBERS, PAST, PEOPLE
from q55_freeze import digest
from q55_generate import ROUTES, evidence
from q55b_generate import Generator, parse, phrase
from q63_predicate import AllVerbs
from q65_run import Q65E

ROOT = Q65E.root
RESULT = ROOT.parent / "q66d/inventory-history.json"


def supported(f):
    return (
        isinstance(f, dict)
        and set(f) == set(FIELDS)
        and f["actor"] in PEOPLE
        and f["recipient"] in PEOPLE
        and f["actor"] != f["recipient"]
        and f["verb"] in PAST
        and f["item"] in ITEMS
        and type(f["count"]) is int
        and f["count"] in NUMBERS
        and type(f["negative"]) is bool
    )


def score(gold, offered, pick):
    if offered:
        if (
            type(pick) is not int
            or not 0 <= pick < len(offered)
            or not all(supported(f) for f in offered)
        ):
            raise ValueError("invalid selection")
        chosen = offered[pick]
        delivered = parse(phrase(chosen, "passive"))
    elif pick is not None:
        raise ValueError("choice without a menu")
    else:
        chosen = delivered = None
    replaced = bool(chosen and len(gold) == 1 and gold[0]["verb"] not in PAST)
    return Counter(
        reports=1,
        facts=len(gold),
        representable=sum(map(supported, gold)),
        routed=int(bool(offered)),
        unrouted=int(not offered),
        offered_nine=sum(f in offered[:9] for f in gold),
        offered=sum(f in offered for f in gold),
        selected=int(chosen in gold),
        passive_literal=int(delivered in gold),
        whole_exact=int(chosen is not None and [chosen] == gold),
        wrong_despite_offer=int(any(f in offered for f in gold) and chosen not in gold),
        unsupported_verb_replaced=int(replaced),
        verb_only=int(replaced and dict(chosen, verb=gold[0]["verb"]) == gold[0]),
        false_event_on_empty=int(bool(chosen) and not gold),
        complete_supported_single=int(len(gold) == 1 and supported(gold[0])),
        missed_supported_single=int(
            len(gold) == 1 and supported(gold[0]) and chosen != gold[0]
        ),
        role_pair=int(
            any(
                chosen and all(chosen[k] == g[k] for k in ("actor", "recipient"))
                for g in gold
            )
        ),
    )


def recount(primary):
    def checked(name, expect):
        p = primary / (name + ".json")
        if sha(p) != expect:
            raise ValueError("changed " + name)
        return load(p)

    seal = load(ROOT / "seal.json")
    receipt = checked("choices", seal["receipt"])
    arm = receipt["arms"].index("q65e")
    if receipt["arms"] != seal["arms"] or receipt["variant"] != "q65e":
        raise ValueError("reader order changed")
    lists = checked("lists", receipt["lists"])
    rows = checked("panel", load(ROOT / "inventory.json")["panel"])
    menus = checked("menu", lists["menu"])
    picks = checked("picks", receipt["picks"])
    captions = checked("captions", lists["captions"])
    if menus.keys() != picks.keys() or len(menus) != lists["observations"]:
        raise ValueError("missing menu")
    counts = defaultdict(Counter)
    routes = defaultdict(Counter)
    replacements = Counter()
    gen = Generator(ROOT.parent / "weights")
    wide = AllVerbs(gen)
    # The vector stream is sorted by text digest, independently of panel order.
    ordered = sorted(rows, key=lambda r: digest(r["text"]))
    if len({r["text"] for r in rows}) != len(rows):
        raise ValueError("duplicate source report")
    files = {
        name: h
        for h, name in (
            line.split() for line in (primary / "SHA256SUMS").read_text().splitlines()
        )
    }
    for offset in range(0, len(rows), SIZE):
        path = f"vectors/source{offset}.f32"
        if sha(primary / path) != files[path]:
            raise ValueError("changed query batch")
        matrix = np.fromfile(primary / path, dtype="<f4").reshape(-1, 1024)
        for row, x in zip(ordered[offset : offset + SIZE], matrix, strict=True):
            key = digest(row["text"])
            ids = menus[key]
            if any(type(k) is not int or not 0 <= k < len(captions) for k in ids):
                raise ValueError("invalid caption")
            choices = picks[key]
            if (len(ids), len(choices)) not in [(0, 0), (29, len(seal["arms"]))]:
                raise ValueError("invalid menu width")
            route = ROUTES[int(evidence(x, gen.router).argmax())]
            if (route == "event") != bool(ids):
                raise ValueError("event route mismatch")
            offered = [captions[k] for k in ids]
            if ids and offered != [o["text"] for o in wide.propose(x)["options"]]:
                raise ValueError("offered captions differ")
            frames = [parse(c) for c in offered]
            pick = choices[arm] if choices else None
            outcome = score(row["facts"], frames, pick)
            if outcome["unsupported_verb_replaced"]:
                replacements[frames[pick]["verb"]] += 1
            for tag in ("all", row["type"]):
                counts[tag].update(outcome)
                routes[tag][route] += 1
    return {
        "counts": dict(counts),
        "routes": dict(routes),
        "replacements": replacements,
        "auxiliary_streams_excluded": len(menus) - len(rows),
    }


def validate(data):
    counts = data["counts"]
    if set(counts) != set(data["routes"]) or any(
        sum(s[key] for k, s in counts.items() if k != "all") != value
        for key, value in counts["all"].items()
    ):
        raise ValueError("incomplete type coverage")
    for tag, s in counts.items():
        if not (
            s["selected"]
            == s["passive_literal"]
            <= s["offered"]
            <= s["representable"]
            <= s["facts"]
            and s["routed"] == data["routes"][tag].get("event", 0)
            and s["reports"]
            == s["routed"] + s["unrouted"]
            == sum(data["routes"][tag].values())
        ):
            raise ValueError("inconsistent stage counts")
    published = load(ROOT / "recount.json")["counts"]
    for kind in ("request", "agenda", "single", "open"):
        tags = [kind + "_clean", kind] if kind in ("request", "agenda") else [kind]
        exact = sum(published[t]["whole"]["q65e"]["exact"] for t in tags)
        if counts[kind]["whole_exact"] != exact:
            raise ValueError("disagreement with Q65e recount")
    if set(data["replacements"]) - set(PAST):
        raise ValueError("unknown replacement")
    if (
        sum(data["replacements"].values())
        != counts["open"]["unsupported_verb_replaced"]
    ):
        raise ValueError("unaccounted replacement")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--primary", type=Path)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    if args.write and not args.primary:
        p.error("regeneration requires --primary")
    data = recount(args.primary) if args.primary else load(RESULT)
    validate(data)
    if args.write:
        save(RESULT, data)
    elif data != load(RESULT):
        raise ValueError("inventory drift")
    print(data["counts"]["all"], data["counts"]["open"], data["routes"])
