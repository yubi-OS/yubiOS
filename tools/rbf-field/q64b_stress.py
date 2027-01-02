"""Sealed source-only challenge after the Q64b methods froze.

Commitment means what the speaker explicitly asserts. A first-person denial
commits to the negative. An unendorsed quotation or an inability to confirm
either sign leaves the event open. Modifier probes have no exact target.
"""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import q64b_bind
from q55_frames import FIELDS, VALUES
from q64b_panel import accepted, rows

FILE = Path(__file__).with_suffix(".json")
FAMILIES = {
    "unrelated",
    "parenthetical",
    "speaker",
    "nested",
    "attribution",
    "reference",
    "coordination",
    "focus",
    "condition",
    "modifier",
}
TYPES = {"single": 1, "dual": 2, "empty": 0, "ambiguous": 0}
SEALED = "6eb1112aa914ec16bf9bc89b57db63f4c5a7f7a577c09d3769c41bb02821a53e"


def _key(text):
    return " ".join(text.casefold().split())


def panel():
    raw = FILE.read_bytes()
    data = json.loads(raw)
    if sha256(raw).hexdigest() != SEALED:
        raise ValueError("changed stress challenge")
    if (
        Counter(r["family"] for r in data) != dict.fromkeys(FAMILIES, 4)
        or Counter(r["type"] for r in data)
        != {"single": 26, "dual": 4, "empty": 6, "ambiguous": 4}
        or [r["id"] for r in data] != [f"st{i:02d}" for i in range(1, 41)]
    ):
        raise ValueError("incomplete challenge")
    for r in data:
        ambiguous = r["type"] == "ambiguous"
        if (
            ambiguous != bool(r.get("ambiguity"))
            or ambiguous != (r["family"] == "modifier")
            or len(r["facts"]) != TYPES[r["type"]]
        ):
            raise ValueError("unlabeled or ambiguous target")
        for f in r["facts"]:
            if (
                set(f) != set(FIELDS)
                or type(f["negative"]) is not bool
                or type(f["count"]) is not int
                or f["actor"] == f["recipient"]
                or any(
                    f[k] not in vals for k, vals in zip(FIELDS, VALUES[:6], strict=True)
                )
                or any(f[k] not in r["text"] for k in ("actor", "recipient", "item"))
                or str(f["count"]) not in r["text"].split()
            ):
                raise ValueError("invalid fact")
    primary = rows()
    sources = {_key(r["text"]) for r in data}
    if (
        "" in sources
        or len(sources) != len(data)
        or sources.intersection(_key(r["text"]) for r in primary)
        or sources.intersection(_key(t) for t in q64b_bind.train_texts())
    ):
        raise ValueError("duplicate or overlapping report")
    known = [f for r in primary for f in r["facts"]]
    return data, [r["id"] for r in data if any(f in known for f in r["facts"])]


def run():
    """Score complete ordered reports. Do not treat deferral as a denial."""
    data, repeats = panel()
    model = q64b_bind.fit()
    by_family = {}
    totals = Counter()
    detail = {}
    for r in data:
        mentions = q64b_bind.infer(model, r["text"])
        frames = [m["frame"] for m in accepted(mentions)]
        target = r["facts"]
        row = {"mentions": mentions, "frames": frames, "exact": None}
        detail[r["id"]] = row
        if r["type"] == "ambiguous":
            continue
        row["exact"] = frames == target
        stats = {
            "n": 1,
            "exact": int(row["exact"]),
            "guards": int(not target),
            "false_alarms": int(not target and bool(frames)),
            "missed_all": int(bool(target) and not frames),
            "targets": len(target),
            "returned": len(frames),
        }
        by_family.setdefault(r["family"], Counter()).update(stats)
        totals.update(stats)
    return {
        "panel_sha256": SEALED,
        "training_sha256": model["training_sha256"],
        "primary_fact_overlap_ids": repeats,
        "scored": dict(totals),
        "families": by_family,
        "outside_exact": [k for k, v in detail.items() if v["exact"] is None],
        "reports": detail,
    }
