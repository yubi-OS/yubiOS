"""Aggregate matched Q65c through Q65e transitions without exporting observations or choices."""

from pathlib import Path

import q65_score
from q53_data import save
from q65_run import D_TRIALS, Q65C, Q65E

READERS = {
    "nine": ("q65b_nine", "q65_nine", "stock"),
    "q65c": ("q65b", "q65", "q56"),
}
D_READERS = {
    "nine": ("q65c_nine", "q65_nine", "stock"),
    "q65d": ("q65c", "q65", "q56"),
}
E_READERS = {
    "nine": ("q65d_nine", "q65c_nine", "q65_nine", "stock"),
    "q65e": ("q65d", "q65c", "q65", "q56"),
}
GROUPS = (
    "request",
    "agenda",
    "clean",
    "single",
    "single_competition",
    "single_clean",
    "new_dyads",
    "reused_dyads",
)
FIELDS = ("exact", "actor", "direction", "verb", "polarity")


def _values(frame):
    if frame is None:
        return (None,) * len(FIELDS)
    return (
        frame,
        frame["actor"],
        (frame["actor"], frame["recipient"]),
        frame["verb"],
        frame["negative"],
    )


def _compare(pairs, before, after):
    """Changed includes wrong-to-wrong edits. Both wrong includes missing routes."""
    counts = {
        field: {
            "changed": 0,
            "repairs": 0,
            "losses": 0,
            "both_wrong": 0,
            "same_correct": 0,
        }
        for field in FIELDS
    }
    for truth, frames in pairs:
        old, new = _values(frames.get(before)), _values(frames.get(after))
        for key, gold, a, b in zip(FIELDS, truth, old, new, strict=True):
            stat = counts[key]
            stat["changed"] += a != b
            stat["repairs"] += a != gold and b == gold
            stat["losses"] += a == gold and b != gold
            stat["both_wrong"] += a != gold and b != gold
            stat["same_correct"] += a == gold and b == gold
    return counts


def _whole(rows, bank, *, trial=Q65C):
    pairs = []
    for row in rows:
        (fact,) = row["facts"]
        (key,) = row["branches"]["whole"]
        pairs.append((_values(fact), bank[key]["frames"]))
    result = {"n": len(pairs), "missing": sum(not frames for _, frames in pairs)}
    comparisons = (
        E_READERS if trial == Q65E else D_READERS if trial in D_TRIALS else READERS
    )
    for after, readers in comparisons.items():
        result[after] = {before: _compare(pairs, before, after) for before in readers}
    return result


def _source(rows, bank):
    """Count both affected reports and individual false emissions at each step."""
    result = {"n": len(rows)}
    if any(row["facts"] for row in rows):
        raise ValueError("expected reports without asserted events")
    for key, method in (("pre_menu", "direct"), ("post_menu", "bound")):
        emitted = [
            sum(f is not None for f in q65_score.prediction(row, bank, method))
            for row in rows
        ]
        result[key] = {"false_alarm": sum(map(bool, emitted)), "emitted": sum(emitted)}
    return result


def run(folder, *, trial=Q65C):
    """Write matched transitions and source false alarms from frozen decisions."""
    folder = Path(folder)
    rows, bank = q65_score.record(folder, trial=trial)
    groups = dict(q65_score.groups(rows, trial=trial, folder=folder))
    groups["clean"] = groups["request_clean"] + groups["agenda_clean"]
    report = {
        "whole": {g: _whole(groups[g], bank, trial=trial) for g in GROUPS},
        "source": {g: _source(groups[g], bank) for g in ("guard", "empty")},
    }
    save(folder / "mechanism.json", report)
    return report
