"""Score already decoded frames on the fixed Q55 factorial panel.

Only the evaluator pairs rows. Flip bits select role reversal, negation,
the alternative count, and voice respectively. The six semantic fields
exclude surface voice. Edges are undirected, ledger queries directed.
"""

from collections import Counter

from q55_frames import fact
from q55_logic import solve

FLIPS = {"role": 8, "negation": 4, "count": 2, "voice": 1}
TARGETS = {"supported": 1, "contradicted": 5, "unknown": 9}


def _index(rows):
    """Validate all four factors before using a row ID to locate its neighbors."""
    index = {}
    for i, row in enumerate(rows):
        group, bits = row["id"].split("-")
        if len(bits) != 4 or set(bits) - {"0", "1"}:
            raise ValueError("bad factorial code")
        k = (group, int(bits, 2))
        if k in index:
            raise ValueError("duplicate factorial row")
        index[k] = i
    groups = {group for group, _ in index}
    if len(groups) != 16 or len(index) != 256:
        raise ValueError("require 16 complete groups of 16 rows")
    for group in groups:
        base = rows[index[group, 0]]
        other_count = rows[index[group, 2]]["count"]
        if base["count"] == other_count:
            raise ValueError("expected two distinct counts")
        for code in range(16):
            row = rows[index[group, code]]
            expected = fact(base)
            if code & 8:
                expected.update(actor=base["recipient"], recipient=base["actor"])
            expected["negative"] = bool(code & 4)
            if code & 2:
                expected["count"] = other_count
            voice = "passive" if code & 1 else "active"
            if fact(row) != expected or row["voice"] != voice:
                raise ValueError("factorial label mismatch")
    return index


def summarize(rows, decoded):
    """Return counts over all 256 rows, including failed decodes.

    A missing frame is unavailable, never a vote for unknown. Mixed count
    and voice contrasts are scored separately from the three main queries.
    Multiple rows share the same endpoints, so these are dependent counts.
    """
    if len(rows) != len(decoded):
        raise ValueError("one decoding per row required")
    index = _index(rows)
    gold = [fact(r) for r in rows]
    frames = [fact(d) if d is not None else None for d in decoded]
    exact = [p == t for p, t in zip(frames, gold, strict=True)]
    edges = {}
    for name, mask in FLIPS.items():
        counts = Counter(
            exact[i] + exact[index[group, code ^ mask]]
            for (group, code), i in index.items()
            if not code & mask
        )
        edges[name] = {
            "n": counts.total(),
            "both_exact": counts[2],
            "one_exact": counts[1],
            "neither_exact": counts[0],
        }

    def query(i, j, expected):
        if solve([gold[i]], gold[j])["prediction"] != expected:
            raise ValueError("original frames violate the intended query")
        if frames[i] is None or frames[j] is None:
            return "unavailable"
        return solve([frames[i]], frames[j])["prediction"]

    labels = (*TARGETS, "unavailable")
    confusion = {label: dict.fromkeys(labels, 0) for label in TARGETS}
    backing = dict.fromkeys(TARGETS, 0)
    quantity = {k: dict.fromkeys(labels, 0) for k in ("contradicted", "unknown")}
    complete = both = 0
    for (group, code), i in index.items():
        right = {}
        for label, mask in TARGETS.items():
            j = index[group, code ^ mask]
            pred = query(i, j, label)
            confusion[label][pred] += 1
            right[label] = pred == label
            backing[label] += int(right[label] and exact[i] and exact[j])
        complete += int(all(right.values()))
        both += int(right["contradicted"] and right["unknown"])
        # The premise n != a leaves n != b open, unlike n = a versus n = b.
        label = "unknown" if gold[i]["negative"] else "contradicted"
        quantity[label][query(i, index[group, code ^ 3], label)] += 1

    by_label = {k: counts[k] for k, counts in confusion.items()}
    correct = sum(by_label.values())
    return {
        "n": len(rows),
        "decoded": sum(d is not None for d in frames),
        "exact": sum(exact),
        "edges": edges,
        "judgments": {
            "n": len(rows) * len(TARGETS),
            "per_label": len(rows),
            "correct": correct,
            "by_label": by_label,
            "complete_triplets": complete,
            "conflict_and_unknown": both,
            "unavailable": sum(c["unavailable"] for c in confusion.values()),
            "correct_with_both_frames_exact": sum(backing.values()),
            "correct_with_frame_error": correct - sum(backing.values()),
            "confusion": confusion,
        },
        "count_and_voice_control": {
            "n": len(rows),
            "correct": sum(c[k] for k, c in quantity.items()),
            "confusion": quantity,
        },
    }
