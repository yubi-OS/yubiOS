"""Retrospective day/count sensitivity upstream of the selector. No Q66b training."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q55_frames import NUMBERS, PAST, VALUES
from q55_generate import evidence
from q55b_generate import Generator, parse
from q63_predicate import AllVerbs
from q64_run import menu
from q66_switch import matrix
from q66b_probe import OLD, edits, requests


def fingerprint(captions):
    return hashlib.sha256(
        json.dumps(captions, separators=(",", ":")).encode()
    ).hexdigest()


def compress(captions, ranking):
    """Verify that the 29 offers cover exactly one count × item × pair, with all 24 bindings."""
    if not captions:
        return None
    frames = [parse(c) for c in captions]
    if len(captions) != 29 or not all(frames) or sorted(ranking) != list(NUMBERS):
        raise ValueError("malformed count prediction")
    f = frames[0]
    a, b = f["actor"], f["recipient"]
    expected = {
        (x, y, v, s, ranking[0], f["item"])
        for x, y in ((a, b), (b, a))
        for v in PAST
        for s in (False, True)
    }
    if expected != {
        (g["actor"], g["recipient"], g["verb"], g["negative"], g["count"], g["item"])
        for g in frames
    }:
        raise ValueError("invalid generator support")
    return [ranking, sorted([a, b]), f["item"], fingerprint(captions)]


def predict(work, weights, original):
    # Use no row IDs, labels, dates, alternate queries or reference clocks in inference.
    import torch

    torch.set_num_threads(1)
    text = work / "dayprobe.json"
    stream = work / "dayprobe.f32"
    strings = load(text)
    vectors = matrix(stream, len(strings))
    base = Generator(weights)
    gen = AllVerbs(base)
    start = sum(map(len, VALUES[:3]))

    def infer(x):
        scores = evidence(x, base.revised)[start : start + len(NUMBERS)]
        order = [NUMBERS[i] for i in np.argsort(-scores, kind="stable")]
        return compress(menu(gen, x), order)

    outputs = [infer(x) for x in vectors]
    reference = original / "sources.f32"
    if sha(reference) != load(OLD / "receipts.json")["files"]["sources.f32"]:
        raise ValueError("Q66 input drift")
    old = matrix(reference, len(load(OLD / "sources.json")))
    fresh = dict(zip(strings, vectors, strict=True))
    previous = {}
    for i, tag, s, _, _ in edits():
        if tag == "original":
            previous[str(i)] = [infer(old[i]), float(np.max(np.abs(fresh[s] - old[i])))]

    save(
        work / "rankings.json",
        {
            "encoder": "@cf/baai/bge-m3",
            "pooling": "cls",
            "inputs": {
                f.name: sha(f)
                for f in (text, stream, weights / "roles.npz", weights / "event.npz")
            },
            "columns": ["count_rank", "participants", "item", "menu_sha256"],
            "rows": outputs,
            "archived": previous,
            "original_f32": sha(reference),
        },
    )


def read(work):
    stream = work / "rankings.json"
    d = load(stream)
    texts = requests()
    wire = (
        json.dumps(texts, ensure_ascii=False, separators=(",", ":")) + "\n"
    ).encode()
    if hashlib.sha256(wire).hexdigest() != d["inputs"]["dayprobe.json"]:
        raise ValueError("regenerated input order differs")
    if (work / "dayprobe.f32").exists() and sha(work / "dayprobe.f32") != d["inputs"][
        "dayprobe.f32"
    ]:
        raise ValueError("input vectors changed")
    rows = dict(zip(texts, d["rows"], strict=True))
    for row in rows.values():
        if row is not None and (
            sorted(row[0]) != list(NUMBERS) or len(set(row[1])) != 2
        ):
            raise ValueError("invalid ranking")
    return rows


def tally(work):
    rows = read(work)
    data = load(work / "rankings.json")
    if data["original_f32"] != load(OLD / "receipts.json")["files"]["sources.f32"]:
        raise ValueError("wrong archive")
    changes = []
    original_max = 0.0
    old_menus = load(OLD / "menu.json")
    picks = load(OLD / "picks.json")
    labels = load(OLD / "gold.json")
    groups = defaultdict(Counter)
    tests = defaultdict(dict)
    archive = Counter()
    strata = defaultdict(Counter)
    misses = set()
    rank_hist = Counter()
    for i, tag, s, f, day in edits():
        group = groups[tag]
        group["n"] += 1
        n = f["count"]
        row = rows[s]
        tests[i][tag] = row[0][0] if row else None
        if not row:
            group["unrouted"] += 1
            continue
        order, names, item, h = row
        other = names == sorted([f["actor"], f["recipient"]]) and item == f["item"]
        group.update(
            count=int(order[0] == n),
            top2=int(n in order[:2]),
            offer=int(other and order[0] == n),
            wrong_as_day=int(day != n and day == order[0]),
            wrong_item=int(item != f["item"]),
            wrong_pair=int(names != sorted([f["actor"], f["recipient"]])),
        )
        if tag != "original":
            continue
        archived, drift = data["archived"][str(i)]
        original_max = max(original_max, drift)
        if h != archived[-1]:
            changes.append(i)
        archive.update(
            identical_vector=int(drift == 0),
            same_support=int(row[1:3] == archived[1:3] and row[0][0] == archived[0][0]),
            same_ranking=int(row[0] == archived[0]),
        )
        order, names, item, _ = archived
        other = names == sorted([f["actor"], f["recipient"]]) and item == f["item"]
        offer = [parse(x) for x in old_menus[i]]
        if compress(old_menus[i], order) != archived or (f in offer) != (
            other and order[0] == n
        ):
            raise ValueError("menu mismatch")
        best = offer[picks[i]["indices"]["q65e_29"]]
        changed = dict(best, count=n) == f and best != f
        archive.update(
            confirmed_menus=1,
            correct=int(best == f),
            oracle_repairs=int(changed),
            top2_oracle_repairs=int(changed and order[1] == n),
            right_then_day=int(order[:2] == [n, day]),
            day_then_right=int(order[:2] == [day, n]),
        )
        stratum = "equal" if day == n else "different" if day in NUMBERS else "outside"
        strata[stratum].update(n=1, missing=int(f not in offer))
        rank_hist[str(order.index(n) + 1)] += 1
        if f not in offer:
            misses.add(labels[i]["block"])
    if archive["confirmed_menus"] != 384:
        raise ValueError("missing original prediction")
    pairs = defaultdict(Counter)
    affected = defaultdict(set)
    for i, outputs in tests.items():
        r = labels[i]
        original = r["fact"]["count"]
        block = r["block"]
        if int(r["day"][-2:]) != 24:
            before, after = outputs["original"], outputs["day24"]
            pairs["shift_to_24"].update(
                n=1,
                repair=int(before != original == after),
                loss=int(before == original != after),
            )
        if r["group"] != "dated":
            continue
        for n in (3, 7):
            a, b = outputs[f"c{n}d4"], outputs[f"c{n}d9"]
            pairs["day_4_to_9"].update(
                n=1,
                changed=int(a != b),
                both_correct=int(a == b == n),
                followed_both_days=int(a == 4 and b == 9),
                repaired=int(a != n == b),
                lost=int(a == n != b),
            )
            if a != b:
                affected["day_4_to_9"].add(block)
        for d in (4, 9, 24):
            a, b = outputs[f"c3d{d}"], outputs[f"c7d{d}"]
            pairs[f"quantity_on_{d}"].update(
                n=1,
                both_correct=int(a == 3 and b == 7),
                both_day=int(a == b == d),
                unchanged=int(a == b),
            )
            if (a, b) != (3, 7):
                affected[f"quantity_on_{d}"].add(block)
    return {
        "groups": groups,
        "paired": pairs,
        "dyads_with_day_change_or_count_pair_failure": {
            k: len(v) for k, v in affected.items()
        },
        "historical": archive,
        "menu_drift_zero_based": changes,
        "max_coordinate_drift": original_max,
        "original_quantity_rank": rank_hist,
        "day_strata": strata,
        "missing_blocks": sorted(misses, key=int),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument(
        "--weights",
        type=Path,
        help="Rebuild generator predictions from private vectors",
    )
    p.add_argument("--original", type=Path, help="Unpacked Q66 numerical inputs")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if a.weights:
        if not a.original or a.check:
            p.error(
                "regenerate in scratch with --weights and --original, use --check separately"
            )
        predict(a.work, a.weights, a.original)
    result = tally(a.work)
    name = a.work / "counts.json"
    if a.check:
        if load(name) != result:
            raise ValueError("count diagnostic drift")
    else:
        save(name, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
