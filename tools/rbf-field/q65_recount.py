"""Reconstruct Q65 decisions from public indices and spans, without the scorer."""

import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np
from q55_freeze import digest
from q55b_generate import parse
from q61_sources import carrier

ARMS = ("stock", "q56", "refit", "wide", "q64", "q64b", "nine", "q65")
B_ARMS = (
    "stock",
    "q56",
    "refit",
    "wide",
    "q64",
    "q64b",
    "q65_nine",
    "q65",
    "nine",
    "q65b",
)
C_ARMS = (*B_ARMS[:-2], "q65b_nine", "q65b", "nine", "q65c")
D_ARMS = (*C_ARMS[:-2], "q65c_nine", "q65c", "nine", "q65d")
E_ARMS = (*D_ARMS[:-2], "q65d_nine", "q65d", "nine", "q65e")
NARROW = ("stock", "nine", "q65_nine", "q65b_nine")
D_NARROW = (*NARROW, "q65c_nine")
E_NARROW = (*D_NARROW, "q65d_nine")
FAMILIES = ("request", "agenda")
SOURCE = ("old", "stock", "prior", "bound", "direct")
SIZES = {
    "request": 768,
    "agenda": 768,
    "guard": 128,
    "two": 128,
    "single": 64,
    "dual": 24,
    "empty": 32,
    "open": 8,
}
C_SIZES = {**SIZES, "single": 96, "dual": 16, "empty": 48}


def _paired(changes, size=32):
    """Convolve two equally likely signed changes for each whole participant pair."""
    if Counter(block for block, _, _ in changes) != {b: size for b in range(16)}:
        raise ValueError("incomplete block")
    diff = [0] * 16
    before = repairs = losses = 0
    for block, a, b in changes:
        before += a
        repairs += b > a
        losses += a > b
        diff[block] += b - a
    gain = sum(diff)
    mass = Counter({0: 1})
    for d in diff:
        following = Counter()
        for x, frequency in mass.items():
            following[x + d] += frequency
            following[x - d] += frequency
        mass = following
    tail = sum(v for x, v in mass.items() if abs(x) >= abs(gain)) / mass.total()
    draws = np.random.default_rng(50159).integers(16, size=(20000, 16))
    samples = np.asarray(diff)[draws].sum(1) / len(changes)
    interval = np.percentile(samples, [2.5, 97.5]).tolist()
    return {
        "n": len(changes),
        "before": before,
        "after": before + gain,
        "repairs": repairs,
        "losses": losses,
        "gain": gain,
        "interval": interval,
        "two_sided": tail,
        "pass_gain": interval[0] > 0 and tail <= 0.05,
    }


def _selected(menu, picks, bank, arms=ARMS):
    if not isinstance(menu, list) or not isinstance(picks, list):
        raise TypeError("invalid route")
    if not menu and not picks:
        return [], dict.fromkeys(arms)
    if len(menu) != 29 or len(set(menu)) != 29 or len(picks) != len(arms):
        raise ValueError("invalid menu or reader count")
    if any(type(j) is not int or not 0 <= j < len(bank) for j in menu):
        raise ValueError("invalid caption index")
    frames = [bank[j] for j in menu]
    # Chart references share the key bank but must never appear as offers.
    if None in frames:
        raise ValueError("unrecognized caption")
    identities = {
        (frozenset((f["actor"], f["recipient"])), f["count"], f["item"]) for f in frames
    }
    variants = {(f["actor"], f["verb"], f["negative"]) for f in frames}
    if len(identities) != 1 or len(variants) != 24:
        raise ValueError("incomplete frame menu")
    selections = {}
    narrow = E_NARROW if arms == E_ARMS else D_NARROW if arms == D_ARMS else NARROW
    for arm, index in zip(arms, picks, strict=True):
        width = 9 if arm in narrow else 29
        if type(index) is not int or not 0 <= index < width:
            raise ValueError("invalid pick for " + arm)
        selections[arm] = frames[index]
    return frames, selections


def _sources(text, cuts, lookup):
    def span(bounds):
        a, b = bounds
        if type(a) is not int or type(b) is not int or not 0 <= a < b <= len(text):
            raise ValueError("invalid span")
        return lookup(digest(carrier(text, a, b)))

    reports = {name: [] for name in SOURCE}
    for bounds in cuts["old"]:
        reports["old"].append(span(bounds)[1]["q64"])
    for trace, method in (("prior", "prior"), ("trace", "bound")):
        for mention in cuts[trace]:
            frame = mention["frame"]
            if mention["scope"] != "asserted" or frame is None:
                continue
            offered, selected = span(mention["span"])
            # A failed binding reserves its position, even when nothing was emitted.
            reports[method].append(frame if frame in offered else None)
            if trace == "trace":
                reports["direct"].append(frame)
                reports["stock"].append(selected["stock"])
    return reports


def _groups(row):
    kind = row["type"]
    if kind in FAMILIES:
        yield kind + "_" + row["view"]
        if row["view"] != "clean":
            yield kind
    else:
        yield kind
        if kind in ("single", "dual", "empty"):
            yield "authored"


