"""Q61 evaluation from frozen caption indices. No model, vectors or fitting."""

from collections import Counter, defaultdict
from functools import lru_cache
from operator import itemgetter

import numpy as np
from q55_frames import FIELDS, VALUES
from q55b_generate import parse

SEED = 610342
DRAWS = 20_000
frame = lru_cache(maxsize=16_384)(parse)
roles = itemgetter("actor", "recipient")
payload = itemgetter("count", "item")
fact = itemgetter(*FIELDS)


def _spans(values, text):
    result = []
    for s in values:
        if (
            not isinstance(s, (list, tuple))
            or len(s) != 2
            or any(type(x) is not int for x in s)
            or not 0 <= s[0] < s[1] <= len(text)
            or not text[s[0] : s[1]].strip()
            or (result and result[-1][1] > s[0])
        ):
            raise ValueError("invalid or overlapping span")
        result.append(tuple(s))
    return result


def _gold(row):
    if (
        not isinstance(row["text"], str)
        or not row["text"].strip()
        or not isinstance(row["family"], str)
        or not row["family"]
        or type(row["block"]) is not int
        or not isinstance(row["gold"], list)
        or not isinstance(row["spans"], list)
        or len(row["gold"]) != len(row["spans"])
        or len(row["gold"]) > 2
        or row["family"].startswith("dual") != (len(row["gold"]) == 2)
    ):
        raise ValueError("invalid report or event count")
    for f in row["gold"]:
        if (
            not isinstance(f, dict)
            or f.keys() != set(FIELDS)
            or type(f["negative"]) is not bool
            or type(f["count"]) is not int
            or f["actor"] == f["recipient"]
            or any(f[k] not in v for k, v in zip(FIELDS, VALUES))
        ):
            raise ValueError("invalid gold fact")
    return _spans(row["spans"], row["text"])


def _choice(slot):
    menu, i = slot["menu"], slot["index"]
    if (
        not isinstance(menu, list)
        or not all(isinstance(c, str) for c in menu)
        or len(set(menu)) != len(menu)
        or (i is not None and (type(i) is not int or not 0 <= i < len(menu)))
    ):
        raise ValueError("invalid frozen menu or selection")
    candidates = [frame(c) for c in menu]
    if None in candidates:
        raise ValueError("unparseable candidate")
    return candidates, candidates[i] if i is not None else None


def _measure(text, gold, boundaries, slots):
    """Slot i targets fact i. Surface order is never realigned by target values."""
    if not isinstance(slots, list):
        raise TypeError("expected ordered candidate lists")
    found = _spans([s["span"] for s in slots if s["span"] is not None], text)
    if found and len(found) != len(slots):
        raise ValueError("mixed vector and span inputs")
    n, k = len(gold), len(slots)
    counts = Counter(
        rows=1,
        gold=n,
        slots=k,
        matched=min(n, k),
        missed=max(n - k, 0),
        extra=max(k - n, 0),
        source_reads=len(found),
        report_reads=int(bool(slots) and not found),
        boundary_hits=len(set(boundaries) & set(found)),
        boundary_exact=int(found == boundaries and len(found) == k),
    )
    predictions = []
    for i, slot in enumerate(slots):
        menu, f = _choice(slot)
        predictions.append(f)
        counts["deferred"] += f is None
        if n == 2 and f is not None:
            if f in gold:
                counts["either"] += 1
            elif any(f[j] not in (gold[0][j], gold[1][j]) for j in FIELDS):
                counts["new_fields"] += 1
            else:
                counts["recombined"] += 1
            counts["crossed_payload"] += payload(f) not in tuple(
                map(payload, gold)
            ) and all(f[j] in (gold[0][j], gold[1][j]) for j in ("item", "count"))
        if i < n:
            g = gold[i]
            counts["offered"] += g in menu
            if f is not None:
                counts["exact_slots"] += f == g
                counts["role"] += roles(f) == roles(g)
                counts["payload"] += payload(f) == payload(g)
                counts["verb"] += f["verb"] == g["verb"]
                counts["polarity"] += f["negative"] == g["negative"]
    counts["cardinality"] = int(n == k)
    counts["exact"] = int(predictions == gold)
    counts["all_offered"] = int(n == k and counts["offered"] == n)
    counts["unordered"] = int(
        n == k
        and None not in predictions
        and Counter(map(fact, predictions)) == Counter(map(fact, gold))
    )
    return counts


