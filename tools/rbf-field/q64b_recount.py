"""Independent Q64b whole-vector and fixed-menu audit using only saved choices.

The shared caption parser supplies structured facts. No primary scoring functions,
model outputs beyond the indices, or published result counts enter this calculation.
"""

import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np
from q55b_generate import parse
from q64b_panel import rows

READERS = ("stock", "q56", "refit", "wide", "q64", "q64b")
FAMILIES = ("never", "not")
BLIND = ("single", "dual", "empty", "open")


def _paired(changes, per_block):
    """Exact discrete convolution and a bootstrap of *whole* participant pairs."""
    if len(changes) != 16 * per_block or Counter(i for i, _, _ in changes) != {
        i: per_block for i in range(16)
    }:
        raise ValueError("incomplete dyad")
    diff = [0] * 16
    before = repairs = losses = 0
    for i, a, b in changes:
        before += a
        repairs += b > a
        losses += a > b
        diff[i] += b - a
    gain = repairs - losses
    # Transform every dyad into two point masses, preserving ties and zeros.
    mass = Counter({0: 1})
    for d in diff:
        step = Counter()
        for x, k in mass.items():
            step[x + d] += k
            step[x - d] += k
        mass = step
    tail = sum(k for x, k in mass.items() if abs(x) >= abs(gain)) / mass.total()
    # Reproduce the registered draws without using the primary test function.
    draws = np.random.default_rng(50159).integers(16, size=(20000, 16))
    totals = np.asarray(diff)[draws].sum(axis=1)
    ci = np.percentile(totals / len(changes), [2.5, 97.5])
    return {
        "n": len(changes),
        "before": before,
        "after": before + gain,
        "repairs": repairs,
        "losses": losses,
        "gain": gain,
        "two_sided": tail,
        "interval": ci.tolist(),
    }


def _select(menu, picks, bank):
    """Enforce the shipped width, full frame coverage and sign-only change."""
    if (len(menu), len(picks)) not in ((0, 0), (29, 6)):
        raise ValueError("wrong menu or reader count")
    if not menu:
        return [], [{} for _ in READERS]
    if len(set(menu)) != 29 or any(
        type(i) is not int or not 0 <= i < len(bank) or bank[i] is None for i in menu
    ):
        raise ValueError("invalid caption index")
    offered = [bank[i] for i in menu]
    fixed = {
        (frozenset((g["actor"], g["recipient"])), g["count"], g["item"])
        for g in offered
    }
    variants = {(g["actor"], g["verb"], g["negative"]) for g in offered}
    if len(fixed) != 1 or len(variants) != 24:
        raise ValueError("broken polarity or role menu")
    if any(
        type(i) is not int or not 0 <= i < (29 if j else 9) for j, i in enumerate(picks)
    ):
        raise ValueError("choice outside reader width")
    selected = [offered[i] for i in picks]
    old, new = selected[-2:]
    if dict(old, negative=new["negative"]) != new:
        raise ValueError("Q64b changed a field besides polarity")
    return offered, selected


def _measure(target, selected, choices):
    c = {
        "n": 1,
        "returned": int(bool(selected)),
        "exact": int(target == ([selected] if selected else [])),
        "offered": int(len(target) == 1 and target[0] in choices),
        "false_alarm": int(not target and bool(selected)),
        "feedback": len(choices),
    }
    if len(target) == 1:
        g = target[0]
        c["direction"] = int(
            (g["actor"], g["recipient"])
            == (selected.get("actor"), selected.get("recipient"))
        )
        for f in ("negative", "count", "item", "verb"):
            c[f] = int(g[f] == selected.get(f))
    return c


def recount(folder) -> dict:
    """Evaluate whole reports. Span menus may share the bank but never enter counts."""
    menus, texts, picks, matched = (
        json.loads((Path(folder) / (name + ".json")).read_text(encoding="utf-8"))
        for name in ("menu", "captions", "picks", "matched")
    )
    if menus.keys() != picks.keys() or len(set(texts)) != len(texts):
        raise ValueError("inconsistent archive")
    bank = [parse(s) for s in texts]
    counts = {}
    contrasts, fixed = defaultdict(list), defaultdict(list)
    seen, cues = set(), set()
    for r in rows():
        key = sha256(r["text"].encode()).hexdigest()
        if key in seen or key not in menus:
            raise ValueError("duplicate or missing observation")
        seen.add(key)
        menu, selected = _select(menus[key], picks[key], bank)
        target, family, view = r["facts"], r["type"], r.get("view")
        groups = [family] if not view else [family + "_" + view]
        if family in BLIND:
            groups.append("authored")
        scores = {
            arm: _measure(target, choice, menu if i else menu[:9])
            for i, (arm, choice) in enumerate(zip(READERS, selected, strict=True))
        }
        if view in ("cue", "neutral"):
            groups.append(family)
            block = r["block"]
            for arm in READERS[:-1]:
                for m in ("exact", "direction", "negative"):
                    pair = block, scores[arm][m], scores["q64b"][m]
                    contrasts[family, arm, m].append(pair)
                    if view == "cue" and m == "negative":
                        contrasts[family, arm, "cue_negative"].append(pair)
            if view == "cue":
                cues.add(key)
                if key not in matched:
                    raise ValueError("missing fixed-menu observation")
                i = matched[key]
                if (menu and (type(i) is not int or not 0 <= i < len(menu))) or (
                    not menu and i is not None
                ):
                    raise ValueError("invalid fixed-menu choice")
                # Null routes stay in both denominators, even if the neutral
                # report could generate a menu of its own.
                edited = _measure(target, menu[i] if menu else {}, menu)
                sign = "denied" if target[0]["negative"] else "affirmative"
                for m in ("negative", "exact", "direction"):
                    fixed[family, sign, m].append((block, scores["q64"][m], edited[m]))
        for group in groups:
            if group not in counts:
                counts[group] = {a: Counter() for a in READERS}
            for arm, result in scores.items():
                counts[group][arm].update(result)
    if cues != set(matched) or len(cues) != 512 or len(seen) != 1872:
        raise ValueError("unexpected fixed-menu or source roster")
    return {
        "counts": counts,
        "contrasts": {
            f: {
                a: {
                    m: _paired(contrasts[f, a, m], 16 if m == "cue_negative" else 32)
                    for m in ("exact", "direction", "negative", "cue_negative")
                }
                for a in READERS[:-1]
            }
            for f in FAMILIES
        },
        "matched": {
            f: {
                sign: {
                    m: _paired(fixed[f, sign, m], 8)
                    for m in ("negative", "exact", "direction")
                }
                for sign in ("affirmative", "denied")
            }
            for f in FAMILIES
        },
    }