def _whole(facts, selected):
    direction = (
        len(facts) == 1
        and selected is not None
        and all(selected[field] == facts[0][field] for field in ("actor", "recipient"))
    )
    return {
        "exact": int(facts == ([] if selected is None else [selected])),
        "direction": int(direction),
    }


def _report(facts, frames):
    return {
        "exact": int(frames == facts),
        "false_alarm": int(not facts and any(frames)),
    }


def _empty(arms=ARMS):
    return {
        "whole": {a: Counter() for a in arms},
        "source": {m: Counter() for m in SOURCE},
    }


def recount(folder, *, sizes=None, q65b=False, q65c=False, q65d=False, q65e=False):
    """Read exactly the locked panel, cuts, captions, menus, choices and picks."""

    if sum((q65b, q65c, q65d, q65e)) > 1:
        raise ValueError("choose one recount version")
    arms = (
        E_ARMS
        if q65e
        else D_ARMS
        if q65d
        else C_ARMS
        if q65c
        else B_ARMS
        if q65b
        else ARMS
    )
    if sizes is None:
        sizes = C_SIZES if q65c or q65d or q65e else SIZES

    def read(name):
        return (Path(folder) / (name + ".json")).read_bytes()

    rows, cuts, captions, menus, choices = (
        json.loads(read(name))
        for name in ("panel", "cuts", "captions", "menu", "choices")
    )
    raw = read("picks")
    if choices["arms"] != list(arms) or choices["picks"] != sha256(raw).hexdigest():
        raise ValueError("reader order or picks changed")
    picks = json.loads(raw)
    if (
        Counter(r["type"] for r in rows) != sizes
        or len({r["id"] for r in rows}) != len(rows)
        or len(rows) != len(cuts)
        or set(cuts) != {digest(r["text"]) for r in rows}
        or picks.keys() != menus.keys()
        or sorted(set(captions), key=digest) != captions
    ):
        raise ValueError("invalid observation inventory")
    bank = [parse(t) for t in captions]
    used = {}

    def lookup(k):
        if k not in menus:
            raise ValueError("missing observation")
        if k not in used:
            used[k] = _selected(menus[k], picks[k], bank, arms)
        return used[k]

    counts = defaultdict(lambda: _empty(arms))
    differences = defaultdict(list)
    cells = set()
    for row in rows:
        family, facts, text = row["type"], row["facts"], row["text"]
        key = digest(text)
        whole = {arm: _whole(facts, choice) for arm, choice in lookup(key)[1].items()}
        report = {
            m: _report(facts, fs) for m, fs in _sources(text, cuts[key], lookup).items()
        }
        for label in _groups(row):
            for arm, metrics in whole.items():
                counts[label]["whole"][arm].update(metrics)
            for method, metrics in report.items():
                counts[label]["source"][method].update(metrics)
        if family not in FAMILIES:
            continue
        block, view = row["block"], row["view"]
        if (
            view not in ("clean", "neutral", "cue")
            or block not in range(16)
            or row["form"] not in range(4)
            or type(row["flip"]) is not bool
            or len(facts) != 1
            or type(facts[0]["negative"]) is not bool
        ):
            raise ValueError("invalid comparison cell")
        cell = family, block, row["form"], row["flip"], facts[0]["negative"], view
        if cell in cells:
            raise ValueError("duplicate or invalid comparison cell")
        cells.add(cell)
        if q65b or q65c or q65d or q65e:
            if view == "clean":
                for arm in ("stock", "q56", "refit"):
                    differences[family, "clean", arm].append(
                        (block, whole[arm]["exact"], whole[arms[-1]]["exact"])
                    )
                differences[family, "clean", "nine"].append(
                    (block, whole["stock"]["exact"], whole["nine"]["exact"])
                )
            else:
                for field in ("exact", "direction"):
                    differences[family, "nine_stock", field].append(
                        (block, whole["stock"][field], whole["nine"][field])
                    )
                    if q65e:
                        differences[family, "nine_q65d", field].append(
                            (block, whole["q65d_nine"][field], whole["nine"][field])
                        )
                    if q65d or q65e:
                        differences[family, "nine_q65c", field].append(
                            (block, whole["q65c_nine"][field], whole["nine"][field])
                        )
        if view == "clean":
            continue
        for arm in arms[:-1]:
            for field in ("exact", "direction"):
                differences[family, arm, field].append(
                    (block, whole[arm][field], whole[arms[-1]][field])
                )
        for method in SOURCE:
            if method != "bound":
                differences[family, "source", method].append(
                    (block, report[method]["exact"], report["bound"]["exact"])
                )
    if menus.keys() != used.keys():
        raise ValueError("unused observation")
    paired = {f: defaultdict(dict) for f in FAMILIES}
    for (family, arm, field), values in differences.items():
        paired[family][arm][field] = _paired(values, 16 if arm == "clean" else 32)
    return {
        "counts": dict(counts),
        "paired": {f: dict(items) for f, items in paired.items()},
    }
