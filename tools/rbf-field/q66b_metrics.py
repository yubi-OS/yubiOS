"""Count document-local event errors and replay the two frozen Q66 source trials."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q66"
FIELDS = ("actor", "recipient", "verb", "count", "item", "negative", "day")
RELAX = {
    "sign": ("negative",),
    "time": ("day",),
    "roles": ("actor", "recipient"),
    "verb": ("verb",),
    "count": ("count",),
    "item": ("item",),
}


def counts(gold, pred, *, fields=FIELDS):
    """Score one document. Append fields such as owner and occurrence to bind them.

    Each loss is the gain in one-to-one matches after dropping just that field
    group. These diagnostic gains can overlap and miss multi-field errors.
    Repetitions beyond the first are duplicates. Only duplicate_extras exceed
    both the first occurrence and the available gold multiplicity.
    """
    fields = tuple(fields)
    if not set(FIELDS) <= set(fields) or len(set(fields)) != len(fields):
        raise ValueError("supply each Q66 field once, plus optional strict fields")

    def key(frame):
        for field in fields:
            v = frame[field]
            if isinstance(v, str) and field in FIELDS:
                v = " ".join(v.split()).casefold()
            if isinstance(v, list):
                v = tuple(v)  # e.g. a JSON occurrence span
            yield v

    g, p = (Counter(tuple(key(f)) for f in frames) for frames in (gold, pred))
    matched = (g & p).total()
    extras = p.total() - matched
    stats = {
        "documents": 1,
        "gold": g.total(),
        "proposals": p.total(),
        "matched": matched,
        "exact": int(g == p),
        "misses": g.total() - matched,
        "extras": extras,
        "duplicates": p.total() - len(p),
        "duplicate_extras": sum(max(0, n - max(1, g[k])) for k, n in p.items()),
        "false_empty": int(not g and bool(p)),
        "extras_on_nonempty": extras if g else 0,
        "mixed_docs": int(matched > 0 and extras > 0),
        "mixed_extras": extras if matched else 0,
    }

    def project(bag, drop):
        out = Counter()
        for event, n in bag.items():
            out[tuple(v for k, v in zip(fields, event) if k not in drop)] += n
        return out

    for name, drop in RELAX.items():
        relaxed = project(g, drop) & project(p, drop)
        stats["loss_" + name] = relaxed.total() - matched
    return stats


def total(rows):
    """Sum per-document counts without matching across documents."""
    aggregate = Counter()
    for row in rows:
        aggregate.update(row)
    den = aggregate["gold"] + aggregate["proposals"]
    return {**aggregate, "f1": 2 * aggregate["matched"] / den if den else None}


def replay(work):
    """Read saved choices only. The follow-up reuses both original panels."""

    def load(name):
        return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))

    source = load("source-picks")
    followup = load("followup-picks")
    groups = defaultdict(lambda: defaultdict(list))
    primary = defaultdict(lambda: defaultdict(list))
    for stem, label, gold_file in (
        ("panel", "controlled_dev", None),
        ("natural", "letters_dev", "natural-gold"),
        ("challenge", "challenge", None),
        ("letters-extra", "extra", "letters-gold"),
    ):
        labels = load(gold_file) if gold_file else None
        for row in load(stem):
            key = row["id"]
            goal = (
                [e for e in labels.pop(key) if e["status"] == "asserted"]
                if labels is not None
                else row["facts"]
            )
            family = row["collection"] if gold_file else row["family"]
            tags = [label, label + "_" + family]
            if not goal:
                tags.append(label + "_empty")
            elif not gold_file:
                denied = any(f["negative"] for f in goal)
                tags.append(label + ("_denied" if denied else "_positive"))
            saved = followup.pop(key)
            for arm in ("original", "revision"):
                stats = counts(goal, saved[arm]["frames"])
                for tag in tags:
                    groups[tag][arm].append(stats)

            if stem in ("panel", "natural"):
                picks = source.pop(key)
                if picks["returned"] != saved["original"]["frames"]:
                    raise ValueError("original Q66 predictions differ on " + key)
                tags = (
                    ["letters", family]
                    if gold_file
                    else ["controlled", "family_" + family]
                )
                if not goal and not gold_file:
                    tags.append("negative_controls")
                for arm in ("q65e", "direct", "returned"):
                    stats = counts(goal, picks[arm])
                    for tag in tags:
                        primary[tag][arm].append(stats)
        if labels:
            raise ValueError("unused letter annotations in " + gold_file)
    if source or followup:
        raise ValueError("unused Q66 predictions")

    result = {
        trial: {
            tag: {arm: total(rows) for arm, rows in arms.items()}
            for tag, arms in table.items()
        }
        for trial, table in (("source", primary), ("followup", groups))
    }
    work.mkdir(parents=True, exist_ok=True)
    path = work / "q66b-source.json"
    path.write_text(
        json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    replay(args.work)
    print(args.work / "q66b-source.json")