def _summary(counts):
    keys = (
        "rows gold slots matched missed extra deferred cardinality exact unordered "
        "exact_slots offered all_offered role payload verb polarity source_reads "
        "report_reads boundary_hits boundary_exact either recombined new_fields "
        "crossed_payload"
    )
    result = {k: counts[k] for k in keys.split()}
    for name, denom in (("precision", "source_reads"), ("recall", "gold")):
        result["boundary_" + name] = (
            counts["boundary_hits"] / counts[denom] if counts[denom] else None
        )
    return result


def _primary(blocks):
    """Keep every view together and include ties in both sign-flip tails."""
    ids = sorted(blocks)
    if len(ids) != 16 or len({len(blocks[b]) for b in ids}) != 1:
        raise ValueError("expected 16 equally sized dual blocks")
    pairs = np.array([blocks[b] for b in ids], dtype=np.int64)
    diff = pairs[:, :, 0] - pairs[:, :, 1]
    totals = diff.sum(axis=1)
    draws = np.random.default_rng(SEED).integers(16, size=(DRAWS, 16))
    bounds = np.quantile(100 * totals[draws].sum(axis=1) / diff.size, [0.025, 0.975])
    sums = np.array([0], dtype=np.int64)
    for delta in totals:
        sums = np.concatenate((sums + delta, sums - delta))
    extreme = int((np.abs(sums) >= abs(totals.sum())).sum())
    tail = extreme / len(sums)
    return {
        "rows": diff.size,
        "learned": int(pairs[:, :, 0].sum()),
        "naive": int(pairs[:, :, 1].sum()),
        "repairs": int((diff > 0).sum()),
        "harms": int((diff < 0).sum()),
        "blocks": ids,
        "block_deltas": totals.tolist(),
        "seed": SEED,
        "draws": DRAWS,
        "difference_pp": 100 * int(totals.sum()) / diff.size,
        "interval_pp": bounds.tolist(),
        "extreme": extreme,
        "assignments": len(sums),
        "sign_flip_two_sided": tail,
        "passes": bool(bounds[0] > 0 and tail < 0.05),
    }


def score(rows, predictions):
    """Compare complete ordered dual reports and preserve each control family."""
    ids = [r["id"] for r in rows]
    if (
        not ids
        or not all(isinstance(i, str) and i for i in ids)
        or len(set(ids)) != len(ids)
        or set(ids) != predictions.keys()
    ):
        raise ValueError("missing or duplicate report")
    methods = predictions[ids[0]].keys()
    if not {"learned", "naive"} <= methods or not all(
        isinstance(m, str) and m for m in methods
    ):
        raise ValueError("missing comparator or invalid name")
    totals = {m: defaultdict(Counter) for m in sorted(methods)}
    blocks = defaultdict(list)
    for r in rows:
        gold_spans = _gold(r)
        arms = predictions[r["id"]]
        if arms.keys() != methods:
            raise ValueError("incomplete methods")
        family = r["family"]
        hits = {}
        for m, slots in arms.items():
            counts = _measure(r["text"], r["gold"], gold_spans, slots)
            totals[m][family].update(counts)
            hits[m] = counts["exact"]
        if family.startswith("dual"):
            blocks[r["block"]].append((hits["learned"], hits["naive"]))
    out = {}
    for m, families in totals.items():
        dual = sum((v for k, v in families.items() if k.startswith("dual")), Counter())
        out[m] = {
            "all": _summary(sum(families.values(), Counter())),
            "dual": _summary(dual),
            "families": {k: _summary(v) for k, v in families.items()},
        }
    return {"primary": _primary(blocks), "arms": out}
