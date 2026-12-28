"""Evaluate the hand-authored Q59 prose fixture. No training or parameter fitting."""

import json
import re
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from q55_frames import PAST, PEOPLE
from q55b_generate import parse
from q59p_source import read, verify

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q59/full/prose"
PANEL = "50246baae776de36610da837336cc76616557cb1c6d424988450da0cbedc6718"


def audit(rows):
    if (
        len(rows) != 48
        or len({r["text"] for r in rows}) != 48
        or len({r["id"] for r in rows}) != 48
    ):
        raise ValueError("panel size or duplicate")
    people, verbs = set(PEOPLE), set(PAST)
    for panel in ("A", "B"):
        pairs = {}
        guards = 0
        for r in rows:
            if r["panel"] != panel:
                continue
            g = r["gold"]
            if g is None:
                guards += 1
                continue
            pairs.setdefault(r["pair"], []).append(g)
        if guards != 8 or len(pairs) != 8:
            raise ValueError("missing pairs or guards")
        for gs in pairs.values():
            if len(gs) != 2 or gs[0]["negative"] or gs[1] != dict(gs[0], negative=True):
                raise ValueError("unmatched polarity")
            a, b, v = (gs[0][k] for k in ("actor", "recipient", "verb"))
            if a == b or a in people or b in people or v in verbs:
                raise ValueError("not vocabulary disjoint")
            people.update((a, b))
            verbs.add(v)


def inspect(text):
    reading = read(text)
    clean = ablation = receipt = None
    if reading:
        if not verify(text, reading):
            raise ValueError("could not replay assertion")
        clean = reading.frame
        # Ablate role and negation only. Reuse structural acceptance, resolved
        # mentions and all other fields to keep the denominator identical.
        actor, recipient = reading.mention_order
        ablation = dict(
            clean,
            actor=actor,
            recipient=recipient,
            negative=bool(re.search(r"\bnot\b|n't\b", text)),
        )
        receipt = asdict(reading)
    return {"q55b": parse(text), "ablation": ablation, "source": clean}, receipt


def report():
    data = (ROOT / "panel.json").read_bytes()
    if sha256(data).hexdigest() != PANEL:
        raise ValueError("prose panel drift")
    rows = json.loads(data)
    audit(rows)
    stats = {}
    receipts = {}
    for panel in ("A", "B"):
        by_reader = {name: Counter() for name in ("source", "ablation", "q55b")}
        complete = {name: Counter() for name in by_reader}
        for row in rows:
            if row["panel"] != panel:
                continue
            frames, receipt = inspect(row["text"])
            receipts[row["id"]] = {"read": receipt, "ablation": frames["ablation"]}
            g = row["gold"]
            for name, frame in frames.items():
                counts = by_reader[name]
                if g is None:
                    counts["unsafe"] += frame is not None
                    counts["guard_defer"] += frame is None
                    continue
                hit = frame == g
                counts["targets"] += 1
                counts["defer"] += frame is None
                counts["wrong"] += frame is not None and not hit
                counts["exact"] += hit
                counts["roles"] += frame is not None and all(
                    frame[k] == g[k] for k in ("actor", "recipient")
                )
                counts["sign"] += (
                    frame is not None and frame["negative"] == g["negative"]
                )
                counts["pronouns"] += hit and "pronoun" in row["kind"]
                complete[name][row["pair"]] += hit
        for name, counts in by_reader.items():
            counts["complete_pairs"] = sum(v == 2 for v in complete[name].values())
        stats[panel] = by_reader
    return {"panel_sha256": PANEL, "summary": stats, "receipts": receipts}


if __name__ == "__main__":
    output = report()
    print(json.dumps(output["summary"], indent=2))
    (ROOT / "results.json").write_text(
        json.dumps(output, indent=2, sort_keys=True) + "\n"
    )
