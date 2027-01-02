"""Post-lock source intervention. No changes to proposal lists or input vectors."""

import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

from q53_data import load, save, sha
from q55_freeze import digest
from q58_blind import WAVES
from q58_data import D
from q58_ledger import _sentence
from q58_runtime import SourceIndex, pair_status


def weaken(rule):
    """The active restriction becomes a plan over the same words and scope."""
    _, _, keys = _sentence(rule)
    d, s, l, a, b, v, t = keys[0]
    from q57_ledger import NOUN

    return f"No more than one {NOUN[v]} of {t} between {a} and {b} was planned on {d} {s} at {l}."


def audit(root):
    results = {}
    if any(v != sha(root / (k + ".json")) for k, v in load(D / "seal.json").items()):
        raise ValueError("stale decisions")
    worlds = load(root / "worlds.json")
    questions = load(root / "questions.json")
    lists = load(root / "proposals.json")
    blind = load(root / "blind.json")
    for wave in WAVES:
        counter = Counter()
        changes = Counter()
        errors = []
        failures = Counter()
        for pool, items, decisions in zip(
            worlds[wave], questions[wave], blind[wave], strict=True
        ):
            lines = [r["text"] for r in pool]
            idx = SourceIndex(lines + sorted(item["rule"] for item in items))
            captions = {}
            for i, text in enumerate(lines):
                opts = lists[digest(text)]["options"]
                j = decisions["bare"]["readings"][i]["baseline"]
                captions[i] = [
                    opts[k]["text"]
                    for k in [j] + [k for k in range(len(opts)) if k != j]
                ]
            labels = [r["cluster"] for r in decisions["full"]["readings"]]
            for i, j in combinations(range(len(lines)), 2):
                a, b = pool[i], pool[j]
                if (
                    labels[i] == labels[j]
                    and not (a["unknown"] or b["unknown"])
                    and a["event"] != b["event"]
                ):
                    failures[
                        a["family"] if a["scenario"] == b["scenario"] else "cross_group"
                    ] += 1
            for item in items:
                for query in item["claims"]:
                    response = idx.answer(query, candidates=captions)
                    if response["prediction"] == "defer":
                        counter["deferred"] += 1
                    elif idx.replay(query, response, candidates=captions):
                        counter["replayed"] += 1
                    else:
                        raise ValueError("failed certificate")
                if item["family"] == "copy":
                    q = item["claims"][1]
                    new = [weaken(t) if t == item["rule"] else t for t in idx.lines]
                    old = idx.answer(q)
                    trial = SourceIndex(new).answer(q)
                    key = (
                        old["prediction"],
                        trial["prediction"],
                        pair_status(old),
                        pair_status(trial),
                    )
                    changes["/".join(key)] += 1
            for i, r in enumerate(pool):
                if not any(
                    o["frame"] == r["gold"] for o in lists[digest(r["text"])]["options"]
                ):
                    errors.append(
                        {
                            "text": r["text"],
                            "winner": captions[i][0],
                            "family": r["family"],
                        }
                    )
        results[wave] = {
            "certificates": counter,
            "reverse_and_identity_actual_then_planned": changes,
            "full_context_false_links": failures,
            "unavailable": errors,
        }
    save(root / "audit.json", results)


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
