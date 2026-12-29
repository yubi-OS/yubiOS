"""Aggregate the opportunity cost of retaining the first Q56 sender in Q65b.

Only sealed decisions are compared. Correct answers set ceilings after selection,
never alternative picks. The switch counts are associations, not ablations of
a single score. In particular Q65b also changed its predicate and role terms.
"""

from collections import Counter, defaultdict
from pathlib import Path

from q53_data import save, sha
from q55_freeze import digest
from q65_panel import FAMILIES
from q65_run import Q65B
from q65_score import record

PAIRS = (
    ("stock", "q65_nine"),
    ("stock", "nine"),
    ("q65_nine", "nine"),
    ("q56", "q65b"),
    ("q65", "q65b"),
    ("nine", "q65b"),
)


def cohorts(row):
    """Only whole reports with one target have a unique sender to score."""
    if row["type"] in FAMILIES:
        clean = row["view"] == "clean"
        yield "clean" if clean else "competition"
        yield row["type"] + ("_clean" if clean else "")
        if not clean:
            yield "new_dyads" if row["new_dyad"] else "reused_dyads"
    elif row["type"] == "single":
        yield "single"
        yield "single_competition" if row["competition"] else "single_clean"


def direction(frame):
    return frame["actor"], frame["recipient"]


def opportunity(rows):
    """Partition the three nested offer sets and the residual selection errors."""
    c = Counter(no_menu=0)
    for gold, bank in rows:
        offered = bank["offered"]
        c["n"] += 1
        if not offered:
            c["no_menu"] += 1
            continue
        picks = bank["frames"]
        base = picks["stock"]
        if direction(picks["nine"]) != direction(base):
            raise ValueError("Q65b narrow sender drift")
        narrow = gold in offered[:9]
        wide = gold in offered
        correct_role = direction(base) == direction(gold)
        allowed = narrow and gold["actor"] == base["actor"]
        old = picks["q65_nine"] == gold
        new = picks["nine"] == gold
        if (new and not allowed) or (old and not narrow):
            raise ValueError("credited an ineligible selection")
        c.update(
            menus=1,
            stock_role=int(correct_role),
            offered_29=int(wide),
            offered_9=int(narrow),
            eligible_9=int(allowed),
            absent_29=int(not wide),
            wide_only=int(wide and not narrow),
            blocked_9=int(narrow and not allowed),
            blocked_q65_hits=int(old and not allowed),
            blocked_recovered_29=int(narrow and not allowed and picks["q65b"] == gold),
            eligible_misses=int(allowed and not new),
            eligible_losses=int(allowed and old and not new),
            eligible_repairs=int(new and not old),
            narrow_hits=int(new),
        )
    if c["n"] != sum(
        c[k]
        for k in (
            "no_menu",
            "absent_29",
            "wide_only",
            "blocked_9",
            "eligible_misses",
            "narrow_hits",
        )
    ):
        raise ValueError("offer partition drift")
    return c


def changes(rows, before, after):
    """Count changed facts once, even for simultaneous role, verb and sign edits."""
    counts = Counter(before=0, after=0, switches=0, repairs=0, losses=0)
    edits = defaultdict(Counter)
    for gold, bank in rows:
        if not bank["offered"]:
            continue
        a, b = (bank["frames"][arm] for arm in (before, after))
        hit_a, hit_b = a == gold, b == gold
        counts.update(before=int(hit_a), after=int(hit_b))
        fields = []
        for field, x, y, truth in (
            ("role", direction(a), direction(b), direction(gold)),
            ("verb", a["verb"], b["verb"], gold["verb"]),
            ("polarity", a["negative"], b["negative"], gold["negative"]),
        ):
            if x != y:
                fields.append(field)
            counts[field + "_switches"] += int(x != y)
            counts[field + "_repairs"] += int(x != truth and y == truth)
            counts[field + "_losses"] += int(x == truth and y != truth)
        if a == b:
            continue
        if not fields or a["count"] != b["count"] or a["item"] != b["item"]:
            raise ValueError("change outside the frozen role/verb/polarity menu")
        counts.update(switches=1, repairs=int(hit_b), losses=int(hit_a))
        edits["+".join(fields)].update(
            switches=1, repairs=int(hit_b), losses=int(hit_a)
        )
    counts["gain"] = counts["after"] - counts["before"]
    if counts["gain"] != counts["repairs"] - counts["losses"]:
        raise ValueError("paired count mismatch")
    return {**counts, "edits": dict(edits)}


def summarize(rows, bank):
    groups = defaultdict(list)
    for r in rows:
        for name in cohorts(r):
            (gold,) = r["facts"]
            groups[name].append((gold, bank[digest(r["text"])]))
    report = {}
    for name, cases in groups.items():
        ceilings = opportunity(cases)
        comparisons = {a + "_to_" + b: changes(cases, a, b) for a, b in PAIRS}
        direct = comparisons["q65_nine_to_nine"]
        if (
            direct["losses"]
            != ceilings["blocked_q65_hits"] + ceilings["eligible_losses"]
            or direct["repairs"] != ceilings["eligible_repairs"]
        ):
            raise ValueError("incorrect accounting for excluded senders")
        report[name] = {"coverage": ceilings, "pairs": comparisons}
    return report


def run(folder):
    folder = Path(folder)
    rows, bank = record(folder, trial=Q65B)
    result = {
        "choices": sha(folder / "choices.json"),
        "groups": summarize(rows, bank),
    }
    save(folder / "mechanism.json", result)
    return result


if __name__ == "__main__":
    import sys

    run(sys.argv[1])
