"""Separate secondary tasks requiring declared relationships between two endpoints."""

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import parse
from q56v_acquire import D
from q56v_mutex import joint, key
from q56v_read import checked
from q56v_stats import clustered, flags, interval, paired


def evaluate(pairs, groups, choices):
    pairs = list(pairs)
    bases = [a for a, b in pairs]
    result = {"pairs": len(pairs)}
    details = []
    for a, b in pairs:
        ids = [digest(t["text"]) for t in (a, b)]
        left, right = [(groups[i], choices[i]) for i in ids]
        selections = {
            "cosine": [choices[i]["cosine"] for i in ids],
            "q56": [choices[i]["q56"] for i in ids],
        }
        for rule in ("same", "opposite"):
            selections[rule] = joint(left, right, rule)
        details.append({"ids": [a["id"], b["id"]], "choices": selections})
    table = {}
    for arm in ("cosine", "q56", "opposite", "same"):
        bits = []
        for (a, b), detail in zip(pairs, details, strict=True):
            selected = detail["choices"][arm]
            if selected is None:
                bits.append([0, 0, 0, 0, 0])
                continue
            frames = [
                parse(groups[digest(r["text"])]["options"][i]["text"])
                for r, i in zip((a, b), selected, strict=True)
            ]
            roles = sum(
                bool(f and key(f) == key(r["gold"]))
                for f, r in zip(frames, (a, b), strict=True)
            )
            facts = sum(f == r["gold"] for f, r in zip(frames, (a, b), strict=True))
            bits.append([1, roles, facts, roles == 2, facts == 2])
        table[arm] = np.array(bits)
        result[arm] = dict(
            zip(
                ("answered", "roles", "frames", "both_roles", "both_frames"),
                table[arm].sum(0).tolist(),
                strict=True,
            )
        )
        if arm in ("same", "opposite"):
            for col, name in [(3, "both_roles"), (4, "both_frames")]:
                result[arm][name + "_vs_q56"] = paired(
                    bases, table[arm][:, col], table["q56"][:, col]
                )
    return result, details


def analyze(dest):
    if sha(dest / "rows.json") != sha(D / "rows.json"):
        raise ValueError("changed rows")
    groups, picks = checked(dest)
    sample = load(dest / "rows.json")
    primary = defaultdict(list)
    factor = defaultdict(dict)
    for row in sample:
        if row["panel"] == "primary":
            primary[row["group"]].append(row)
        else:
            factor[row["group"]][row["voice"], row["order"]] = row
    swaps = [pair for pair in primary.values() if len(pair) == 2]
    if len(swaps) != 32 or len(factor) != 64:
        raise ValueError("design")
    parallel = [
        (block[voice, "actor_first"], block[voice, "recipient_first"])
        for block in factor.values()
        for voice in ("active", "passive")
    ]
    # Group metadata specifies the trial only. Neither solver sees the label.
    panels = {}
    for name, items in [("swaps", swaps), ("paraphrases", parallel)]:
        stats, records = evaluate(items, groups, picks)
        panels[name] = stats
        panels[name]["records"] = records

    # Exploratory interaction, in matched four-row blocks.
    def gain(row):
        return int(flags([row], "q56")["roles"][0]) - int(
            flags([row], "cosine")["roles"][0]
        )

    def effect(block, voice):
        return gain(block[voice, "recipient_first"]) - gain(block[voice, "actor_first"])

    delta = np.array(
        [effect(b, "active") - effect(b, "passive") for b in factor.values()]
    )
    bases = [b["active", "actor_first"] for b in factor.values()]
    panels["interaction"] = interval(delta.mean(), clustered(bases, delta))
    save(dest / "pairs.json", panels)
    for k in ("swaps", "paraphrases"):
        print(
            k,
            {
                a: [
                    panels[k][a][m]
                    for m in ("roles", "frames", "both_roles", "both_frames")
                ]
                for a in ("cosine", "q56", "opposite", "same")
            },
        )
    print(panels["interaction"])


if __name__ == "__main__":
    analyze(Path(sys.argv[1]))
