"""Post-seal design checks. These privileged pair tests never run at inference.

The pilot labels were read from shuffled [text, time, cue] triples before
evaluation. All comparisons with scenario or event metadata happen here.
"""

import hashlib
import json
import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from q55_frames import FIELDS, challenge, reference, render
from q57_data import D, signature

UNRESOLVED = {"hidden", "dispute"}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _history():
    """Count source strings even for records without a six-field target."""
    sources = [challenge(), [{**r, "text": render(r)} for r in reference()]]
    for name in ("q55b_blind", "q55_phrases", "q56_blind", "q56v_blind"):
        sources.append(_read(Path(__file__).with_name(name + ".json")))
    for name in ("q56", "q56v"):
        sources.append(_read(D.parent / name / "rows.json"))
    keys, texts = set(), set()
    skipped = 0
    for source in sources:
        for r in source:
            if isinstance(r.get("text"), str):
                texts.add(r["text"])
            f = r.get("gold", r)
            if not isinstance(f, dict) or any(k not in f for k in FIELDS):
                skipped += 1
                continue
            keys.add(signature(f))
    return keys, texts, skipped


def _targets(pool):
    """All unordered within-scenario pairs, including each chain edge."""
    groups = defaultdict(list)
    for i, r in enumerate(pool):
        groups[r["scenario"]].append(i)
    for ids in groups.values():
        yield from combinations(ids, 2)


def _pilot(pools):
    # Tie the independently saved decisions to the exact input and row order.
    visible = [[[r[k] for k in ("text", "time", "cue")] for r in p] for p in pools]
    encoded = json.dumps(visible, ensure_ascii=False, separators=(",", ":")) + "\n"
    if (
        hashlib.sha256(encoded.encode()).hexdigest()
        != _read(D / "design.json")["pilot"]
    ):
        raise ValueError("pilot input no longer matches the reviewed inventory")
    review = _read(D / "pilot-review.json")
    labels = ("same", "distinct", "unknown")
    observed = {t: 0 for t in labels}
    matrix = {t: {v: 0 for v in labels} for t in labels}
    latent = {t: {v: 0 for v in labels} for t in labels[:2]}
    unresolved = Counter()
    missed = extra = 0
    for pool, decision in zip(pools, review, strict=True):
        answers = {}
        for answer in labels:
            for indices in decision[answer]:
                i, j = sorted(indices)
                if not 0 <= i < j < len(pool) or (i, j) in answers:
                    raise ValueError("duplicate or invalid pilot answer")
                answers[i, j] = answer
                observed[answer] += 1
        for key in _targets(pool):
            a, b = [pool[i] for i in key]
            vote = answers.pop(key, None)
            if vote is None:
                missed += 1
                continue
            target = "same" if a["event"] == b["event"] else "distinct"
            latent[target][vote] += 1
            if a["family"] in UNRESOLVED:
                target = "unknown"
            matrix[target][vote] += 1
            if vote == "unknown":
                unresolved[a["family"]] += 1
        extra += len(answers)
    return {
        "scenarios": len({r["scenario"] for p in pools for r in p}),
        "reviewed_pairs": sum(observed.values()),
        "votes": observed,
        "unknown_by_family": dict(unresolved),
        "latent_by_vote": latent,
        "after_exclusions_by_vote": matrix,
        "agreement_after_exclusions": sum(matrix[t][t] for t in labels),
        "missed_pairs": missed,
        "extra_pairs": extra,
    }


def _two_positions(a, b):
    left, right = (re.findall("[a-z0-9]+", r["text"].lower()) for r in (a, b))
    return len(left) == len(right) and sum(x != y for x, y in zip(left, right)) == 2


def _shortcuts(pools):
    """Exploit supplied pair membership here only, separately from search."""
    counts = Counter()
    for pool in pools:
        for r in pool:
            missing = not r.get("time") and not r.get("cue")
            counts["reports"] += 1
            counts["missing_both"] += int(missing)
            counts["hidden"] += int(r["family"] == "hidden")
            counts["hidden_flag_correct"] += int(missing == (r["family"] == "hidden"))
            counts["unresolved"] += int(r["family"] in UNRESOLVED)
            counts["unresolved_flagged"] += int(missing and r["family"] in UNRESOLVED)
        for i, j in _targets(pool):
            a, b = pool[i], pool[j]
            family = a["family"]
            if family in ("shared", "reciprocal"):
                guessed_reverse = _two_positions(a, b)
                counts[family + "_pairs"] += 1
                counts[family + "_two_positions"] += int(guessed_reverse)
                counts["two_position_correct"] += int(
                    guessed_reverse == (family == "reciprocal")
                )
                # A stronger post-hoc wording shortcut exploits repeated templates.
                counts["identical_means_shared_correct"] += int(
                    (a["text"] == b["text"]) == (family == "shared")
                )
            if family not in UNRESOLVED:
                counts["identifiable_pairs"] += 1
                same = a["event"] == b["event"]
                counts["equal_stamp_correct"] += int(
                    bool(a["time"] and b["time"]) and (a["time"] == b["time"]) == same
                )
    return dict(counts)


def run(worlds):
    """Run after predictions are sealed. Never expose these labels to inference."""
    past, texts, skipped = _history()
    seen, seen_text = set(), set()
    overlaps = {}
    for name in ("pilot", "reference", "calibration", "test", "replica"):
        records = [r for pool in worlds[name] for r in pool]
        keys = {signature(r["gold"]) for r in records}
        unique = {r["text"] for r in records}
        overlaps[name] = {
            "scenarios": len({r["scenario"] for r in records}),
            "signatures": len(keys),
            "reports": len(records),
            "unique_texts": len(unique),
            "history_signatures": len(past & keys),
            "history_texts": len(texts & unique),
            "earlier_split_signatures": len(seen & keys),
            "earlier_split_texts": len(seen_text & unique),
        }
        seen.update(keys)
        seen_text.update(unique)
    return {
        "history": {
            "signatures": len(past),
            "unique_texts": len(texts),
            "non_event_rows": skipped,
        },
        "overlap": overlaps,
        "pilot": _pilot(worlds["pilot"]),
        "paired_shortcuts": {
            name: _shortcuts(worlds[name]) for name in ("test", "replica")
        },
    }
