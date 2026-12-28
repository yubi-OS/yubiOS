"""Source-assisted joint recall from the two already encoded standalone reports.

Only exact text keys choose the two inputs. The clock comes from the source.
Neither the proposal nor a score can substitute a caption for a missing read.
"""

from collections import Counter, defaultdict
from pathlib import Path

from q53_data import load
from q55_freeze import digest
from q60v_audit import ARMS, WIDTHS, _choices
from q60v_source import plan, read, split

CLOCKS = ("morning", "evening")


def pairs(rows):
    """Recover each ordered-by-clock pair once and verify both textual orders."""
    singles = {"solo": set(), "evening": set()}
    orders = defaultdict(list)
    for r in rows:
        text, kind = r["text"], r["kind"]
        facts = read(text)
        if facts != {c: r[c] for c in CLOCKS if r[c] is not None}:
            raise ValueError("unsupported or incorrectly labelled assertion")
        if kind in ("plan_yes", "plan_no"):
            if plan(text) != {"verb": r["plan"], "negative": kind == "plan_no"}:
                raise ValueError("proposal drift")
            continue
        clauses = split(text)
        if kind in singles:
            clock = "morning" if kind == "solo" else "evening"
            if clauses != {clock: text} or text in singles[kind]:
                raise ValueError("invalid standalone")
            singles[kind].add(text)
        elif clauses.keys() == set(CLOCKS) and kind == next(iter(clauses)) + "_first":
            orders[tuple(clauses[c] for c in CLOCKS)].append(kind)
        else:
            raise ValueError("incorrect clock order")
    if not orders or any(
        sorted(kinds) != ["evening_first", "morning_first"] for kinds in orders.values()
    ):
        raise ValueError("missing or repeated order control")
    for i, kind in enumerate(("solo", "evening")):
        if Counter(p[i] for p in orders) != dict.fromkeys(singles[kind], 1):
            raise ValueError("split does not recover the exact standalone inputs")
    return sorted(orders)


def summary(gold, predictions, matched):
    hits = [
        (m == a, e == b) for (m, e), (a, b) in zip(gold, predictions, strict=True)
    ]
    count = Counter(map(sum, hits))
    return {
        "morning": sum(m for m, _ in hits),
        "evening": sum(e for _, e in hits),
        "both": count[2],
        "one": count[1],
        "neither": count[0],
        "swapped": sum((b, a) == g for g, (a, b) in zip(gold, predictions)),
        "both_by_sign": dict(Counter(signs(g) for g, h in zip(gold, hits) if all(h))),
        "both_polarities": {
            c: sum(hits[i][k] and hits[j][k] for i, j in matched)
            for k, c in enumerate(CLOCKS)
        },
        "all_four": sum(all(hits[i]) and all(hits[j]) for i, j in matched),
    }


def signs(g):
    return "/".join("deny" if f["negative"] else "affirm" for f in g)


def polarity_pairs(clauses, gold):
    """Match on all fields except polarity and require the same voice per clock."""
    cells = defaultdict(list)
    for i, (texts, frames) in enumerate(zip(clauses, gold, strict=True)):
        key = tuple(
            (
                f["actor"],
                f["recipient"],
                f["verb"],
                f["count"],
                f["item"],
                " were " in t,
            )
            for f, t in zip(frames, texts, strict=True)
        )
        cells[key].append(i)
    for cell in cells.values():
        if len(cell) != 2 or any(
            a["negative"] == b["negative"] for a, b in zip(*(gold[i] for i in cell))
        ):
            raise ValueError("incomplete sign controls")
    return list(cells.values())


def report(folder):
    rows, menus, selected = (
        load(Path(folder) / (name + ".json")) for name in ("panel", "menu", "selected")
    )
    keys = {digest(r["text"]) for r in rows}
    clauses = pairs(rows)
    if (
        len(keys) != len(rows)
        or keys != menus.keys()
        or keys != selected.keys()
        or len(clauses) != 384
    ):
        raise ValueError("incomplete validation coverage")
    gold = []
    offered = Counter()
    predictions = {a: [] for a in ARMS}
    non_event = 0
    for texts in clauses:
        facts = tuple(read(t)[c] for c, t in zip(CLOCKS, texts, strict=True))
        gold.append(facts)
        options, picks = [], []
        for t in texts:
            key = digest(t)
            if len(menus[key]) not in (0, 13):
                raise ValueError("unexpected bank size")
            frames, pred = _choices(menus[key], selected[key])
            non_event += not frames
            options.append(frames)
            picks.append(pred)
        for n in WIDTHS:
            offered[str(n)] += all(f in opt[:n] for f, opt in zip(facts, options))
        for arm in ARMS:
            predictions[arm].append(tuple(p[arm] for p in picks))
    matched = polarity_pairs(clauses, gold)
    joint = {a: [p == g for p, g in zip(ps, gold)] for a, ps in predictions.items()}
    contrasts = {}
    for n in WIDTHS:
        a, b = joint[f"mix_{n}"], joint[f"q56_{n}"]
        contrasts[f"mix_{n}__q56_{n}"] = {
            "repairs": sum(x and not y for x, y in zip(a, b)),
            "harms": sum(y and not x for x, y in zip(a, b)),
        }
    return {
        "dual_views": 2 * len(clauses),
        "distinct_pairs": len(clauses),
        "logical_reads_per_view": 2,
        "distinct_standalone_reads": 2 * len(clauses),
        "non_event_reads": non_event,
        "sign_pairs": len(matched),
        "pairs_by_sign": dict(Counter(map(signs, gold))),
        "both_offered": dict(offered),
        "arms": {a: summary(gold, ps, matched) for a, ps in predictions.items()},
        "paired": contrasts,
    }
