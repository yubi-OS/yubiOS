"""Independent Q63 audit of competing reports using only captions and indices.

Each comparison uses the entire paired panel, including absent answers and
deferrals. No vectors, scores, generator, or stored result totals are read.
"""

import json
from collections import Counter, defaultdict
from pathlib import Path

from q55_freeze import digest
from q55b_generate import parse

COMPARISONS = (
    ("q62b_13", "q56_13"),
    ("q62b_13", "matched_13"),
    ("q63_29", "q62b_13"),
    ("q63_29", "q62b_29"),
    ("q63_29", "matched_29"),
    ("q63_29", "q56_29"),
)


def _read(folder):
    def read(name):
        return json.loads((Path(folder) / (name + ".json")).read_text(encoding="utf-8"))

    rows, captions, menus, picks = map(read, ("panel", "captions", "menu", "picks"))
    ids = {digest(r["text"]) for r in rows}
    if not ids or len(ids) != len(rows) or ids != menus.keys() or ids != picks.keys():
        raise ValueError("mismatched or duplicate reports")
    bank = [parse(c) for c in captions]
    if None in bank or len(set(captions)) != len(bank):
        raise ValueError("invalid caption bank")
    arms = next(iter(picks.values())).keys()
    if not arms or not all(a.endswith(("_13", "_29")) for a in arms):
        raise ValueError("unknown arm width")
    for row in rows:
        key = digest(row["text"])
        menu, choices = menus[key], picks[key]
        if (
            choices.keys() != arms
            or len(menu) not in (0, 29)
            or any(type(i) is not int or not 0 <= i < len(bank) for i in menu)
            or len(menu) != len(set(menu))
        ):
            raise ValueError("invalid menu or arms")
        if row["noise"] not in ("clean", "yes", "no"):
            raise ValueError("unknown proposal sign")
        frames = [bank[i] for i in menu]
        for arm, i in choices.items():
            candidates = frames[: int(arm[-2:])]
            if candidates:
                if type(i) is not int or not 0 <= i < len(candidates):
                    raise ValueError("selection outside arm width")
                chosen = candidates[i]
            elif i is not None:
                raise ValueError("selection on empty list")
            else:
                chosen = {}
            if row["noise"] == "clean":
                continue
            gold = row["gold"]
            hits = {
                "fact": int(chosen == gold),
                "direction": int(
                    (chosen.get("actor"), chosen.get("recipient"))
                    == (gold["actor"], gold["recipient"])
                ),
                "verb": int(chosen.get("verb") == gold["verb"]),
                "polarity": int(chosen.get("negative") == gold["negative"]),
                "offered": int(gold in candidates),
            }
            yield row["panel"], row["block"], arm, hits


def recount(folder):
    """Return competing hit counts per panel and arm at its own list width."""
    totals = {}
    for panel, _, arm, hits in _read(folder):
        totals.setdefault(panel, {}).setdefault(arm, Counter()).update(hits)
    return totals


def _tail(deltas):
    """Count assignments of both signs to each block, including all ties."""
    if len(deltas) != 16:
        raise ValueError("expected 16 blocks")
    threshold = abs(sum(deltas))
    counts = Counter({0: 1})
    for d in deltas:
        updated = Counter()
        for total, n in counts.items():
            updated[total + d] += n
            updated[total - d] += n
        counts = updated
    return sum(n for total, n in counts.items() if abs(total) >= threshold) / 65536


def paired(folder):
    """Exact two-sided sign-flip tails for complete facts and ordered roles."""
    blocks = defaultdict(dict)
    for panel, block, arm, hits in _read(folder):
        stats = blocks[panel].setdefault(block, {}).setdefault(arm, Counter())
        stats.update(hits, n=1)
    result = {}
    for name, groups in blocks.items():
        # Equal denominators let us work entirely in hit counts.
        if len({v["n"] for group in groups.values() for v in group.values()}) != 1:
            raise ValueError("unequal block sizes")
        result[name] = {
            f"{a}-vs-{b}": {
                metric: _tail([g[a][metric] - g[b][metric] for g in groups.values()])
                for metric in ("fact", "direction")
            }
            for a, b in COMPARISONS
        }
    return result
